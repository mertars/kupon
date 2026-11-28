"""The Odds API v4 istemcisi (yaklaşan maçlar + 1X2 ve 2.5 alt/üst oranları).

- Anahtar yalnızca `.env` içindeki ODDS_API_KEY'den okunur ve `x-api-key`
  başlığıyla gönderilir (URL'ye, loga, veritabanına yazılmaz).
- Kredi: /odds çağrısı pazar başına bölge başına 1 kredi; /sports ve /events
  ücretsiz. Her çağrı `oran_cekimleri` tablosuna maliyetiyle yazılır.
- Aylık sınır (varsayılan 500, ODDS_API_AYLIK_KREDI ile değişir): bu ay
  harcanan + çağrının tahmini maliyeti sınırı aşacaksa çağrı YAPILMAZ.
"""

from __future__ import annotations

import json
import math
import os
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

from kupon.ayarlar import DB_YOLU, anahtar
from kupon.guncel import depo
from kupon.guncel.takim_eslestir import ApiTakimEslestirici

TABAN = "https://api.the-odds-api.com/v4"
LIGLER = {
    "super_lig": "soccer_turkey_super_league",
    "sampiyonlar_ligi": "soccer_uefa_champs_league",
}
VARSAYILAN_AYLIK_KREDI = 500


class AnahtarYok(RuntimeError):
    pass


class KrediSiniri(RuntimeError):
    pass


class ApiHatasi(RuntimeError):
    pass


def aylik_sinir() -> int:
    return int(os.environ.get("ODDS_API_AYLIK_KREDI", VARSAYILAN_AYLIK_KREDI))


def tahmini_maliyet(markets: str, regions: str | None = None, bookmakers: str | None = None) -> int:
    n_pazar = len([m for m in markets.split(",") if m])
    if bookmakers:
        n_bolge = math.ceil(len([b for b in bookmakers.split(",") if b]) / 10)
    else:
        n_bolge = len([r for r in (regions or "").split(",") if r])
    return n_pazar * n_bolge


def _istek(yol: str, params: dict, zaman_asimi: int = 30) -> tuple[int, dict, bytes]:
    k = anahtar("ODDS_API_KEY")
    if not k:
        raise AnahtarYok("ODDS_API_KEY .env dosyasında yok. Ücretsiz anahtar: https://the-odds-api.com/#get-access")
    url = f"{TABAN}{yol}?{urllib.parse.urlencode(params)}"
    istek = urllib.request.Request(url, headers={"x-api-key": k, "Accept": "application/json",
                                                 "User-Agent": "kupon/0.1"})
    try:
        with urllib.request.urlopen(istek, timeout=zaman_asimi) as y:
            return y.status, {h.lower(): v for h, v in y.headers.items()}, y.read()
    except urllib.error.HTTPError as e:
        govde = e.read()[:500]
        return e.code, {h.lower(): v for h, v in (e.headers or {}).items()}, govde


def _int(v) -> int | None:
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


