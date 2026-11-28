"""Tek maç tahmini: 1/X/2 ve 2.5 alt/üst olasılıkları.

Geriye dönük testle AYNI bileşenleri kullanır: Dixon-Coles verilen tarihten
önceki 4 yılla eğitilir; Elo puanları ve Elo→1X2 eşlemesi yalnızca o tarihten
önceki maçlardan gelir. Hükmen maçlar eğitime girmez.

    >>> from kupon.model.tahmin import tahmin_et
    >>> tahmin_et("Galatasaray", "Fenerbahçe", tarih="2026-12-01")
"""

from __future__ import annotations

import datetime as dt
import unicodedata
from functools import lru_cache
from pathlib import Path

import pandas as pd

from kupon.ayarlar import DB_YOLU
from kupon.model.dixon_coles import PENCERE_GUN, DCModeli
from kupon.model.elo import LOJIT_SEZON, EloSistemi, SiraliLojit
from kupon.model.veri import egitim_kumesi, maclari_yukle


def _sade(s: str) -> str:
    s = s.replace("ı", "i").replace("İ", "i")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return "".join(ch for ch in s.casefold() if ch.isalnum())


def takim_cozucu(df: pd.DataFrame) -> dict[str, str]:
    """takim_id, standart ad ve kaynak adın sadeleştirilmiş hali -> takim_id."""
    s: dict[str, str] = {}
    for taraf in ("ev", "dep"):
        for tid, ad, kaynak in df[[f"{taraf}_id", f"{taraf}_takim", f"{taraf}_kaynak_ad"]].drop_duplicates().itertuples(index=False):
            for anahtar in (tid, ad, kaynak):
                s[_sade(anahtar)] = tid
    return s


def takim_bul(ad: str, df: pd.DataFrame) -> str:
    c = takim_cozucu(df)
    anahtar = _sade(ad)
    if anahtar in c:
        return c[anahtar]
    oneriler = sorted({tid for k, tid in c.items() if anahtar[:4] and anahtar[:4] in k})
    raise ValueError(f"Takım bulunamadı: '{ad}'" + (f". Bunlardan biri mi? {', '.join(oneriler)}" if oneriler else ""))


def sezon_adi(tarih: pd.Timestamp) -> str:
    y = tarih.year if tarih.month >= 7 else tarih.year - 1
    return f"{y}-{(y + 1) % 100:02d}"


@lru_cache(maxsize=4)
def _veri(db_yolu: Path) -> pd.DataFrame:
    return maclari_yukle(db_yolu)


class ModelBaglami:
    """Verilen tarihten önceki veriyle bir kez eğitilir, birçok maç için tahmin üretir.
    Kupon motoru bunu kullanır; `tahmin_et` tek maçlık kısayoldur."""

    def __init__(self, tarih: str | dt.date | pd.Timestamp | None = None, df: pd.DataFrame | None = None,
                 db_yolu: Path = DB_YOLU):
        self.df = _veri(Path(db_yolu)) if df is None else df
        self.tarih = pd.Timestamp(tarih) if tarih is not None else pd.Timestamp(dt.date.today())
        self.sezon = sezon_adi(self.tarih)
        self.dc = DCModeli().egit(egitim_kumesi(self.df, self.tarih, PENCERE_GUN), self.tarih)
        gecmis = self.df[self.df["tarih"] < self.tarih]
        self.elo = EloSistemi()
        puanlar = self.elo.oynat(gecmis)
        lv = gecmis.join(puanlar)
        lv = lv[(lv["hukmen"] == 0) & (lv["sezon_yili"] >= int(self.sezon[:4]) - LOJIT_SEZON)]
        self.lojit = SiraliLojit().egit((lv["elo_ev"] - lv["elo_dep"]).to_numpy(), lv["ms_sonuc"].to_numpy())
        sirali = self.df.sort_values("tarih")
        self.adlar = dict(zip(sirali["ev_id"], sirali["ev_takim"]))
        self.adlar.update(zip(sirali["dep_id"], sirali["dep_takim"]))

    def takim_bul(self, ad: str) -> str:
        return takim_bul(ad, self.df)

    def tahmin(self, ev_id: str, dep_id: str, mac_tarihi: str | dt.date | pd.Timestamp | None = None) -> dict:
        if ev_id == dep_id:
            raise ValueError("Ev ve deplasman aynı takım")
        mac_tarihi = pd.Timestamp(mac_tarihi) if mac_tarihi is not None else self.tarih
        if mac_tarihi < self.tarih:
            raise ValueError("Maç tarihi model tarihinden önce: model o maçın sonrasını görmüş olabilir")
        sezon = sezon_adi(mac_tarihi)
        t = self.dc.tahmin(ev_id, dep_id)
        r_ev, ev_bas = self.elo.tahmin_puani(ev_id, sezon)
        r_dep, dep_bas = self.elo.tahmin_puani(dep_id, sezon)
        pe = self.lojit.olasilik(r_ev - r_dep)[0]

        uyarilar = []
        ad = lambda tid: self.adlar.get(tid, tid)  # noqa: E731
        for tid, yedek, n in ((ev_id, t.ev_yedek, t.ev_mac), (dep_id, t.dep_yedek, t.dep_mac)):
            if yedek:
                uyarilar.append(f"{ad(tid)}: son 4 yılda Süper Lig maçı yok, model kaba tahmin yapıyor")
            elif n < 20:
                uyarilar.append(f"{ad(tid)}: son 4 yılda yalnızca {n} lig maçı, model için az veri")
        for tid, bas in ((ev_id, ev_bas), (dep_id, dep_bas)):
            if bas:
                uyarilar.append(f"{ad(tid)}: geçen sezon ligde değildi, Elo başlangıç puanı kullanıldı")
        gun = (mac_tarihi - self.dc.son_egitim_tarihi).days
        if gun > 30:
            uyarilar.append(f"Son lig maçı {self.dc.son_egitim_tarihi:%d.%m.%Y}; veri {gun} gün eski")

        return {
            "ev": ev_id, "dep": dep_id, "tarih": mac_tarihi.date().isoformat(), "sezon": sezon,
            "dixon_coles": {"1": t.p1, "X": t.px, "2": t.p2, "ust_2_5": t.ust25, "alt_2_5": t.alt25,
                            "beklenen_gol_ev": t.lambda_ev, "beklenen_gol_dep": t.lambda_dep},
            "elo": {"1": float(pe[0]), "X": float(pe[1]), "2": float(pe[2]), "puan_ev": r_ev, "puan_dep": r_dep},
            "egitim": {"dc_mac": self.dc.egitim_mac, "son_mac_tarihi": self.dc.son_egitim_tarihi.date().isoformat(),
                       "ev_mac_4yil": t.ev_mac, "dep_mac_4yil": t.dep_mac},
            "uyarilar": uyarilar,
        }


def tahmin_et(ev: str, dep: str, tarih: str | dt.date | None = None, db_yolu: Path = DB_YOLU,
              df: pd.DataFrame | None = None) -> dict:
    b = ModelBaglami(tarih, df=df, db_yolu=db_yolu)
    return b.tahmin(b.takim_bul(ev), b.takim_bul(dep))
