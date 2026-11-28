# Model raporu: Süper Lig, walk-forward geriye dönük test

Üretim: 2026-11-28T21:22:51+00:00 · Komut: `python -m kupon.model geriye-test` · Veri: 10200 maç, son maç 2026-11-23

Bu rapor otomatik üretilir. Özet cümleler sayılardan kurallarla türetilir.

## Özet

- Test: 2018-19 – 2025-26 (8 tamamlanmış sezon), **2753 maç**. Hükmen 29 maç testte de eğitimde de yok.
- 1X2, Dixon-Coles vs piyasa (RPS): 0,2072 vs 0,1978 → model **daha kötü** (GA tamamen > 0).
- 1X2, Elo vs piyasa (RPS): 0,2033 vs 0,1978 → model **daha kötü** (GA tamamen > 0).
- 2.5 A/Ü, Dixon-Coles vs piyasa (Brier): 0,2492 vs 0,2411 → model **daha kötü** (GA tamamen > 0).
- Dixon-Coles naif kıyastan (geçmiş sıklıklar) iyi: RPS 0,2072 vs 0,2268.
- 2.5 A/Ü'de Dixon-Coles naif kıyastan **daha iyi değil** (eşit): Brier 0,2492 vs 0,2492, log loss 0,6942 vs 0,6916.
- Değer simülasyonu: **Kâr çıkmadı.** Denenen hiçbir model/pazar/eşik kombinasyonunda ROI pozitif değil.

## Yöntem

### Gelecek sızıntısına karşı

- Her test maçı **yalnızca o maçın gününden önceki** (aynı gün hariç) maçlarla tahmin edildi. Aynı gün oynanan maçlar birbirini görmez. Bu kural kodda kontrol ediliyor (`DCModeli.egit` ihlalde hata verir) ve testle doğrulanıyor: gelecekteki skorlar değiştirildiğinde tahmin değişmiyor.
- **Dixon-Coles** her maç günü yeniden eğitildi (o günden önceki 4 yıl).
- **Elo** puanları kronolojik güncellendi; maç öncesi puan kullanıldı. Elo puanını 1X2'ye çeviren sıralı lojistik model her test sezonunun başında, o tarihten önceki 10 sezonla eğitildi.
- **Hükmen** (`hukmen = 1`) maçlar ne eğitime ne değerlendirmeye girdi; Elo puanını da değiştirmedi.

### Önceden sabitlenen ayarlar

Aşağıdakilerin hiçbiri test sonuçlarına bakılarak seçilmedi:

| Ayar | Değer |
|---|---|
| Dixon-Coles zaman ağırlığı ξ | 0.0018 / gün (penaltyblog varsayılanı; yarı ömür ≈ 385 gün) |
| Dixon-Coles eğitim penceresi | 1460 gün |
| Görülmemiş takım (DC) | en zayıf 3 takımın hücum/savunma ortalaması; tahmin işaretlenir |
| Elo | K = 20, ev avantajı 60, gol farkı çarpanı (World Football Elo), sezon başı %20 ortalamaya çekme |
| Elo yükselen takım | önceki sezonun en düşük 3 puanının ortalaması |
| Naif kıyas | önceki 5 sezonun 1/X/2 ve 2.5 üst sıklığı |
| Piyasa oranı | maç öncesi (kapanış değil); kaynak sırası Pinnacle → Bet365 → ortalama |
| Marj ayıklama | Shin |
| Değer eşikleri | 0,02, 0,04, 0,06, 0,08, 0,10 (model − piyasa olasılığı) |

### Piyasa kaynağı (hangi maçta hangisi)

Maç başına kaynak `model_tahminleri.piyasa_kaynak_1x2` / `piyasa_kaynak_au` sütunlarında.

