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


def tahmin_et(ev: str, dep: str, tarih: str | dt.date | None = None, db_yolu: Path = DB_YOLU,
              df: pd.DataFrame | None = None) -> dict:
    df = _veri(Path(db_yolu)) if df is None else df
    tarih = pd.Timestamp(tarih) if tarih is not None else pd.Timestamp(dt.date.today())
    ev_id, dep_id = takim_bul(ev, df), takim_bul(dep, df)
    if ev_id == dep_id:
        raise ValueError("Ev ve deplasman aynı takım")
    sezon = sezon_adi(tarih)

    dc = DCModeli().egit(egitim_kumesi(df, tarih, PENCERE_GUN), tarih)
    t = dc.tahmin(ev_id, dep_id)

    gecmis = df[df["tarih"] < tarih]
    elo = EloSistemi()
    puanlar = elo.oynat(gecmis)
    lojit_veri = gecmis.join(puanlar)
    lojit_veri = lojit_veri[(lojit_veri["hukmen"] == 0) & (lojit_veri["sezon_yili"] >= int(sezon[:4]) - LOJIT_SEZON)]
    lojit = SiraliLojit().egit((lojit_veri["elo_ev"] - lojit_veri["elo_dep"]).to_numpy(), lojit_veri["ms_sonuc"].to_numpy())
    r_ev, ev_bas = elo.tahmin_puani(ev_id, sezon)
    r_dep, dep_bas = elo.tahmin_puani(dep_id, sezon)
    pe = lojit.olasilik(r_ev - r_dep)[0]

    uyarilar = []
    for tid, yedek, n in ((ev_id, t.ev_yedek, t.ev_mac), (dep_id, t.dep_yedek, t.dep_mac)):
        if yedek:
            uyarilar.append(f"{tid}: son 4 yılda Süper Lig maçı yok; Dixon-Coles en zayıf 3 takımın ortalamasını kullandı")
        elif n < 20:
            uyarilar.append(f"{tid}: son 4 yılda yalnızca {n} maç; parametre belirsizliği yüksek")
    for tid, bas in ((ev_id, ev_bas), (dep_id, dep_bas)):
        if bas:
            uyarilar.append(f"{tid}: önceki sezonda ligde değil; Elo yükselen takım başlangıç puanını kullandı")
    if (tarih - dc.son_egitim_tarihi).days > 30:
        uyarilar.append(f"Son eğitim maçı {dc.son_egitim_tarihi.date()}; veri {(tarih - dc.son_egitim_tarihi).days} gün eski")

    return {
        "ev": ev_id, "dep": dep_id, "tarih": tarih.date().isoformat(), "sezon": sezon,
        "dixon_coles": {"1": t.p1, "X": t.px, "2": t.p2, "ust_2_5": t.ust25, "alt_2_5": t.alt25,
                        "beklenen_gol_ev": t.lambda_ev, "beklenen_gol_dep": t.lambda_dep},
        "elo": {"1": float(pe[0]), "X": float(pe[1]), "2": float(pe[2]), "puan_ev": r_ev, "puan_dep": r_dep},
        "egitim": {"dc_mac": dc.egitim_mac, "son_mac_tarihi": dc.son_egitim_tarihi.date().isoformat(),
                   "ev_mac_4yil": t.ev_mac, "dep_mac_4yil": t.dep_mac},
        "uyarilar": uyarilar,
    }
