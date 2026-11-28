"""Güncel kaynaklardaki takım adlarını `takim_id`ye eşler.

- football-data.co.uk fixtures.csv: geçmiş verideki adlarla aynı → `TakimSozlugu`.
- The Odds API: adlar farklı olabilir ("Besiktas JK" gibi). Sırasıyla
  `py/veri/api_takim_adlari.csv` takma adları, sonra sadeleştirilmiş ad
  karşılaştırması (Türkçe harf/boşluk/SK/FK eklerinden arındırılmış) denenir.
  Eşleşmeyen ad hata vermez; `None` döner ve uyarı olarak raporlanır
  (Şampiyonlar Ligi'ndeki yabancı takımlar zaten veritabanında yok).
"""

from __future__ import annotations

import csv
import re

from kupon.ayarlar import PAKET_VERI
from kupon.model.tahmin import _sade

TAKMA_AD_DOSYASI = PAKET_VERI / "api_takim_adlari.csv"
EKLER = re.compile(r"(sporkulubu|kulubu|jk|sk|fk|as|afc|fc)$")


def _kok(ad: str) -> str:
    s = _sade(ad)
    onceki = None
    while s != onceki:
        onceki, s = s, EKLER.sub("", s)
    return s


class ApiTakimEslestirici:
    def __init__(self, takimlar: dict[str, list[str]], takma_ad_dosyasi=TAKMA_AD_DOSYASI,
                 standart_adlar: dict[str, str] | None = None):
        """takimlar: takim_id -> bilinen adlar (standart ad, kaynak ad)."""
        self.standart_adlar = standart_adlar or {tid: adlar[0] for tid, adlar in takimlar.items() if adlar}
        self.takma: dict[str, str] = {}
        if takma_ad_dosyasi.exists():
            with open(takma_ad_dosyasi, encoding="utf-8", newline="") as f:
                for s in csv.DictReader(f):
                    self.takma[_sade(s["api_ad"])] = s["takim_id"].strip()
        self.kokler: dict[str, str] = {}
        for tid, adlar in takimlar.items():
            for a in [tid, *adlar]:
                self.kokler.setdefault(_kok(a), tid)

    def bul(self, api_ad: str) -> str | None:
        if _sade(api_ad) in self.takma:
            return self.takma[_sade(api_ad)]
        return self.kokler.get(_kok(api_ad))

    @classmethod
    def veritabanindan(cls, df) -> "ApiTakimEslestirici":
        """Son 6 sezonda Süper Lig'de oynamış takımlarla kurar (eski kulüplerle yanlış eşleşmeyi önler)."""
        son = df[df["sezon_yili"] >= df["sezon_yili"].max() - 5]
        t: dict[str, list[str]] = {}
        for taraf in ("ev", "dep"):
            for tid, ad, kaynak in son[[f"{taraf}_id", f"{taraf}_takim", f"{taraf}_kaynak_ad"]].drop_duplicates().itertuples(index=False):
                t.setdefault(tid, []).extend([ad, kaynak])
        son_sezon = son.sort_values("tarih")
        standart = dict(zip(son_sezon["ev_id"], son_sezon["ev_takim"]))
        standart.update(dict(zip(son_sezon["dep_id"], son_sezon["dep_takim"])))
        return cls(t, standart_adlar=standart)

    def gosterim(self, takim_id: str | None, api_ad: str) -> str:
        return self.standart_adlar.get(takim_id, api_ad) if takim_id else api_ad
