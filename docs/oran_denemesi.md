# The Odds API deneme çekimi

Tarih: 2026-11-28, 21:36 UTC · Bölge: `eu` · Pazarlar: `h2h` (1X2) ve `totals` (alt/üst)
Komut: `python -m kupon.guncel cek` · Ham yanıtlar: `oran_cekimleri` tablosu

## Kredi

| Çağrı | Maliyet | Kalan |
|---|--:|--:|
| `/sports` | 0 | 500 |
| `/sports/soccer_turkey_super_league/events` | 0 | 500 |
| `/sports/soccer_uefa_champs_league/events` | 0 | 500 |
| `/sports/soccer_turkey_super_league/odds` | 2 | 498 |
| `/sports/soccer_uefa_champs_league/odds` | 2 | 496 |

- Bir tam çekim (iki lig, 1X2 + alt/üst, `eu`) **4 kredi** tutuyor. Belgedeki
  formülle (pazar × bölge × lig) aynı.
- Ayda 500 kredi ≈ **125 tam çekim**. Günde 2 çekim ayda yaklaşık 240 kredi
  eder. Kod sınırı aşacak çağrıyı yapmıyor (`python -m kupon.guncel kredi`).

## Maçlar

- Süper Lig: **9** yaklaşan maç (29.11 – 05.12). Şampiyonlar Ligi: **18** maç
  (08.12 – 09.12).
- `commence_time` UTC olarak geliyor. Süper Lig'deki 5 ortak maçta
  football-data.co.uk `fixtures.csv` saatleriyle birebir aynı. Kışın İngiltere
  saati UTC'ye eşit olduğu için bu, fixtures.csv'nin İngiltere saati kullandığı
  varsayımını çürütmüyor ama tek başına kanıtlamıyor da.

## Hangi bahisçiler geliyor

`eu` bölgesinde Süper Lig için **21**, Şampiyonlar Ligi için **20** bahisçi:
Pinnacle, 1xBet, Unibet (SE/NL/FR), Betsson, Nordic Bet, Marathon Bet, Coolbet,
LeoVegas, GTbets, 888sport, William Hill, Winamax (DE/FR), Betclic, PMU,
Codere, Tipico, BetOnline.ag, MyBookie.ag, Betfair ve Matchbook (borsa).

- **Pinnacle:** Süper Lig 1X2'de 9 maçın 7'sinde, Şampiyonlar Ligi'nde 18'in
  18'inde var. 2,5 alt/üstte yalnızca 2 Süper Lig maçında var.
- **2,5 alt/üst:** 27 maçın hepsinde en az bir bahisçide var. Her bahisçide yok;
  bazıları yalnızca 3,0 ya da 3,5 çizgisi veriyor. Sadece 2,5 çizgisi
  alınıyor. Pinnacle'ın çoğunlukla 2,5 vermemesi yüzünden alt/üstte referans
  genelde **bahisçi ortalaması** oluyor ve seçimlerde "Pinnacle yok" uyarısı
  çıkıyor.

## Türk siteleri (iddaa, Nesine, Misli, Bilyoner…)

**Yok.** Deneme yanıtında hiçbiri yok. The Odds API'nin tüm bölgelerdeki
bahisçi listesinde de (`sports-odds-data/bookmaker-apis.html`, ~110 bahisçi)
hiçbir Türk sitesi geçmiyor. Bu yüzden kullanıcının oynayacağı sitenin
oranları elle girilir (`python -m kupon.oneri oranlarim`).

## Oranlar makul mü

Evet. İki ayrı kontrol yapıldı:

**1. Bahisçi marjları beklenen aralıkta.** 1X2'de bahisçi başına marj
(toplam ima olasılığı − 1), iki lig birlikte, medyan:

| Bahisçi | Maç | Medyan marj | Aralık |
|---|--:|--:|---|
| Betfair (borsa) | 7 | %1,5 | %0,8 – %2,3 |
| 1xBet | 27 | %1,6 | %1,5 – %3,3 |
| Unibet (SE/NL) | 27 | %2,4 | %1,7 – %9,2 |
| Nordic Bet | 27 | %4,2 | %3,6 – %8,3 |
| Pinnacle | 25 | %4,9 | %3,8 – %6,4 |
| Betsson | 27 | %5,5 | %4,5 – %7,8 |
| William Hill | 18 | %9,4 | %7,8 – %12,2 |
| Winamax (FR) | 27 | %12,1 | %11,1 – %19,0 |
| Betclic (FR) | 27 | %14,0 | %12,8 – %15,1 |
| Unibet (FR) | 27 | %18,1 | %14,6 – %21,3 |

Fransız sitelerinin yüksek marjı oradaki düzenlemeyle uyumlu. Pinnacle'ın
Süper Lig marjı büyük liglerdekinden yüksek; bu da beklenen bir durum.

**2. İki bağımsız kaynak aynı maçta örtüşüyor.** Ortak 5 Süper Lig maçında
marjsız (Shin) 1X2 olasılıkları:

| Maç | The Odds API · Pinnacle (1 / X / 2) | fixtures.csv · Bet365 (1 / X / 2) | En büyük fark |
|---|---|---|--:|
| Çorum FK – Kocaelispor | 0,481 / 0,278 / 0,241 | 0,510 / 0,267 / 0,222 | 2,9 puan |
| Eyüpspor – Başakşehir | 0,127 / 0,176 / 0,697 | 0,132 / 0,201 / 0,668 | 3,0 puan |
| Fenerbahçe – Erzurumspor FK | 0,799 / 0,135 / 0,066 | 0,771 / 0,158 / 0,071 | 2,8 puan |
| Göztepe – Trabzonspor | 0,289 / 0,241 / 0,470 | 0,290 / 0,247 / 0,463 | 0,7 puan |
| Beşiktaş – Galatasaray | 0,446 / 0,256 / 0,298 | 0,464 / 0,220 / 0,316 | 3,6 puan |

Fark en fazla 3,6 puan ve favori her maçta aynı. İki kaynağın çekim zamanları
ve bahisçileri farklı olduğu için bu kadarlık fark normal.

## Takım adları

The Odds API'deki Süper Lig adlarının 4'ü veritabanıyla otomatik eşleşmedi:
`Amed SK`, `Erzurum BB`, `Gazişehir Gaziantep`, `Torku Konyaspor`. Bunlar
`py/veri/api_takim_adlari.csv` dosyasına eklendi. Erzurum BB, fixtures.csv ile
saat ve rakip üzerinden doğrulandı. Diğer üçü, 2026-27 Süper Lig'de o adla
eşleşebilecek tek kulüp olduğu için eklendi. Yeni bir ad gelirse eşleşmez ve
seçimde "takım adı eşleşmedi" uyarısı çıkar; tahminle eşleme yapılmaz.

## Sonuç

- Ücretsiz plan bu iş için yeterli: tam çekim 4 kredi ve hiçbir çekim sınırı
  aşamıyor.
- Ana olasılık için Pinnacle 1X2'de iyi kapsanıyor. Alt/üstte referans
  çoğunlukla bahisçi ortalaması ve bu uyarıyla gösteriliyor.
- Türk siteleri API'de yok; kullanıcı oranları elle girilir.
