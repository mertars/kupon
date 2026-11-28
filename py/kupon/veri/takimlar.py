"""Takım adlarını standartlaştırma.

`py/veri/takim_adlari.csv` kaynaktaki yazımı (football-data.co.uk) kalıcı bir
`takim_id`'ye ve Türkçe standart ada eşler. Aynı kaynak adın farklı kulüpleri
gösterdiği durumlar (ör. "Erzurumspor") `ilk_sezon`/`son_sezon` ile ayrılır.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from kupon.ayarlar import PAKET_VERI

ESLEME_DOSYASI = PAKET_VERI / "takim_adlari.csv"


class BilinmeyenTakim(KeyError):
    pass


def _sezon_yili(sezon: str) -> int:
    """'2021-22' -> 2021."""
    return int(sezon[:4])


@dataclass(frozen=True)
class Esleme:
    kaynak_ad: str
    ilk: int | None
    son: int | None
    takim_id: str
    standart_ad: str
    not_: str

    def kapsar(self, sezon: str) -> bool:
        y = _sezon_yili(sezon)
        return (self.ilk is None or y >= self.ilk) and (self.son is None or y <= self.son)


class TakimSozlugu:
    def __init__(self, yol: Path = ESLEME_DOSYASI):
        self.yol = yol
        self._eslemeler: dict[str, list[Esleme]] = {}
        with open(yol, encoding="utf-8", newline="") as f:
            for satir in csv.DictReader(f):
                e = Esleme(
                    kaynak_ad=satir["kaynak_ad"].strip(),
                    ilk=_sezon_yili(satir["ilk_sezon"]) if satir["ilk_sezon"].strip() else None,
                    son=_sezon_yili(satir["son_sezon"]) if satir["son_sezon"].strip() else None,
                    takim_id=satir["takim_id"].strip(),
                    standart_ad=satir["standart_ad"].strip(),
                    not_=satir["not"].strip(),
                )
                self._eslemeler.setdefault(e.kaynak_ad, []).append(e)
        self._dogrula()

    def _dogrula(self) -> None:
        """Aynı kaynak adın sezon aralıkları çakışmamalı."""
        for ad, liste in self._eslemeler.items():
            for i, a in enumerate(liste):
                for b in liste[i + 1 :]:
                    a_ilk, a_son = a.ilk or 0, a.son or 9999
                    b_ilk, b_son = b.ilk or 0, b.son or 9999
                    if a_ilk <= b_son and b_ilk <= a_son:
                        raise ValueError(f"{self.yol.name}: '{ad}' için çakışan sezon aralıkları")

    def bul(self, kaynak_ad: str, sezon: str) -> Esleme:
        ad = (kaynak_ad or "").strip()
        for e in self._eslemeler.get(ad, []):
            if e.kapsar(sezon):
                return e
        raise BilinmeyenTakim(f"Eşlemesiz takım adı: '{ad}' ({sezon}) — {self.yol.name} dosyasına ekleyin")

    def __len__(self) -> int:
        return sum(len(v) for v in self._eslemeler.values())
