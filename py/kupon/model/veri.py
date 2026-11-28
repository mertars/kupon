"""Model katmanının veri erişimi.

Kural: eğitim kümesi her zaman (1) tahmin edilen maçın tarihinden KESİNLİKLE
önceki maçlardan ve (2) hükmen olmayan (`hukmen = 0`) maçlardan oluşur.
Aynı gün oynanan maçlar birbirini görmez.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

from kupon.ayarlar import DB_YOLU


def maclari_yukle(db_yolu: Path = DB_YOLU) -> pd.DataFrame:
    if not db_yolu.exists():
        raise FileNotFoundError(f"{db_yolu} yok. Önce: python -m kupon.veri hepsi")
    with sqlite3.connect(f"file:{db_yolu}?mode=ro", uri=True) as con:
        df = pd.read_sql("SELECT * FROM maclar", con)
    df["tarih"] = pd.to_datetime(df["tarih"])
    return df.sort_values(["tarih", "mac_id"]).reset_index(drop=True)


def egitim_kumesi(df: pd.DataFrame, tarih: pd.Timestamp, pencere_gun: int | None = None) -> pd.DataFrame:
    """`tarih` gününden önceki (aynı gün hariç), hükmen olmayan maçlar."""
    maske = (df["tarih"] < tarih) & (df["hukmen"] == 0)
    if pencere_gun is not None:
        maske &= df["tarih"] >= tarih - pd.Timedelta(days=pencere_gun)
    return df.loc[maske]
