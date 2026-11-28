"""SQLite → JSON köprüsü.

Python tarafı her şeyi SQLite'a (`data/kupon.sqlite`) yazar. Arayüz (Next.js)
veritabanına doğrudan bağlanmaz; bu modülün ürettiği `data/export/*.json`
dosyalarını okur. Her dosya aynı zarfı taşır:

    {"sema": 1, "ad": ..., "olusturulma": ..., "kaynak": ..., "satir_sayisi": n, "veri": [...]}

Kullanım: python -m kupon.kopru
"""

from __future__ import annotations

import datetime as dt
import json
import math
import sqlite3
from pathlib import Path

from kupon.ayarlar import DB_YOLU, EXPORT_DIZINI

SEMA_SURUMU = 2  # 2: isteğe bağlı "ust_bilgi" alanı eklendi (kupon önerileri için)

# ad -> SQL. Arayüzün ihtiyaç duyduğu görünümler burada tanımlanır.
SORGULAR: dict[str, str] = {
    # Oranlar/yüzdeler hükmen maçlar hariç hesaplanır; hükmen sayısı ayrıca verilir.
    "sezonlar": """
        SELECT sezon,
               COUNT(*) AS mac,
               SUM(hukmen) AS hukmen,
               COUNT(DISTINCT ev_id) AS takim,
               MIN(tarih) AS ilk_tarih,
               MAX(tarih) AS son_tarih,
               ROUND(AVG(CASE WHEN hukmen = 0 THEN ms_ev_gol + ms_dep_gol END), 2) AS gol_ort,
               ROUND(100.0 * SUM(hukmen = 0 AND ms_sonuc = '1') / SUM(hukmen = 0), 1) AS ev_galibiyet_yuzde,
               ROUND(100.0 * SUM(hukmen = 0 AND ms_sonuc = 'X') / SUM(hukmen = 0), 1) AS beraberlik_yuzde,
               ROUND(100.0 * SUM(hukmen = 0 AND ms_sonuc = '2') / SUM(hukmen = 0), 1) AS dep_galibiyet_yuzde,
               ROUND(100.0 * SUM(hukmen = 0 AND ms_ev_gol + ms_dep_gol > 2) / SUM(hukmen = 0), 1) AS ust25_yuzde,
               ROUND(100.0 * SUM(oran_ort_1 IS NOT NULL) / COUNT(*), 1) AS oran_kapsam_yuzde
        FROM maclar
        GROUP BY sezon ORDER BY sezon
    """,
    "takimlar": """
        SELECT ev_id AS takim_id, ev_takim AS ad, COUNT(DISTINCT sezon) AS sezon_sayisi,
               MIN(sezon) AS ilk_sezon, MAX(sezon) AS son_sezon
        FROM maclar GROUP BY ev_id ORDER BY sezon_sayisi DESC, ev_id
    """,
    "son_maclar": """
        SELECT mac_id, sezon, tarih, saat_kaynak, ev_takim, dep_takim, ms_ev_gol, ms_dep_gol, ms_sonuc,
               oran_ort_1, oran_ort_x, oran_ort_2, au25_ort_ust, au25_ort_alt, hukmen, sorunlar
        FROM maclar ORDER BY tarih DESC, saat_kaynak DESC LIMIT 50
    """,
}


def _temizle(v):
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        return None
    return v


def disari_aktar(db_yolu: Path = DB_YOLU, hedef: Path = EXPORT_DIZINI,
                 sorgular: dict[str, str] | None = None) -> dict[str, Path]:
    if not db_yolu.exists():
        raise FileNotFoundError(f"{db_yolu} yok. Önce: python -m kupon.veri hepsi")
    hedef.mkdir(parents=True, exist_ok=True)
    sorgular = sorgular or SORGULAR
    zaman = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    yazilan: dict[str, Path] = {}
    with sqlite3.connect(f"file:{db_yolu}?mode=ro", uri=True) as con:
        con.row_factory = sqlite3.Row
        for ad, sql in sorgular.items():
            satirlar = [{k: _temizle(r[k]) for k in r.keys()} for r in con.execute(sql)]
            zarf = {
                "sema": SEMA_SURUMU,
                "ad": ad,
                "olusturulma": zaman,
                "kaynak": db_yolu.name,
                "satir_sayisi": len(satirlar),
                "veri": satirlar,
            }
            yol = hedef / f"{ad}.json"
            gecici = yol.with_suffix(".json.tmp")
            gecici.write_text(json.dumps(zarf, ensure_ascii=False, indent=1), encoding="utf-8")
            gecici.replace(yol)
            yazilan[ad] = yol
    return yazilan


def zarf_yaz(ad: str, veri: list, ust_bilgi: dict | None = None, kaynak: str = "kupon.sqlite",
             hedef: Path = EXPORT_DIZINI) -> Path:
    """Tek bir JSON zarfı yazar (atomik). `ust_bilgi` isteğe bağlıdır."""
    hedef.mkdir(parents=True, exist_ok=True)
    zarf = {"sema": SEMA_SURUMU, "ad": ad,
            "olusturulma": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "kaynak": kaynak, "satir_sayisi": len(veri), "veri": veri}
    if ust_bilgi is not None:
        zarf["ust_bilgi"] = ust_bilgi
    yol = hedef / f"{ad}.json"
    gecici = yol.with_suffix(".json.tmp")
    gecici.write_text(json.dumps(zarf, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    gecici.replace(yol)
    return yol


def main() -> None:
    for ad, yol in disari_aktar().items():
        n = json.loads(yol.read_text(encoding="utf-8"))["satir_sayisi"]
        print(f"{ad:12s} {n:6d} satır → {yol}")


if __name__ == "__main__":
    main()
