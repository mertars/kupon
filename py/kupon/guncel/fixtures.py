"""Süper Lig yedek kaynağı: football-data.co.uk fixtures.csv (anahtar gerektirmez).

Saatler kaynakta Birleşik Krallık saati olarak kabul edilir **(doğrulanmadı;
bkz. veri raporu)** ve UTC'ye çevrilir. Yalnızca maç öncesi (kapanış olmayan)
oran sütunları alınır.
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

from kupon.ayarlar import DB_YOLU
from kupon.guncel import depo
from kupon.model.tahmin import sezon_adi
from kupon.veri.takimlar import BilinmeyenTakim, TakimSozlugu

URL = "https://www.football-data.co.uk/fixtures.csv"
LONDRA = ZoneInfo("Europe/London")

# kaynak önek -> (bahisçi anahtarı, ad)
BAHISCILER_1X2 = {
    "B365": ("bet365", "Bet365"), "PS": ("pinnacle", "Pinnacle"), "BFD": ("betfred", "Betfred"),
    "BV": ("betvictor", "BetVictor"), "BW": ("betandwin", "Bet&Win"), "PP": ("paddypower", "Paddy Power"),
    "SKB": ("skb", "SKB (adı doğrulanmadı)"), "BFE": ("betfair_ex", "Betfair Exchange"),
    "Avg": ("ort", "Piyasa ortalaması"), "Max": ("max", "Piyasa en yüksek"),
}
BAHISCILER_AU = {
    "B365": ("bet365", "Bet365"), "P": ("pinnacle", "Pinnacle"), "BFE": ("betfair_ex", "Betfair Exchange"),
    "Avg": ("ort", "Piyasa ortalaması"), "Max": ("max", "Piyasa en yüksek"),
}


def indir() -> bytes:
    istek = urllib.request.Request(URL, headers={"User-Agent": "kupon-veri/0.1"})
    with urllib.request.urlopen(istek, timeout=60) as y:
        return y.read()


def _f(v: str) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if x > 1.0 else None


def duzle(metin: str, cekim: dict, sozluk: TakimSozlugu) -> tuple[list[dict], list[str]]:
    """T1 satırlarını oran_kayitlari satırlarına çevirir. Dönüş: (satırlar, uyarılar)."""
    satirlar, uyarilar = [], []
    for k in csv.DictReader(io.StringIO(metin.lstrip("﻿"))):
        if (k.get("Div") or "").strip() != "T1":
            continue
        try:
            gun = dt.datetime.strptime(k["Date"].strip(), "%d/%m/%Y")
        except ValueError:
            uyarilar.append(f"Tarih okunamadı: {k.get('Date')}")
            continue
        saat = (k.get("Time") or "00:00").strip() or "00:00"
        yerel = dt.datetime.combine(gun.date(), dt.time.fromisoformat(saat), LONDRA)
        bas_utc = yerel.astimezone(dt.timezone.utc)
        ev_ad, dep_ad = k["HomeTeam"].strip(), k["AwayTeam"].strip()
        sezon = sezon_adi(gun)
        try:
            ev_id, dep_id = sozluk.bul(ev_ad, sezon).takim_id, sozluk.bul(dep_ad, sezon).takim_id
        except BilinmeyenTakim as e:
            uyarilar.append(str(e))
            ev_id = dep_id = None
        olay_id = f"fd-T1-{gun.date()}-{ev_ad}-{dep_ad}"
        ortak = {"cekim_id": cekim["cekim_id"], "cekim_zamani_utc": cekim["zaman_utc"], "kaynak": "fd_fixtures",
                 "lig": "super_lig", "olay_id": olay_id, "baslangic_utc": bas_utc.isoformat(),
                 "ev_ad": ev_ad, "dep_ad": dep_ad, "ev_id": ev_id, "dep_id": dep_id, "bahisci_guncelleme": None}
        for onek, (anahtar_, ad) in BAHISCILER_1X2.items():
            o = [_f(k.get(f"{onek}{s}")) for s in "HDA"]
            if all(o):
                for secim, oran in zip("1X2", o):
                    satirlar.append({**ortak, "bahisci": anahtar_, "bahisci_adi": ad, "pazar": "1x2",
                                     "secim": secim, "cizgi": None, "oran": oran})
        for onek, (anahtar_, ad) in BAHISCILER_AU.items():
            o = [_f(k.get(f"{onek}>2.5")), _f(k.get(f"{onek}<2.5"))]
            if all(o):
                for secim, oran in zip(("UST", "ALT"), o):
                    satirlar.append({**ortak, "bahisci": anahtar_, "bahisci_adi": ad, "pazar": "au",
                                     "secim": secim, "cizgi": 2.5, "oran": oran})
    return satirlar, uyarilar


def cek(db_yolu: Path = DB_YOLU, metin: str | None = None) -> tuple[list[dict], list[str]]:
    con = depo.baglan(db_yolu)
    zaman = depo.simdi_utc()
    if metin is None:
        metin = indir().decode("utf-8-sig", "replace")
    cekim = {"cekim_id": f"fd-{zaman:%Y%m%dT%H%M%SZ}", "zaman_utc": zaman.isoformat(), "kaynak": "fd_fixtures",
             "lig": "super_lig", "uc_nokta": URL, "http": 200, "maliyet": 0}
    satirlar, uyarilar = duzle(metin, cekim, TakimSozlugu())
    t1 = [s for s in metin.splitlines() if s.startswith("T1,")]
    cekim["olay_sayisi"] = len({s["olay_id"] for s in satirlar})
    cekim["ham"] = "\n".join([metin.splitlines()[0].lstrip("﻿")] + t1)
    depo.cekim_kaydet(con, cekim, satirlar)
    return satirlar, uyarilar
