# Kupon — proje kuralları

Süper Lig + UEFA Şampiyonlar Ligi için model tabanlı kupon **öneri** sistemi.
Python (veri + model) ve Next.js (arayüz). Arayüz dili **Türkçe**.

## Hedef

Kullanıcı örneğin "3 kupon, her biri 3 maçlı" der. Sistem o günün maçlarından
modele göre kupon önerir.

**Her maç için gösterilecekler:**
- Ne oynanacağı: 1 / X / 2 ya da 2.5 alt / üst
- **Olasılık = piyasanın marjsız (Shin) olasılığı** (ana olasılık)
- Oran, bahisçisi ve bahisçi marjı
- Model olasılığı yalnızca **ikincil** bilgi olarak (bkz. "Olasılık kaynağı")
- Veri kalitesi ve riskler (uyarılar)

**Her kupon için gösterilecekler:**
- Birleşik olasılık (maçlar bağımsız varsayılırsa çarpım; bu varsayım da
  yazılır) ve kaybetme olasılığı
- Birleşik oran, adil oran ve **beklenen getiri** (marj yüzünden normalde negatif)
- Risk seviyesi (sabit eşikler) ve kuponun riskleri (aynı gün, aynı lig,
  bağımlı maç, veri uyarıları)

## Olasılık kaynağı (zorunlu kural)

- Ana olasılık her yerde **piyasanın marjsız (Shin) olasılığıdır.** Referans
  bahisçi sırası: Pinnacle → Bet365 → bahisçi ortalaması; hangisi kullanıldıysa
  yazılır.
- Model (Dixon-Coles / Elo) geriye dönük testte piyasayı geçmedi
  (`docs/model_raporu.md`). Bu yüzden model yalnızca **ikincil** bilgi olarak,
  "ikincil" etiketiyle gösterilir.
- Model, **ayarda kullanılmamış maçlarda** piyasayı anlamlı biçimde geçtiği
  raporlanana kadar arayüzde, JSON'da ve metinlerde **"değer", "value",
  "edge", "model fırsat buldu"** ya da benzeri bir ifade/alan **çıkmaz.**
  Model ile piyasa arasındaki büyük fark yalnızca **belirsizlik uyarısı**
  olarak gösterilir.
- Kullanıcının kendi sitesinden girdiği oranlar (ör. Misli) sadece hesap
  içindir; hiçbir siteden otomatik oran çekilmez.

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
  kupon/guncel/  oddsapi.py (The Odds API + kredi defteri), fixtures.py (yedek), piyasa_gorunumu.py, depo.py
  kupon/oneri/   motor.py (kupon motoru), oranlarim.py (kendi oranların), depo.py
  veri/api_takim_adlari.csv  The Odds API takım adı → takim_id (yalnızca doğrulanmış eşleşmeler)
  kupon/kopru.py  SQLite → data/export/*.json
  veri/takim_adlari.csv  kaynak adı → takim_id + standart ad (sezon aralıklı)
  tests/
web/       Next.js arayüzü; sadece data/export/*.json okur ve gösterir, hiçbir sayıyı hesaplamaz.
           Formlar (kupon oluştur, oranlarım) Python komutunu çalıştırır; sonuç yine JSON'dan okunur.
           Sunucu yalnızca 127.0.0.1'de dinler (giriş/hesap yok, kişisel kullanım).
data/      ham/ (CSV), kupon.sqlite, export/ — hepsi .gitignore'da, komutla üretilir
.github/workflows/guncelle.yml  her gün 07:17 TSİ + elle: veri → oranlar → kuponlar → "veri" dalı
kupon.sh   Mac: "veri" dalından JSON indir + arayüzü aç (--hizli: indirmeden, --yerel: veriyi yerelde üret)
docs/      arastirma.md, veri_raporu.md, model_raporu.md, img/ (üretilir, commit'lenir)
```

- **Köprü:** Python her şeyi SQLite'a yazar. Arayüz veritabanına doğrudan
  bağlanmaz; `python -m kupon.kopru` komutunun ürettiği JSON zarfını
  (`{sema, ad, olusturulma, kaynak, satir_sayisi, veri}`) okur. Şema
  değişirse `SEMA_SURUMU` artırılır.
- **The Odds API:** anahtar `ODDS_API_KEY`, yalnızca `x-api-key` başlığıyla
  gönderilir (URL'ye/loga/veritabanına yazılmaz). Ayda 500 kredi sınırı kodda
  zorunlu: her ücretli çağrıdan önce tahmini maliyet + bu ayki harcama kontrol
  edilir; aşılacaksa çağrı yapılmaz. Her çekim tarih damgası ve ham yanıtla
  `oran_cekimleri` / `oran_kayitlari` tablolarına yazılır (üzerine yazılmaz).
- **Veri üretimi GitHub Actions'ta:** `ODDS_API_KEY` GitHub Secret'tır, yalnızca oran adımına
  verilir ve hiçbir adım onu yazdırmaz. Sonuç "veri" dalına **tek commit** olarak (orphan +
  force-push) yazılır: yalnızca `kuponlar.json`, `mac_detaylari.json`, `guncelleme.json`.
  SQLite ve ham CSV commit edilmez; `main` geçmişi veriyle büyümez.
- **Mac'te SQLite yoktur.** Formlar SQLite'sız çalışır: kupon oluşturma
  `python -m kupon.oneri oner --kaynak json` (girdi `mac_detaylari.json`, model bilgisi orada
  hazır); Oranlarım kupon setini `kuponlar.json`'dan okur. Hesap yine Python'dadır.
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
py/.venv/bin/python -m kupon.guncel cek          # The Odds API: SL + ŞL, 1X2 + 2.5 A/Ü (~4 kredi)
py/.venv/bin/python -m kupon.guncel yedek        # Süper Lig yedek: fixtures.csv (kredisiz)
py/.venv/bin/python -m kupon.guncel kredi        # bu ayki kredi kullanımı
py/.venv/bin/python -m kupon.oneri oner --kupon 3 --mac 3 --bas 2026-11-29 --bit 2026-12-01
py/.venv/bin/python -m kupon.oneri oranlarim K1 1,85 2,10 1,70   # kendi sitenin oranlarıyla hesap
cd py && .venv/bin/python -m pytest -q        # testler
py/.venv/bin/python -m kupon.arayuz          # maç detayları JSON'u (kupon.guncel komutları da üretir)
cd web && npm install && npm run build && npm start   # arayüz: http://127.0.0.1:3000 (yalnızca yerel)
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

- **Gelecek sızıntısı yok:** bir maç yalnızca o maçın gününden önce (aynı gün hariç) oynanan maçlarla tahmin edilir;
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