| Sezon | 1X2: Pinnacle | Bet365 | Ortalama | Yok | A/Ü: Pinnacle | Bet365 | Ortalama | Yok | Ort. 1X2 marjı |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 2018-19 | 306 | 0 | 0 | 0 | 0 | 0 | 306 | 0 | +4,0% |
| 2019-20 | 302 | 4 | 0 | 0 | 302 | 4 | 0 | 0 | +4,0% |
| 2020-21 | 420 | 0 | 0 | 0 | 420 | 0 | 0 | 0 | +3,7% |
| 2021-22 | 380 | 0 | 0 | 0 | 380 | 0 | 0 | 0 | +3,0% |
| 2022-23 | 313 | 0 | 0 | 0 | 313 | 0 | 0 | 0 | +3,1% |
| 2023-24 | 379 | 1 | 0 | 0 | 380 | 0 | 0 | 0 | +3,4% |
| 2024-25 | 340 | 2 | 0 | 0 | 340 | 2 | 0 | 0 | +5,5% |
| 2025-26 | 132 | 174 | 0 | 0 | 133 | 173 | 0 | 0 | +6,7% |

## Ölçütler (düşük = iyi)

Tüm modeller aynı maç kümesinde ölçüldü (piyasa olasılığı olan maçlar). RPS: sıralı olasılık skoru. Brier (1X2): üç sınıfın kare hatası toplamı (0–2). Brier (A/Ü): (p_üst − o)², 0–1. Log loss: doğal log.

### Tüm test, 1X2

| Model | Maç | RPS | Brier | Log loss |
|---|--:|--:|--:|--:|
| Dixon-Coles | 2753 | 0,2072 | 0,6067 | 1,0182 |
| Elo | 2753 | 0,2033 | 0,5983 | 1,0016 |
| Naif | 2753 | 0,2268 | 0,6474 | 1,0708 |
| Piyasa (Shin) | 2753 | 0,1978 | 0,5860 | 0,9843 |

### Tüm test, 2.5 alt/üst

| Model | Maç | Brier | Log loss |
|---|--:|--:|--:|
| Dixon-Coles | 2753 | 0,2492 | 0,6942 |
| Naif | 2753 | 0,2492 | 0,6916 |
| Piyasa (Shin) | 2753 | 0,2411 | 0,6747 |

### Model − piyasa farkı (maç başına ortalama, %95 güven aralığı)

Negatif = model piyasadan iyi. Güven aralığı maç düzeyinde eşleştirilmiş bootstrap (5000 tekrar).

| Pazar | Model | Ölçüt | Fark | %95 GA | Hüküm |
|---|---|---|--:|---|---|
| 1X2 | Dixon-Coles | rps | 0,0094 | [0,0069; 0,0118] | model **daha kötü** (GA tamamen > 0) |
| 1X2 | Dixon-Coles | log_loss | 0,0339 | [0,0244; 0,0440] | model **daha kötü** (GA tamamen > 0) |
| 1X2 | Dixon-Coles | brier | 0,0207 | [0,0154; 0,0258] | model **daha kötü** (GA tamamen > 0) |
| 1X2 | Elo | rps | 0,0055 | [0,0035; 0,0076] | model **daha kötü** (GA tamamen > 0) |
| 1X2 | Elo | log_loss | 0,0173 | [0,0108; 0,0237] | model **daha kötü** (GA tamamen > 0) |
| 1X2 | Elo | brier | 0,0122 | [0,0078; 0,0166] | model **daha kötü** (GA tamamen > 0) |
| 2.5 A/Ü | Dixon-Coles | log_loss | 0,0195 | [0,0123; 0,0274] | model **daha kötü** (GA tamamen > 0) |
| 2.5 A/Ü | Dixon-Coles | brier | 0,0081 | [0,0052; 0,0111] | model **daha kötü** (GA tamamen > 0) |

### Sezon sezon RPS (1X2)

| Sezon | Dixon-Coles | Elo | Naif | Piyasa | DC − piyasa | A/Ü Brier DC | A/Ü Brier piyasa |
|---|--:|--:|--:|--:|--:|--:|--:|
| 2018-19 | 0,2098 | 0,2075 | 0,2207 | 0,2046 | 0,0052 | 0,2399 | 0,2358 |
| 2019-20 | 0,2191 | 0,2121 | 0,2272 | 0,2115 | 0,0076 | 0,2538 | 0,2429 |
| 2020-21 | 0,2138 | 0,2120 | 0,2290 | 0,2085 | 0,0053 | 0,2546 | 0,2427 |
| 2021-22 | 0,2158 | 0,2092 | 0,2277 | 0,2059 | 0,0099 | 0,2526 | 0,2481 |
| 2022-23 | 0,2086 | 0,2078 | 0,2323 | 0,1993 | 0,0092 | 0,2506 | 0,2410 |
| 2023-24 | 0,1972 | 0,1912 | 0,2253 | 0,1857 | 0,0114 | 0,2512 | 0,2434 |
| 2024-25 | 0,1987 | 0,1927 | 0,2268 | 0,1813 | 0,0173 | 0,2418 | 0,2352 |
| 2025-26 | 0,1934 | 0,1936 | 0,2249 | 0,1845 | 0,0089 | 0,2468 | 0,2374 |

