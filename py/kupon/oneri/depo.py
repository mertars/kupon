"""Kupon önerilerinin kaydı (SQLite `kupon_onerileri`) ve son öneri setinin okunması."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from kupon.ayarlar import DB_YOLU
from kupon.guncel.depo import simdi_utc

SEMA = """
CREATE TABLE IF NOT EXISTS kupon_onerileri (
    set_id      TEXT NOT NULL,
    olusturulma TEXT NOT NULL,
    kupon_id    TEXT NOT NULL,
    profil      TEXT NOT NULL,
    icerik      TEXT NOT NULL,      -- kupon JSON
    istek       TEXT NOT NULL,      -- istek JSON
    PRIMARY KEY (set_id, kupon_id)
);
"""


def _baglan(db_yolu: Path) -> sqlite3.Connection:
    con = sqlite3.connect(db_yolu)
    con.executescript(SEMA)
    return con


def kaydet(sonuc: dict, db_yolu: Path = DB_YOLU) -> str:
    zaman = simdi_utc()
    set_id = f"{zaman:%Y%m%dT%H%M%SZ}"
    with _baglan(db_yolu) as con:
        con.executemany(
            "INSERT INTO kupon_onerileri VALUES (?, ?, ?, ?, ?, ?)",
            [(set_id, zaman.isoformat(), k["kupon_id"], k["profil"], json.dumps(k, ensure_ascii=False),
              json.dumps(sonuc["istek"], ensure_ascii=False)) for k in sonuc["kuponlar"]],
        )
    return set_id


def set_oku(set_id: str | None = None, db_yolu: Path = DB_YOLU) -> tuple[str, dict[str, dict]]:
    """set_id verilmezse en son öneri seti. Dönüş: (set_id, {kupon_id: kupon})."""
    with _baglan(db_yolu) as con:
        if set_id is None:
            r = con.execute("SELECT set_id FROM kupon_onerileri ORDER BY olusturulma DESC LIMIT 1").fetchone()
            if r is None:
                raise LookupError("Kayıtlı kupon önerisi yok. Önce: python -m kupon.oneri oner")
            set_id = r[0]
        satirlar = con.execute("SELECT kupon_id, icerik FROM kupon_onerileri WHERE set_id = ?", (set_id,)).fetchall()
    if not satirlar:
        raise LookupError(f"Öneri seti bulunamadı: {set_id}")
    return set_id, {k: json.loads(v) for k, v in satirlar}