class OddsApi:
    def __init__(self, db_yolu: Path = DB_YOLU, eslestirici: ApiTakimEslestirici | None = None):
        self.con = depo.baglan(db_yolu)
        self.eslestirici = eslestirici

    def _cagir(self, yol: str, params: dict, lig: str | None, tahmin: int) -> tuple[list | dict, dict]:
        kullanilan = depo.bu_ay_kullanilan(self.con)
        sinir = aylik_sinir()
        if tahmin > 0 and kullanilan + tahmin > sinir:
            raise KrediSiniri(f"Bu ay {kullanilan} kredi harcandı; bu çağrı ~{tahmin} kredi, sınır {sinir}. Çağrı yapılmadı.")
        zaman = depo.simdi_utc()
        http, basliklar, govde = _istek(yol, params)
        cekim = {
            "cekim_id": f"oddsapi-{zaman:%Y%m%dT%H%M%SZ}-{uuid.uuid4().hex[:6]}",
            "zaman_utc": zaman.isoformat(), "kaynak": "oddsapi", "lig": lig, "uc_nokta": yol,
            "parametreler": json.dumps(params, ensure_ascii=False), "http": http,
            "maliyet": _int(basliklar.get("x-requests-last")) if http == 200 else 0,
            "kalan": _int(basliklar.get("x-requests-remaining")),
            "kullanilan": _int(basliklar.get("x-requests-used")),
        }
        if http != 200:
            cekim["hata"] = govde.decode("utf-8", "replace")
            depo.cekim_kaydet(self.con, cekim, [])
            raise ApiHatasi(f"HTTP {http} {yol}: {cekim['hata'][:200]}")
        veri = json.loads(govde)
        cekim["ham"] = govde.decode("utf-8")
        cekim["olay_sayisi"] = len(veri) if isinstance(veri, list) else None
        return veri, cekim

    # ---- ücretsiz uç noktalar
    def sporlar(self) -> list[dict]:
        veri, cekim = self._cagir("/sports", {}, None, 0)
        depo.cekim_kaydet(self.con, cekim, [])
        return veri

    def etkinlikler(self, lig: str) -> list[dict]:
        veri, cekim = self._cagir(f"/sports/{LIGLER[lig]}/events", {"dateFormat": "iso"}, lig, 0)
        depo.cekim_kaydet(self.con, cekim, [])
        return veri

    # ---- ücretli
    def oranlar(self, lig: str, regions: str = "eu", markets: str = "h2h,totals") -> tuple[list[dict], dict]:
        params = {"regions": regions, "markets": markets, "oddsFormat": "decimal", "dateFormat": "iso"}
        veri, cekim = self._cagir(f"/sports/{LIGLER[lig]}/odds", params, lig, tahmini_maliyet(markets, regions))
        satirlar = oranlari_duzle(veri, cekim, lig, self.eslestirici)
        depo.cekim_kaydet(self.con, cekim, satirlar)
        return satirlar, cekim


def oranlari_duzle(veri: list[dict], cekim: dict, lig: str, eslestirici: ApiTakimEslestirici | None) -> list[dict]:
    """API yanıtını oran_kayitlari satırlarına çevirir. Yalnızca 1X2 ve 2.5 çizgisi alınır."""
    satirlar = []
    for olay in veri:
        ev, dep = olay["home_team"], olay["away_team"]
        ev_id = eslestirici.bul(ev) if eslestirici and lig == "super_lig" else None
        dep_id = eslestirici.bul(dep) if eslestirici and lig == "super_lig" else None
        for b in olay.get("bookmakers", []):
            for m in b.get("markets", []):
                for o in m.get("outcomes", []):
                    if m["key"] == "h2h":
                        secim = "1" if o["name"] == ev else ("2" if o["name"] == dep else ("X" if o["name"] == "Draw" else None))
                        pazar, cizgi = "1x2", None
                    elif m["key"] == "totals" and float(o.get("point", -1)) == 2.5:
                        secim = {"Over": "UST", "Under": "ALT"}.get(o["name"])
                        pazar, cizgi = "au", 2.5
                    else:
                        continue
                    if secim is None or not o.get("price"):
                        continue
                    satirlar.append({
                        "cekim_id": cekim["cekim_id"], "cekim_zamani_utc": cekim["zaman_utc"], "kaynak": "oddsapi",
                        "lig": lig, "olay_id": olay["id"], "baslangic_utc": olay["commence_time"],
                        "ev_ad": ev, "dep_ad": dep, "ev_id": ev_id, "dep_id": dep_id,
                        "bahisci": b["key"], "bahisci_adi": b.get("title"), "bahisci_guncelleme": b.get("last_update"),
                        "pazar": pazar, "secim": secim, "cizgi": cizgi, "oran": float(o["price"]),
                    })
    return satirlar
