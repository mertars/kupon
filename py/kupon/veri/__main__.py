"""Komut satırı: python -m kupon.veri {indir|birlestir|hepsi}

indir      football-data.co.uk'tan tüm Süper Lig sezonlarını indirir
birlestir  ham CSV'leri SQLite'taki `maclar` tablosuna yazar + veri raporu
hepsi      indir + birlestir + JSON köprüsü
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter

from kupon import kopru
from kupon.ayarlar import DB_YOLU
from kupon.veri import rapor
from kupon.veri.birlestir import birlestir
from kupon.veri.indir import indir


def _indir(yenile_son: int) -> bool:
    sonuclar = indir(yenile_son=yenile_son)
    sayac = Counter(s.durum for s in sonuclar)
    print("İndirme:", ", ".join(f"{k}={v}" for k, v in sayac.items()))
    for s in sonuclar:
        if s.durum in ("bulunamadi", "hata"):
            print(f"  {s.sezon}: {s.durum} {s.not_}")
    return sayac.get("hata", 0) == 0


def _birlestir() -> None:
    df, r = birlestir()
    md, js = rapor.yaz(r)
    print(f"maclar: {len(df)} satır, {df.shape[1]} sütun → {DB_YOLU}")
    print(f"Sorunlar: {r['sorun_sayilari'] or 'yok'}")
    print(f"Rapor: {md} , {js}")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m kupon.veri", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("komut", choices=["indir", "birlestir", "hepsi"])
    p.add_argument("--yenile-son", type=int, default=1,
                   help="önbellekte olsa da yeniden indirilecek son N sezon (varsayılan 1)")
    a = p.parse_args(argv)
    if a.komut in ("indir", "hepsi") and not _indir(a.yenile_son):
        print("Bazı sezonlar indirilemedi; birleştirme önbellekteki dosyalarla yapılacak.", file=sys.stderr)
    if a.komut in ("birlestir", "hepsi"):
        _birlestir()
    if a.komut == "hepsi":
        for ad, yol in kopru.disari_aktar().items():
            print(f"JSON: {yol}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
