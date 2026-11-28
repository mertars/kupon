"""Proje yolları ve ortam ayarları.

Gizli anahtarlar yalnızca kök dizindeki `.env` dosyasından okunur.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

KOK = Path(__file__).resolve().parents[2]  # kupon/ repo kökü
load_dotenv(KOK / ".env")

VERI_DIZINI = KOK / "data"
HAM_DIZINI = VERI_DIZINI / "ham"
EXPORT_DIZINI = VERI_DIZINI / "export"
DOCS_DIZINI = KOK / "docs"
PAKET_VERI = Path(__file__).resolve().parents[1] / "veri"  # py/veri

DB_YOLU = Path(os.environ.get("KUPON_DB", VERI_DIZINI / "kupon.sqlite"))
if not DB_YOLU.is_absolute():
    DB_YOLU = KOK / DB_YOLU


def anahtar(ad: str) -> str | None:
    """`.env` içindeki bir anahtarı döndürür; yoksa None (asla loglanmaz)."""
    deger = os.environ.get(ad, "").strip()
    return deger or None
