# Araştırma notları

Tarih: 2026-11-28. Bu belgedeki her bilgi ya resmi sayfadan okundu ya da bu
oturumda kurulu paket üzerinde çalıştırılarak doğrulandı. Doğrulanamayanlar
**(doğrulanmadı)** diye işaretli.

---

## 1. penaltyblog (Python)

- Sürüm **1.13.2** (PyPI, 2026-11-23). `requires_python >=3.10`, cp310–cp315
  wheel'leri var. Python 3.13'te `pip install penaltyblog` sorunsuz kuruldu ve
  aşağıdaki deneme kodu çalıştı.
- Lisans: PyPI meta verisinde lisans alanı boş **(doğrulanmadı;
  GitHub'a bu ortamdan erişim yok)**.

Doğrulanmış API yüzeyi (`dir()` ve `inspect.signature` ile):

| Alan | İçerik |
|---|---|
| `pb.models` | `PoissonGoalsModel`, `DixonColesGoalModel`, `BivariatePoissonGoalModel`, `NegativeBinomialGoalModel`, `ZeroInflatedPoissonGoalsModel`, `WeibullCopulaGoalsModel`, `BayesianGoalModel`, `HierarchicalBayesianGoalModel`, `dixon_coles_weights(dates, xi=0.0018, base_date=None)` |
| Model çıktısı | `model.predict(ev, dep)` → `FootballProbabilityGrid`: `home_win`, `draw`, `away_win`, `totals(2.5)` → (alt, tam, üst), `btts_yes`, `asian_handicap`, `exact_score`, `double_chance_*` |
| `pb.ratings` | `Elo(k=20, home_field_advantage=100)`, `PiRatingSystem`, `Massey`, `Colley` |
| `pb.implied` | `calculate_implied(odds, method=...)`. Yöntemler: `multiplicative`, `additive`, `power`, `shin`, `differential_margin_weighting`, `odds_ratio`, `logarithmic`. Marjı da döndürür |
| `pb.betting` | `identify_value_bet`, `calculate_bet_value`, `kelly_criterion`, `multiple_kelly_criterion` |
| `pb.metrics` | `rps_average`, `multiclass_brier_score`, `ignorance_score` |
| `pb.backtest` | `Backtest`, `Account`, `Context` |
| `pb.scrapers` | `FootballData`, `ClubElo`, `FBRef`, `Understat`, `FootballCharts` |

Deneme çıktısı (sentetik 300 maç):
`DixonColesGoalModel(...).fit()` → A–B için 1X2 = 0.543 / 0.213 / 0.244
(toplam 1.0), `totals(2.5)` = (0.498, 0.0, 0.502), `rho` = 0.131.
`calculate_implied([2.10, 3.40, 3.60], method="shin")` → 0.459 / 0.279 / 0.263,
marj %4.8.

**Önemli:** `pb.scrapers.FootballData` kaynak kodunda Türkiye (`T1`) yok.
Süper Lig verisini kendi indiricimizle çekeceğiz.

## 2. Modeller

- **Dixon-Coles (1997):** Poisson tabanlı gol modeli. Her takımın hücum ve
  savunma gücü, ev sahibi avantajı ve düşük skorlar (0-0, 1-0, 0-1, 1-1) için
  bir `rho` düzeltmesi içerir. Eski maçların ağırlığı zamanla üstel olarak
  azaltılır (`xi`). 1X2 ile alt/üst olasılıkları aynı skor matrisinden çıkar.
  Bu yüzden iki pazar birbiriyle tutarlı olur.
- **Elo:** Tek sayılık güç puanı; maç sonuçlarıyla güncellenir. Ev sahibi
  avantajı ve K katsayısı ayarlanır. Gol dağılımı vermediği için alt/üst
  üretmez. İki kullanım alanı var: Dixon-Coles'a karşı kontrol modeli, ve
  farklı liglerden takımları karşılaştırmak (Şampiyonlar Ligi).
- **Değerlendirme:** Sezon içinde ileriye doğru tahmin (walk-forward). Başarı
  RPS ve Brier ile ölçülecek, kalibrasyon eğrisiyle kontrol edilecek.
  Karşılaştırma tabanı kapanış oranlarından marjı ayıklanmış olasılıklar
  olacak.

## 3. Açık kaynak projeler

- **penaltyblog:** modelleme, marj ayıklama ve geri test için en eksiksiz
  Python paketi. Ana araç bu olacak.
- **georgedouzas/sports-betting:** scikit-learn tabanlı veri yükleyiciler,
  geri test ve değerli bahis aracı. Fikir kaynağı, bağımlılık olarak
  kullanılmayacak.
- **pl-winner:** Dixon-Coles ve Monte Carlo ile Premier League tahmini. Yazar,
  modelin transfer, teknik direktör değişikliği ve yorgunluğu görmediğini
  açıkça not ediyor. Bu sınırlamalar bizim "riskler" alanımıza da girecek.
- soccerdata, goalmodel (R), ClubElo **(bu oturumda doğrulanmadı)**.
  ClubElo ligler arası Elo puanı yayınlıyor ve penaltyblog'da `ClubElo`
  çekicisi var. Kullanılacaksa `api.clubelo.com` için ağ izni gerekir.

## 4. Veri kaynakları

### 4.1 football-data.co.uk (geçmiş veri, Süper Lig)
- Adres şablonu: `https://www.football-data.co.uk/mmz4281/{yyyy}/T1.csv`.
  `www.` adresi `football-data.co.uk` adresine yönlendiriyor, ikisine de izin
  verildi.
- Sonuç, devre skoru, istatistik, açılış ve kapanış oranları içeriyor.
  Kapanış oranları bahisçi kısaltmasından sonra `C` ile gelir (`B365CH`,
  `AvgCH`). Eski sezonlarda ortalama ve en yüksek oran `BbAv*` / `BbMx*`
  sütunlarında (`notes.txt`).
- `fixtures.csv`: önümüzdeki maçları 1X2, 2.5 alt/üst ve Asya handikap
  oranlarıyla anahtar istemeden veriyor. Kontrol anında 9 Süper Lig maçı
  vardı (ör. `T1,27/11/2026,17:00,Alanyaspor,Konyaspor`). Şampiyonlar Ligi
  bu dosyada yok.

### 4.2 football-data.org v4 (fikstür ve sonuç)
Kaynak: `/pricing`, `/coverage`, `docs.../policies.html`, `docs.../lookup_tables.html`.

- Kimlik doğrulama: `X-Auth-Token` başlığı. Kalan hakkı `X-RequestsAvailable`
  ve `X-RequestCounter-Reset` başlıkları gösterir.
- **Ücretsiz plan (€0):** 12 yarışma, skorlar ve fikstürler gecikmeli,
  dakikada 10 istek. Ücretsiz listede **Şampiyonlar Ligi (`CL`) var.**
- **Süper Lig (`TSL`) ücretsiz planda yok.** Kapsam tablosunda Tier 1 ve
  Tier 2'de işaretsiz, **Tier 3'te (Advanced, €99/ay)** açık.
- Oranlar: maç nesnesinde `odds.homeWin/draw/awayWin` alanı var. Ancak
  "Odds Add-On" €15/ay ve **ücretli bir ana plan gerektiriyor**. Ücretsiz
  planda oran yok.
- Uç noktalar: `/v4/matches?dateFrom=&dateTo=` (dateTo dahil değil),
  `/v4/competitions/CL/matches`, `date=TODAY|TOMORROW` kısayolları.
- Belgeler arası çelişki: policies sayfası Standard plan için dakikada 30
  istek diyor, pricing sayfası 60 diyor.
- Ücretsiz planda kaç sezon geçmiş veri verildiği **doğrulanmadı.** "ML
  Pack Light" planı "10 sezon geçmiş" vaat ettiğine göre ücretsiz plan daha
  az veriyor olabilir; token alınınca denenecek.

**Ücretsiz plan yeter mi?** ŞL fikstürü ve sonuçları için evet: günde
birkaç istek yeterli, sınır dakikada 10. Süper Lig ve her türlü oran için
hayır.

### 4.3 The Odds API v4 (güncel oranlar)
Kaynak: ana sayfadaki plan tablosu, `/liveapi/guides/v4/`, `sports-apis`,
`betting-markets`, `bookmaker-apis` ve FAQ sayfaları.

- Spor anahtarları ikisi de mevcut: `soccer_turkey_super_league`,
  `soccer_uefa_champs_league`.
- **Ücretsiz plan (Starter):** ayda **500 kredi**, tüm sporlar, "çoğu"
  bahisçi, tüm pazarlar. **Geçmiş oranlar ücretsiz planda yok** (plan
  tablosunda üstü çizili). Krediler her ayın 1'inde sıfırlanır.
- Ücretli planlar: $30 (20 bin kredi), $59 (100 bin), $119 (5 milyon),
  $249 (15 milyon) aylık.
- Kredi maliyetleri:
  - `/odds`: **pazar başına bölge başına 1 kredi.** Veri dönmeyen pazar ve
    boş yanıt sayılmaz.
  - `/sports` ve `/events` (fikstür, oransız): **0 kredi.**
  - `/scores`: 1 kredi; `daysFrom` verilirse 2.
  - `/events/{id}/odds`: ek pazarlar için tek tek maç bazında.
- Pazarlar: `h2h` futbolda beraberliği de içerir, yani 1X2 tek pazarda gelir.
  `totals` (alt/üst) var, ama belgeye göre "çoğunlukla ABD sporlarında". Süper
  Lig için gerçekten dönüp dönmediği **anahtar alınınca denenecek.**
- `eu` bölgesi bahisçileri: Pinnacle (açık siteden, gecikmeli olabilir),
  1xBet, Betfair Exchange, Unibet, William Hill, Marathonbet, Betsson, Tipico
  ve diğerleri.
- Kalan kota `x-requests-remaining`, `x-requests-used` ve `x-requests-last`
  başlıklarından okunur.

**Ücretsiz plan yeter mi?** Günlük kullanım için evet. Bir çağrı `eu`
bölgesi ile `h2h` ve `totals` pazarlarını kapsarsa lig başına 2 kredi tutar.
Ayda yaklaşık 20 maç günü (Süper Lig ~12, ŞL ~8) için günde 2 yenileme
yapılırsa 20 × 2 × 2 = **~80 kredi/ay** harcanır; 500'ün çok altında.
Fikstür `/events` ile bedava alınır. **Yetmeyen tek şey geçmiş oranlar;**
geri test için football-data.co.uk kapanış oranları kullanılacak.

## 5. Kararlar

1. **Geçmiş veri:** Süper Lig için football-data.co.uk, 1994/95'ten bugüne
   tek tabloda (bu adımda yapılıyor).
2. **Ana model:** penaltyblog `DixonColesGoalModel` ve zaman ağırlığı. `xi`
   değeri geri testte RPS'e göre seçilecek. 1X2 ve 2.5 alt/üst aynı
   modelden çıkacak.
3. **Kontrol modeli:** `pb.ratings.Elo`. Dixon-Coles ile Elo arasındaki büyük
   fark "risk" olarak gösterilecek.
4. **İma edilen olasılık:** 1X2'de `shin`, iki seçenekli pazarlarda `power`
   yöntemi. Geri testte `multiplicative` ile karşılaştırılacak.
   **Değer = model olasılığı − marjı ayıklanmış olasılık.** Ham `1/oran`
   da ayrıca saklanacak.
5. **Güncel oranlar:** The Odds API ücretsiz planı. Süper Lig için yedek
   kaynak `fixtures.csv`.
6. **ŞL fikstürü ve sonuçları:** football-data.org ücretsiz planı (`CL`).
   ŞL'de takımlar farklı liglerden geldiği için Süper Lig modeli tek başına
   yetmez. Ligler arası Elo (ClubElo) gerekecek; ŞL tahminlerinde güven
   düzeyi daha düşük gösterilecek.
7. Maç ve oran çekme kodu bu adımda yazılmadı; sadece belgelendi.

## Kaynaklar
- https://pypi.org/pypi/penaltyblog/json
- https://penaltyblog.readthedocs.io/en/latest/models/overview.html
- https://www.football-data.co.uk/notes.txt, https://www.football-data.co.uk/fixtures.csv
- https://www.football-data.org/pricing, https://www.football-data.org/coverage
- https://docs.football-data.org/general/v4/policies.html, .../lookup_tables.html, .../match.html, .../index.html
- https://the-odds-api.com/ (plan tablosu), https://the-odds-api.com/liveapi/guides/v4/
- https://the-odds-api.com/sports-odds-data/sports-apis.html, .../betting-markets.html, .../bookmaker-apis.html, https://the-odds-api.com/manage/faqs.html
- https://github.com/georgedouzas/sports-betting, https://github.com/t-rhex/pl-winner (arama sonucundan; sayfa açılmadı)