Dixon-Coles'un görülmemiş takım yedeğini kullandığı maç: **17** (adana_demirspor, altay, ankaragucu, bodrum, denizlispor, erzurumspor_fk, eyupspor, gaziantep_fk, genclerbirligi, giresunspor, hatayspor, istanbulspor, karagumruk, kocaelispor, pendikspor, samsunspor, umraniyespor).

### Tanı: az maçlı takımlar

Maçtaki iki takımdan, son 4 yıllık eğitim penceresinde daha az maçı olanın maç sayısına göre RPS. Bu tablo modeli ayarlamak için kullanılmadı; zayıf noktayı göstermek için var.

| Az maçlı takımın maç sayısı | Maç | DC RPS | Elo RPS | Piyasa RPS | DC − piyasa | Elo − piyasa |
|---|--:|--:|--:|--:|--:|--:|
| 0 (yedek) | 17 | 0,2299 | 0,1937 | 0,2097 | 0,0202 | -0,0160 |
| 1–9 | 151 | 0,2462 | 0,2104 | 0,2056 | 0,0406 | 0,0048 |
| 10–29 | 329 | 0,2216 | 0,2177 | 0,2088 | 0,0127 | 0,0088 |
| 30+ | 2256 | 0,2023 | 0,2009 | 0,1956 | 0,0067 | 0,0053 |

Dixon-Coles, eğitimde 1–9 maçı olan takımlarda (çoğunlukla yeni yükselenler, sezonun ilk haftaları) belirgin biçimde bozuluyor: piyasaya farkı 0,0406, 30+ maçta 0,0067. Az maçla tahmin edilen hücum/savunma parametreleri uç olasılıklar üretiyor. 30+ maçlı takımlarda da model piyasadan iyi değil.

## Kalibrasyon

Köşegene yakınlık iyi kalibrasyon demektir: "%40" denen olaylar yaklaşık %40 sıklıkla gerçekleşmeli.

![1X2 kalibrasyonu](img/kalibrasyon_1x2.png)

![2.5 üst kalibrasyonu](img/kalibrasyon_au25.png)

Grafiğin tablo hali (n ≥ 20 kutular):

