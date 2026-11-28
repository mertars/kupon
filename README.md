# Kupon

Süper Lig ve UEFA Şampiyonlar Ligi maçları için model tabanlı kupon önerisi.
Her öneride model olasılığı, oran, ima edilen olasılık, değer, güven düzeyi,
veri kalitesi ve riskler gösterilir. Sonuç hiçbir zaman garanti edilmez.

Proje kuralları: [CLAUDE.md](CLAUDE.md) · Kaynaklar ve limitler: [docs/arastirma.md](docs/arastirma.md) ·
Veri kalitesi: [docs/veri_raporu.md](docs/veri_raporu.md)

## Durum

| Katman | Durum |
|---|---|
| Süper Lig geçmiş veri (football-data.co.uk, 1994-95 → bugün) | hazır, testli |
| SQLite → JSON köprüsü | hazır, testli |
| Next.js iskeleti (köprü test sayfası) | derleniyor, tasarım yok |
| Model (Dixon-Coles + Elo), güncel oranlar, ŞL | henüz yok |

## Kurulum

```bash
cp .env.example .env                       # anahtarları doldur (şimdilik gerekmiyor)
python3 -m venv py/.venv
py/.venv/bin/pip install -e "py[dev]"
py/.venv/bin/python -m kupon.veri hepsi    # indir + birleştir + rapor + JSON
cd py && .venv/bin/python -m pytest -q     # testler

cd web && npm install && npm run dev       # http://localhost:3000
```

## Veri akışı

```
football-data.co.uk  ──indir──▶  data/ham/T1_*.csv
                     ──birlestir──▶  data/kupon.sqlite (maclar)  +  docs/veri_raporu.md
                     ──kopru──▶  data/export/*.json  ──▶  web/ (Next.js)
```
