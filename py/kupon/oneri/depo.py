"""Kupon önerilerinin kaydı (SQLite `kupon_onerileri`) ve son öneri setinin okunması."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from kupon.ayarlar import DB_YOLU, EXPORT_DIZINI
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


def yeni_set_id() -> str:
    return f"{simdi_utc():%Y%m%dT%H%M%SZ}"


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


def _sqlite_set(set_id: str | None, db_yolu: Path) -> tuple[str, dict[str, dict]]:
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


def _json_set(set_id: str | None, json_yolu: Path) -> tuple[str, dict[str, dict]]:
    if not json_yolu.exists():
        raise LookupError(f"Kupon önerisi yok ({json_yolu.name} bulunamadı). Önce: python -m kupon.oneri oner")
    zarf = json.loads(json_yolu.read_text(encoding="utf-8"))
    sid = (zarf.get("ust_bilgi") or {}).get("set_id")
    if not sid or (set_id is not None and set_id != sid):
        raise LookupError(f"Öneri seti bulunamadı: {set_id}")
    return sid, {k["kupon_id"]: k for k in zarf["veri"]}


def set_oku(set_id: str | None = None, db_yolu: Path = DB_YOLU,
            json_yolu: Path = EXPORT_DIZINI / "kuponlar.json") -> tuple[str, dict[str, dict]]:
    """set_id verilmezse en son öneri seti. Dönüş: (set_id, {kupon_id: kupon}).
    Önce SQLite'a bakar; SQLite yoksa ya da set orada değilse (Mac: veri "veri" dalından
    JSON olarak gelir) kuponlar.json kullanılır."""
    if set_id is None:  # arayüzde görünen set (kuponlar.json) önceliklidir
        try:
            return _json_set(None, json_yolu)
        except LookupError:
            if not db_yolu.exists():
                raise
            return _sqlite_set(None, db_yolu)
    if db_yolu.exists():
        try:
            return _sqlite_set(set_id, db_yolu)
        except LookupError:
            pass
    return _json_set(set_id, json_yolu)