| Pazar | Model | Kutu | Maç×seçenek | Ort. tahmin | Gözlenen |
|---|---|---|--:|--:|--:|
| 1X2 | Dixon-Coles | 0,0–0,1 | 187 | 0,070 | 0,112 |
| 1X2 | Dixon-Coles | 0,1–0,2 | 972 | 0,161 | 0,170 |
| 1X2 | Dixon-Coles | 0,2–0,3 | 3347 | 0,257 | 0,265 |
| 1X2 | Dixon-Coles | 0,3–0,4 | 1479 | 0,343 | 0,325 |
| 1X2 | Dixon-Coles | 0,4–0,5 | 1053 | 0,448 | 0,437 |
| 1X2 | Dixon-Coles | 0,5–0,6 | 660 | 0,546 | 0,538 |
| 1X2 | Dixon-Coles | 0,6–0,7 | 359 | 0,647 | 0,666 |
| 1X2 | Dixon-Coles | 0,7–0,8 | 164 | 0,743 | 0,713 |
| 1X2 | Dixon-Coles | 0,8–0,9 | 36 | 0,829 | 0,750 |
| 1X2 | Elo | 0,0–0,1 | 190 | 0,076 | 0,095 |
| 1X2 | Elo | 0,1–0,2 | 1094 | 0,158 | 0,158 |
| 1X2 | Elo | 0,2–0,3 | 3596 | 0,262 | 0,269 |
| 1X2 | Elo | 0,3–0,4 | 1111 | 0,349 | 0,338 |
| 1X2 | Elo | 0,4–0,5 | 978 | 0,448 | 0,444 |
| 1X2 | Elo | 0,5–0,6 | 654 | 0,545 | 0,520 |
| 1X2 | Elo | 0,6–0,7 | 378 | 0,644 | 0,680 |
| 1X2 | Elo | 0,7–0,8 | 193 | 0,740 | 0,731 |
| 1X2 | Elo | 0,8–0,9 | 63 | 0,834 | 0,746 |
| 1X2 | Piyasa (Shin) | 0,0–0,1 | 170 | 0,075 | 0,065 |
| 1X2 | Piyasa (Shin) | 0,1–0,2 | 962 | 0,159 | 0,135 |
| 1X2 | Piyasa (Shin) | 0,2–0,3 | 3507 | 0,257 | 0,257 |
| 1X2 | Piyasa (Shin) | 0,3–0,4 | 1337 | 0,345 | 0,337 |
| 1X2 | Piyasa (Shin) | 0,4–0,5 | 1065 | 0,446 | 0,438 |
| 1X2 | Piyasa (Shin) | 0,5–0,6 | 636 | 0,544 | 0,585 |
| 1X2 | Piyasa (Shin) | 0,6–0,7 | 356 | 0,646 | 0,680 |
| 1X2 | Piyasa (Shin) | 0,7–0,8 | 171 | 0,743 | 0,778 |
| 1X2 | Piyasa (Shin) | 0,8–0,9 | 51 | 0,828 | 0,863 |
| 2.5 üst | Dixon-Coles | 0,2–0,3 | 57 | 0,259 | 0,404 |
| 2.5 üst | Dixon-Coles | 0,3–0,4 | 211 | 0,363 | 0,474 |
| 2.5 üst | Dixon-Coles | 0,4–0,5 | 819 | 0,458 | 0,493 |
| 2.5 üst | Dixon-Coles | 0,5–0,6 | 1080 | 0,548 | 0,538 |
| 2.5 üst | Dixon-Coles | 0,6–0,7 | 504 | 0,639 | 0,587 |
| 2.5 üst | Dixon-Coles | 0,7–0,8 | 60 | 0,733 | 0,767 |
| 2.5 üst | Piyasa (Shin) | 0,3–0,4 | 21 | 0,382 | 0,381 |
| 2.5 üst | Piyasa (Shin) | 0,4–0,5 | 788 | 0,464 | 0,457 |
| 2.5 üst | Piyasa (Shin) | 0,5–0,6 | 1458 | 0,545 | 0,514 |
| 2.5 üst | Piyasa (Shin) | 0,6–0,7 | 425 | 0,635 | 0,680 |
| 2.5 üst | Piyasa (Shin) | 0,7–0,8 | 58 | 0,733 | 0,862 |

## Değer simülasyonu (sabit 1 birim bahis)

Kural: değer = model olasılığı − piyasanın marjsız olasılığı. Maç başına pazar başına en yüksek değerli tek seçenek; değeri eşiğe eşit/büyükse, piyasa kaynağının maç öncesi oranından 1 birim. Eşikler sonuçlar görülmeden sabitlendi. ROI = toplam kâr / bahis sayısı. %95 GA: bahisler üzerinden bootstrap.

