# Kupon

Süper Lig ve UEFA Şampiyonlar Ligi maçları için model tabanlı kupon önerisi.
Her öneride piyasanın marjsız olasılığı, oran, bahisçi marjı, beklenen getiri, risk ve
veri uyarıları gösterilir; model yalnızca ikincil bilgidir. Kayıp her zaman mümkündür.

Proje kuralları: [CLAUDE.md](CLAUDE.md) · Kaynaklar ve limitler: [docs/arastirma.md](docs/arastirma.md) ·
Veri kalitesi: [docs/veri_raporu.md](docs/veri_raporu.md)

## Mac'te çalıştırma

Veri her sabah GitHub Actions'ta üretilir ("veri" dalı). Gerekenler: Python 3.11+, Node.js 20+, git (`brew install python@3.12 node`).

    git clone https://github.com/mertars/kupon && cd kupon
    ./kupon.sh            # ilk sefer kurar; her seferinde "veri" dalından son veriyi indirip arayüzü açar
    ./kupon.sh --hizli    # indirmeden yalnızca arayüzü açar (Ctrl+C ile kapanır)
    ./kupon.sh --yerel    # veriyi bu bilgisayarda üretir (football-data.co.uk + .env'deki ODDS_API_KEY)

## Durum

| Katman | Durum |
|---|---|
| Süper Lig geçmiş veri (football-data.co.uk, 1994-95 → bugün) | hazır, testli |
| SQLite → JSON köprüsü | hazır, testli |
| Süper Lig modeli (Dixon-Coles + Elo) ve walk-forward test | hazır, testli — [model raporu](docs/model_raporu.md): piyasayı geçmiyor, değer simülasyonunda kâr yok |
| Güncel oranlar (The Odds API + fixtures.csv yedeği), SL + ŞL | hazır, testli — [deneme raporu](docs/oran_denemesi.md) |
| Kupon motoru (piyasa olasılığı, 3 profil) ve kendi oranlarınla hesap | hazır, testli (komut satırı + JSON) |
| Arayüz (Kuponlar, Maçlar, Maç detayı, Oranlarım) | hazır — yalnızca JSON okur, yerelde çalışır |

## Kurulum

```bash
cp .env.example .env                       # anahtarları doldur (şimdilik gerekmiyor)
python3 -m venv py/.venv
py/.venv/bin/pip install -e "py[dev]"
py/.venv/bin/python -m kupon.veri hepsi    # indir + birleştir + rapor + JSON
py/.venv/bin/python -m kupon.model geriye-test            # model testi + docs/model_raporu.md
py/.venv/bin/python -m kupon.model tahmin Galatasaray Fenerbahçe --tarih 2026-12-01
py/.venv/bin/python -m kupon.guncel cek                  # güncel oranlar (ODDS_API_KEY gerekir)
py/.venv/bin/python -m kupon.oneri oner --kupon 3 --mac 3
py/.venv/bin/python -m kupon.oneri oranlarim K1 1,85 2,10 1,70
cd py && .venv/bin/python -m pytest -q     # testler

py/.venv/bin/python -m kupon.arayuz       # maç detayları (kupon.guncel cek bunu da üretir)
cd web && npm install && npm run build && npm start   # http://127.0.0.1:3000
```

## Veri akışı

```
football-data.co.uk  ──indir──▶  data/ham/T1_*.csv
                     ──birlestir──▶  data/kupon.sqlite (maclar)  +  docs/veri_raporu.md
                     ──kopru──▶  data/export/*.json  ──▶  web/ (Next.js)
```
