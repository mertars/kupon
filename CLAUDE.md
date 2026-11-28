# Kupon — proje kuralları

Süper Lig + UEFA Şampiyonlar Ligi için model tabanlı kupon **öneri** sistemi.
Python (veri + model) ve Next.js (arayüz). Arayüz dili **Türkçe**.

## Hedef

Kullanıcı örneğin "3 kupon, her biri 3 maçlı" der. Sistem o günün maçlarından
modele göre kupon önerir.

**Her maç için gösterilecekler:**
- Ne oynanacağı: 1 / X / 2 ya da 2.5 alt / üst
- Model olasılığı
- Oran ve bahisçisi
- Oranın ima ettiği olasılık (marjı ayıklanmış)
- **Değer** = model olasılığı − ima edilen olasılık (yüzde puan)
- Güven düzeyi
- Veri kalitesi
- Riskler

**Her kupon için gösterilecekler:**
- Birleşik olasılık (maçlar bağımsız varsayılırsa çarpım; bu varsayım da
  yazılır)
- Birleşik oran
- Kuponun riskleri

## Dil kuralı: "garanti" yok

- Arayüzde, metinlerde, kod yorumlarında ve commit mesajlarında şu ve benzeri
  sözler **kullanılmaz:** "garanti", "garantili", "güvenli", "kesin",
  "banko", "kaçmaz", "risksiz", "sağlam kupon", "%100".
- Sadece olasılık, oran, değer ve risk gösterilir. Örnek: "Model olasılığı
  %58, ima edilen %52, değer +6 puan". Asla "kazanır" denmez.
- Yüksek değer, düşük risk demek değildir. Her öneride riskler görünür
  olmalı.
- Kupon ekranında kısa bir not bulunur: olasılıklar model tahminidir ve
  kayıp her zaman mümkündür.

## Tasarım kuralları (arayüz)

- **Hava:** spor gazetesi / skor tablosu. Koyu, sakin, veri yoğun.
- **Tipografi:** güçlü ve okunaklı. Sayılarda `tabular-nums` kullanılır ve
  sayılar sağa hizalanır. Başlıklar kısa ve net olur.
- **Düzen:** tablolar, ince ayırıcı çizgiler, sıkı ama nefes alan
  aralıklar. Renk sadece anlam taşır: değer pozitif/negatif, veri kalitesi
  uyarısı.
- **Yasak:** mor/menekşe gradyanlar, cam efekti (glassmorphism, blur
  panel), emoji, parıltı/neon, "AI" görünümü (yapay zekâ ikonları, sihirli
  değnek, ✨, "akıllı öneri" süsü), gereksiz animasyon.
- Tüm metinler, tarih ve sayı biçimleri Türkçe olur: `tr-TR`, ondalık
  ayırıcı virgül.

## Mimari

```
py/        Python paketi `kupon` (pip ile kurulur: pip install -e "py[dev]")
  kupon/veri/   indir.py, birlestir.py, takimlar.py, sutunlar.py, rapor.py
  kupon/model/   dixon_coles.py, elo.py, piyasa.py (Shin), geriye_test.py, deger.py, tahmin.py, rapor.py
  kupon/kopru.py  SQLite → data/export/*.json
  veri/takim_adlari.csv  kaynak adı → takim_id + standart ad (sezon aralıklı)
  tests/
web/       Next.js arayüzü; sadece data/export/*.json okur
data/      ham/ (CSV), kupon.sqlite, export/ — hepsi .gitignore'da, komutla üretilir
docs/      arastirma.md, veri_raporu.md, model_raporu.md, img/ (üretilir, commit'lenir)
```

- **Köprü:** Python her şeyi SQLite'a yazar. Arayüz veritabanına doğrudan
  bağlanmaz; `python -m kupon.kopru` komutunun ürettiği JSON zarfını
  (`{sema, ad, olusturulma, kaynak, satir_sayisi, veri}`) okur. Şema
  değişirse `SEMA_SURUMU` artırılır.
- **Gizli anahtarlar** sadece kökteki `.env` dosyasında durur
  (`.env.example` şablondur). Kodda, logda ve JSON çıktılarında anahtar
  bulunmaz. Arayüze anahtar gönderilmez.

## Komutlar

```bash
python3 -m venv py/.venv && py/.venv/bin/pip install -e "py[dev]"
py/.venv/bin/python -m kupon.veri hepsi       # indir + birleştir + rapor + JSON
py/.venv/bin/python -m kupon.veri birlestir   # internetsiz yeniden üret
py/.venv/bin/python -m kupon.model geriye-test   # walk-forward test + docs/model_raporu.md (~1,5 dk)
py/.venv/bin/python -m kupon.model tahmin Galatasaray Fenerbahçe --tarih 2026-12-01
cd py && .venv/bin/python -m pytest -q        # testler
cd web && npm install && npm run dev          # arayüz (önce JSON üretilmiş olmalı)
```

## Veri kuralları

- Ham CSV `csv` modülüyle satır satır okunur. pandas'ın `read_csv` fonksiyonu
  başlıktan uzun satırları sessizce atar; bu yüzden ham okumada kullanılmaz.
- `hukmen = 1` olan maçlar tabloda kalır ama **gol modeline girmez.**
- Yeni ya da bilinmeyen takım adı birleştirmeyi durdurur. Ad
  `py/veri/takim_adlari.csv` dosyasına eklenmeden devam edilmez. Aynı ad
  farklı kulüpleri gösteriyorsa sezon aralığı kullanılır.
- Her veri sorunu kod olarak raporlanır (`docs/veri_raporu.md`). Sessizce
  düzeltme ya da silme yapılmaz.

## Model kuralları

- **Gelecek sızıntısı yok:** bir maç yalnızca tarihi o maçtan kesinlikle önce olan maçlarla tahmin edilir;
  aynı gün oynanan maçlar birbirini görmez. `kupon.model.veri.egitim_kumesi` tek giriş noktasıdır.
- `hukmen = 1` maçlar eğitime, Elo güncellemesine ve değerlendirmeye girmez.
- Model ayarları (ξ, pencere, Elo K/H, değer eşikleri) geriye dönük test sonuçlarına bakılarak
  **seçilmez.** Bir ayar değişecekse yeni ayar, ayarlamada kullanılmamış maçlarda (devam eden sezon ya da
  sonrası) ölçülür ve raporda bu ayrım yazılır.
- Piyasa olasılığı: maç öncesi oran, kaynak sırası Pinnacle → Bet365 → ortalama, marj ayıklama Shin.
  Hangi kaynağın kullanıldığı maç başına kaydedilir.
- Rapordaki özet cümleler sayılardan kurallarla üretilir; elle "güzelleştirilmez". Kâr yoksa "çıkmadı" yazılır.

## Çalışma kuralı

- Bir şeyi gerçekten çalıştırıp çıktısını görmeden "çalışıyor" denmez.
  Test edilemeyen şey "denenmedi" diye açıkça yazılır.
- Doğrulanmamış bilgi belgelerde **(doğrulanmadı)** diye işaretlenir.
- Kaynaklar ve limitler için: `docs/arastirma.md`.