| Model | Pazar | Eşik | Bahis | İsabet | Modelin beklediği isabet | Ort. oran | Kâr (birim) | ROI | ROI %95 GA |
|---|---|--:|--:|--:|--:|--:|--:|--:|---|
| Dixon-Coles | 1X2 | 0,02 | 2247 | 31,7% | 40,3% | 3,49 | -241,9 | -10,8% | [-16,9%; -4,5%] |
| Dixon-Coles | 1X2 | 0,04 | 1547 | 30,6% | 42,1% | 3,51 | -202,7 | -13,1% | [-20,5%; -5,6%] |
| Dixon-Coles | 1X2 | 0,06 | 992 | 31,2% | 45,2% | 3,40 | -152,1 | -15,3% | [-24,0%; -6,1%] |
| Dixon-Coles | 1X2 | 0,08 | 630 | 32,2% | 48,0% | 3,34 | -82,3 | -13,1% | [-24,3%; -1,2%] |
| Dixon-Coles | 1X2 | 0,10 | 394 | 33,0% | 50,5% | 3,35 | -50,5 | -12,8% | [-26,1%; +1,0%] |
| Elo | 1X2 | 0,02 | 2197 | 34,8% | 42,6% | 3,26 | -228,7 | -10,4% | [-16,4%; -4,4%] |
| Elo | 1X2 | 0,04 | 1452 | 37,0% | 46,1% | 3,04 | -112,2 | -7,7% | [-14,9%; -0,4%] |
| Elo | 1X2 | 0,06 | 952 | 37,8% | 48,6% | 2,92 | -78,2 | -8,2% | [-16,6%; +0,4%] |
| Elo | 1X2 | 0,08 | 596 | 37,1% | 50,4% | 2,84 | -70,4 | -11,8% | [-22,1%; -1,2%] |
| Elo | 1X2 | 0,10 | 344 | 39,8% | 52,5% | 2,79 | -14,3 | -4,1% | [-17,1%; +9,8%] |
| Dixon-Coles | 2.5 A/Ü | 0,02 | 2085 | 48,1% | 56,1% | 2,02 | -130,8 | -6,3% | [-10,5%; -2,1%] |
| Dixon-Coles | 2.5 A/Ü | 0,04 | 1500 | 47,1% | 57,6% | 2,04 | -118,8 | -7,9% | [-13,0%; -3,0%] |
| Dixon-Coles | 2.5 A/Ü | 0,06 | 1014 | 44,2% | 59,1% | 2,07 | -136,7 | -13,5% | [-19,4%; -7,4%] |
| Dixon-Coles | 2.5 A/Ü | 0,08 | 673 | 44,4% | 60,7% | 2,09 | -81,2 | -12,1% | [-19,4%; -4,5%] |
| Dixon-Coles | 2.5 A/Ü | 0,10 | 443 | 42,4% | 62,4% | 2,11 | -67,1 | -15,1% | [-24,8%; -5,7%] |

- **Kâr çıkmadı.** Denenen hiçbir model/pazar/eşik kombinasyonunda ROI pozitif değil.
- "Modelin beklediği isabet" ile gerçekleşen isabet arasındaki fark, modelin seçtiği bahislerde ne kadar iyimser olduğunu gösterir.

## Sınırlılıklar

- Yalnızca sonuç ve skor kullanıldı: kadro, sakatlık, ceza, teknik direktör değişikliği, transfer, maç yoğunluğu, motivasyon modelde yok. Piyasa bunları fiyatlıyor; modelin piyasadan geri kalmasının ana nedeni bu olabilir.
- Simülasyon oranları football-data.co.uk'un maç öncesi oranları; gerçek hayatta bu fiyatın her zaman alınabileceği, bahis limitleri ve hesap kısıtlamaları hesaba katılmadı.
- Değer simülasyonunda 15 kombinasyon denendi. Çoklu deneme nedeniyle tek bir "pozitif" sonuç şans eseri olabilir.
- Dixon-Coles az maçlı takımlarda (yeni yükselen takımın ilk haftaları) uç olasılıklar üretiyor; bkz. "Tanı". Bu, önceden sabitlenen kurulumun bir zayıflığı. Düzeltme yapılırsa aynı test sezonlarında ölçülen iyileşme iyimser olur; düzeltme yeni (görülmemiş) maçlarda ölçülmeli.
- Elo yalnızca 1X2 üretir; 2.5 A/Ü için sadece Dixon-Coles değerlendirildi.
- Elo→1X2 eşlemesi sezon başında sabitlenir; sezon içi güncellenmez.
- Devam eden 2026-27 sezonu teste alınmadı (tamamlanmamış).

## Çıktılar

SQLite (`data/kupon.sqlite`): `model_tahminleri` (maç başına tüm olasılıklar, piyasa kaynağı, oranlar), `model_olcutleri`, `model_piyasa_karsilastirma`, `model_kalibrasyon`, `deger_simulasyonu`, `deger_bahisleri`, `model_calistirma` (ayarlar).

Tek maç tahmini: `python -m kupon.model tahmin Galatasaray Fenerbahçe --tarih 2026-12-01` ya da `kupon.model.tahmin.tahmin_et(...)`.

Kaynak adları: `ps` = Pinnacle, `b365` = Bet365, `ort` = Piyasa ortalaması.
