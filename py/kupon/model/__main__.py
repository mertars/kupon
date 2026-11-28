"""Komut satırı.

python -m kupon.model geriye-test          walk-forward test + simülasyon + rapor + SQLite
python -m kupon.model tahmin EV DEP [--tarih YYYY-AA-GG]
"""

from __future__ import annotations

import argparse
import json

from kupon.model import rapor
from kupon.model.geriye_test import calistir
from kupon.model.tahmin import tahmin_et


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m kupon.model")
    alt = p.add_subparsers(dest="komut", required=True)
    alt.add_parser("geriye-test")
    t = alt.add_parser("tahmin")
    t.add_argument("ev")
    t.add_argument("dep")
    t.add_argument("--tarih")
    a = p.parse_args(argv)
    if a.komut == "geriye-test":
        sonuc = calistir()
        yol = rapor.yaz(sonuc)
        print(f"Rapor: {yol}")
        for g in sonuc.get("grafikler", []):
            print(f"Grafik: {g}")
    else:
        print(json.dumps(tahmin_et(a.ev, a.dep, a.tarih), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
