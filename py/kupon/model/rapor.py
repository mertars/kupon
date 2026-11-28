"""docs/model_raporu.md üretimi.

Özet cümleler elle yazılmaz; sayılardan kurallarla türetilir (ör. güven
aralığı sıfırı kapsıyorsa "kanıtlanmadı"). Böylece metin sonuca göre
"güzelleştirilemez".
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from kupon.ayarlar import DOCS_DIZINI
from kupon.model.piyasa import KAYNAK_ADI


def s(x, d: int = 3) -> str:
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return "—"
    return f"{x:.{d}f}".replace(".", ",")


def y(x, d: int = 1) -> str:
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return "—"
    return ("+" if x > 0 else "") + f"{100 * x:.{d}f}".replace(".", ",") + "%"


def yz(x, d: int = 1) -> str:
    """İşaretsiz yüzde (isabet oranı gibi)."""
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return "—"
    return f"{100 * x:.{d}f}".replace(".", ",") + "%"


def _fark_hukmu(r: pd.Series) -> str:
    if r["ci_alt"] > 0:
        return "model **daha kötü** (GA tamamen > 0)"
    if r["ci_ust"] < 0:
        return "model **daha iyi** (GA tamamen < 0)"
    return "fark **ayırt edilemiyor** (GA 0'ı kapsıyor)"


def _deger_hukmu(sim: pd.DataFrame) -> list[str]:
    satir = []
    oynanan = sim[sim["bahis"] > 0]
    kanitli = oynanan[oynanan["roi_ci_alt"] > 0]
    pozitif = oynanan[(oynanan["roi"] > 0) & (oynanan["roi_ci_alt"] <= 0)]
    if len(kanitli):
        satir.append(f"{len(kanitli)} / {len(oynanan)} kombinasyonda ROI pozitif ve %95 GA sıfırın üstünde. "
                     f"{len(oynanan)} kombinasyon denendiği için en az biri şans eseri de böyle çıkabilir; "
                     "bu tek başına kanıt sayılmamalı.")
    if len(pozitif):
        satir.append(f"{len(pozitif)} kombinasyonda ROI pozitif ama GA sıfırı kapsıyor: **kâr kanıtlanmadı.**")
    if not len(kanitli) and not len(pozitif):
        satir.append("**Kâr çıkmadı.** Denenen hiçbir model/pazar/eşik kombinasyonunda ROI pozitif değil.")
    elif not len(kanitli):
        satir.append("Sonuç: **güvenilir bir kâr çıkmadı.**")
    return satir


def markdown(sonuc: dict) -> str:
    m = sonuc["meta"]
    t: pd.DataFrame = sonuc["tahminler"]
    olc: pd.DataFrame = sonuc["olcutler"]
    kar: pd.DataFrame = sonuc["karsilastirma"]
    sim: pd.DataFrame = sonuc["simulasyon"]
    kal: pd.DataFrame = sonuc["kalibrasyon"]
    p = m["parametreler"]
    L: list[str] = []
    a = L.append

    a("# Model raporu: Süper Lig, walk-forward geriye dönük test")
    a("")
    a(f"Üretim: {m['calistirma_zamani']} · Komut: `python -m kupon.model geriye-test` · "
      f"Veri: {m['maclar_satir']} maç, son maç {m['maclar_son_tarih']}")
    a("")
    a("Bu rapor otomatik üretilir. Özet cümleler sayılardan kurallarla türetilir.")
    a("")

    # ---------------------------------------------------------------- özet
    tum = olc[olc["kapsam"] == "tum"].set_index(["pazar", "model"])
    a("## Özet")
    a("")
    a(f"- Test: {m['test_sezonlari'][0]} – {m['test_sezonlari'][-1]} ({len(m['test_sezonlari'])} tamamlanmış sezon), "
      f"**{m['test_mac']} maç**. Hükmen {m['hukmen_disarida']} maç testte de eğitimde de yok.")
    for model in ("Dixon-Coles", "Elo"):
        r = kar[(kar["pazar"] == "1x2") & (kar["model"] == model) & (kar["olcut"] == "rps")].iloc[0]
        a(f"- 1X2, {model} vs piyasa (RPS): {s(tum.loc[('1x2', model), 'rps'], 4)} vs "
          f"{s(tum.loc[('1x2', 'Piyasa (Shin)'), 'rps'], 4)} → {_fark_hukmu(r)}.")
    r = kar[(kar["pazar"] == "au25") & (kar["olcut"] == "brier")].iloc[0]
    a(f"- 2.5 A/Ü, Dixon-Coles vs piyasa (Brier): {s(tum.loc[('au25', 'Dixon-Coles'), 'brier'], 4)} vs "
      f"{s(tum.loc[('au25', 'Piyasa (Shin)'), 'brier'], 4)} → {_fark_hukmu(r)}.")
    naif_iyi = tum.loc[("1x2", "Dixon-Coles"), "rps"] < tum.loc[("1x2", "Naif"), "rps"]
    a(f"- Dixon-Coles naif kıyastan (geçmiş sıklıklar) {'iyi' if naif_iyi else '**iyi değil**'}: "
      f"RPS {s(tum.loc[('1x2', 'Dixon-Coles'), 'rps'], 4)} vs {s(tum.loc[('1x2', 'Naif'), 'rps'], 4)}.")
    dc_au, naif_au = tum.loc[("au25", "Dixon-Coles"), "brier"], tum.loc[("au25", "Naif"), "brier"]
    if round(dc_au, 4) < round(naif_au, 4):
        h = "iyi"
    elif round(dc_au, 4) == round(naif_au, 4):
        h = "**daha iyi değil** (eşit)"
    else:
        h = "**daha kötü**"
    a(f"- 2.5 A/Ü'de Dixon-Coles naif kıyastan {h}: Brier {s(dc_au, 4)} vs {s(naif_au, 4)}, "
      f"log loss {s(tum.loc[('au25', 'Dixon-Coles'), 'log_loss'], 4)} vs {s(tum.loc[('au25', 'Naif'), 'log_loss'], 4)}.")
    a("- Değer simülasyonu: " + " ".join(_deger_hukmu(sim)))
    a("")

    # ---------------------------------------------------------------- yöntem
    a("## Yöntem")
    a("")
    a("### Gelecek sızıntısına karşı")
    a("")
    a("- Her test maçı **yalnızca o maçın gününden önceki** (aynı gün hariç) maçlarla tahmin edildi. Aynı gün oynanan "
      "maçlar birbirini görmez. Bu kural kodda kontrol ediliyor (`DCModeli.egit` ihlalde hata verir) ve testle doğrulanıyor: "
      "gelecekteki skorlar değiştirildiğinde tahmin değişmiyor.")
    a("- **Dixon-Coles** her maç günü yeniden eğitildi (o günden önceki 4 yıl).")
    a("- **Elo** puanları kronolojik güncellendi; maç öncesi puan kullanıldı. Elo puanını 1X2'ye çeviren sıralı "
      "lojistik model her test sezonunun başında, o tarihten önceki 10 sezonla eğitildi.")
    a("- **Hükmen** (`hukmen = 1`) maçlar ne eğitime ne değerlendirmeye girdi; Elo puanını da değiştirmedi.")
    a("")
    a("### Önceden sabitlenen ayarlar")
    a("")
    a("Aşağıdakilerin hiçbiri test sonuçlarına bakılarak seçilmedi:")
    a("")
    a(f"| Ayar | Değer |")
    a("|---|---|")
    a(f"| Dixon-Coles zaman ağırlığı ξ | {p['dc_xi']} / gün (penaltyblog varsayılanı; yarı ömür ≈ 385 gün) |")
    a(f"| Dixon-Coles eğitim penceresi | {p['dc_pencere_gun']} gün |")
    a("| Görülmemiş takım (DC) | en zayıf 3 takımın hücum/savunma ortalaması; tahmin işaretlenir |")
    a(f"| Elo | K = {p['elo']['k']}, ev avantajı {p['elo']['ev_avantaji']}, gol farkı çarpanı (World Football Elo), "
      f"sezon başı %{int(100 * p['elo']['sezon_geri_cekme'])} ortalamaya çekme |")
    a("| Elo yükselen takım | önceki sezonun en düşük 3 puanının ortalaması |")
    a(f"| Naif kıyas | önceki {p['naif_sezon']} sezonun 1/X/2 ve 2.5 üst sıklığı |")
    a("| Piyasa oranı | maç öncesi (kapanış değil); kaynak sırası Pinnacle → Bet365 → ortalama |")
    a("| Marj ayıklama | Shin |")
    a(f"| Değer eşikleri | {', '.join(s(e, 2) for e in p['esikler'])} (model − piyasa olasılığı) |")
    a("")
    a("### Piyasa kaynağı (hangi maçta hangisi)")
    a("")
    kd = t.groupby("sezon").agg(
        ps_1x2=("piyasa_kaynak_1x2", lambda v: int((v == "ps").sum())),
        b365_1x2=("piyasa_kaynak_1x2", lambda v: int((v == "b365").sum())),
        ort_1x2=("piyasa_kaynak_1x2", lambda v: int((v == "ort").sum())),
        yok_1x2=("piyasa_kaynak_1x2", lambda v: int(v.isna().sum())),
        ps_au=("piyasa_kaynak_au", lambda v: int((v == "ps").sum())),
        b365_au=("piyasa_kaynak_au", lambda v: int((v == "b365").sum())),
        ort_au=("piyasa_kaynak_au", lambda v: int((v == "ort").sum())),
        yok_au=("piyasa_kaynak_au", lambda v: int(v.isna().sum())),
        marj=("marj_1x2", "mean"),
    )
    a("Maç başına kaynak `model_tahminleri.piyasa_kaynak_1x2` / `piyasa_kaynak_au` sütunlarında.")
    a("")
    a("| Sezon | 1X2: Pinnacle | Bet365 | Ortalama | Yok | A/Ü: Pinnacle | Bet365 | Ortalama | Yok | Ort. 1X2 marjı |")
    a("|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|")
    for sezon, r in kd.iterrows():
        n = {k: int(r[k]) for k in kd.columns if k != "marj"}
        a(f"| {sezon} | {n['ps_1x2']} | {n['b365_1x2']} | {n['ort_1x2']} | {n['yok_1x2']} | {n['ps_au']} | "
          f"{n['b365_au']} | {n['ort_au']} | {n['yok_au']} | {y(r.marj)} |")
    a("")

    # ---------------------------------------------------------------- ölçütler
    a("## Ölçütler (düşük = iyi)")
    a("")
    a("Tüm modeller aynı maç kümesinde ölçüldü (piyasa olasılığı olan maçlar). RPS: sıralı olasılık skoru. "
      "Brier (1X2): üç sınıfın kare hatası toplamı (0–2). Brier (A/Ü): (p_üst − o)², 0–1. Log loss: doğal log.")
    a("")
    a("### Tüm test, 1X2")
    a("")
    a("| Model | Maç | RPS | Brier | Log loss |")
    a("|---|--:|--:|--:|--:|")
    for model, r in tum.xs("1x2", level="pazar").iterrows():
        a(f"| {model} | {r.n} | {s(r.rps, 4)} | {s(r.brier, 4)} | {s(r.log_loss, 4)} |")
    a("")
    a("### Tüm test, 2.5 alt/üst")
    a("")
    a("| Model | Maç | Brier | Log loss |")
    a("|---|--:|--:|--:|")
    for model, r in tum.xs("au25", level="pazar").iterrows():
        a(f"| {model} | {r.n} | {s(r.brier, 4)} | {s(r.log_loss, 4)} |")
    a("")
    a("### Model − piyasa farkı (maç başına ortalama, %95 güven aralığı)")
    a("")
    a("Negatif = model piyasadan iyi. Güven aralığı maç düzeyinde eşleştirilmiş bootstrap (5000 tekrar).")
    a("")
    a("| Pazar | Model | Ölçüt | Fark | %95 GA | Hüküm |")
    a("|---|---|---|--:|---|---|")
    for _, r in kar.iterrows():
        if r.pazar == "au25" and r.olcut == "rps":
            continue  # iki seçenekte RPS = Brier
        a(f"| {'1X2' if r.pazar == '1x2' else '2.5 A/Ü'} | {r.model} | {r.olcut} | {s(r.fark, 4)} | "
          f"[{s(r.ci_alt, 4)}; {s(r.ci_ust, 4)}] | {_fark_hukmu(r)} |")
    a("")
    a("### Sezon sezon RPS (1X2)")
    a("")
    sez = olc[(olc["kapsam"] != "tum") & (olc["pazar"] == "1x2")].pivot(index="kapsam", columns="model", values="rps")
    au = olc[(olc["kapsam"] != "tum") & (olc["pazar"] == "au25")].pivot(index="kapsam", columns="model", values="brier")
    a("| Sezon | Dixon-Coles | Elo | Naif | Piyasa | DC − piyasa | A/Ü Brier DC | A/Ü Brier piyasa |")
    a("|---|--:|--:|--:|--:|--:|--:|--:|")
    for sezon, r in sez.iterrows():
        a(f"| {sezon} | {s(r['Dixon-Coles'], 4)} | {s(r['Elo'], 4)} | {s(r['Naif'], 4)} | {s(r['Piyasa (Shin)'], 4)} | "
          f"{s(r['Dixon-Coles'] - r['Piyasa (Shin)'], 4)} | {s(au.loc[sezon, 'Dixon-Coles'], 4)} | "
          f"{s(au.loc[sezon, 'Piyasa (Shin)'], 4)} |")
    a("")
    yedek = t[(t["dc_ev_yedek"] == 1) | (t["dc_dep_yedek"] == 1)]
    a(f"Dixon-Coles'un görülmemiş takım yedeğini kullandığı maç: **{len(yedek)}** "
      f"({', '.join(sorted(set(yedek.loc[yedek.dc_ev_yedek == 1, 'ev_id']) | set(yedek.loc[yedek.dc_dep_yedek == 1, 'dep_id']))) or '—'}).")
    a("")

    tani: pd.DataFrame = sonuc["tani"]
    a("### Tanı: az maçlı takımlar")
    a("")
    a("Maçtaki iki takımdan, son 4 yıllık eğitim penceresinde daha az maçı olanın maç sayısına göre RPS. "
      "Bu tablo modeli ayarlamak için kullanılmadı; zayıf noktayı göstermek için var.")
    a("")
    a("| Az maçlı takımın maç sayısı | Maç | DC RPS | Elo RPS | Piyasa RPS | DC − piyasa | Elo − piyasa |")
    a("|---|--:|--:|--:|--:|--:|--:|")
    for _, r in tani.iterrows():
        a(f"| {r.grup} | {r.n} | {s(r.rps_dc, 4)} | {s(r.rps_elo, 4)} | {s(r.rps_piyasa, 4)} | "
          f"{s(r.dc_eksi_piyasa, 4)} | {s(r.elo_eksi_piyasa, 4)} |")
    a("")
    az = tani[tani["grup"] == "1–9"]
    cok = tani[tani["grup"] == "30+"]
    if len(az) and len(cok) and az["dc_eksi_piyasa"].iloc[0] > 2 * cok["dc_eksi_piyasa"].iloc[0]:
        a(f"Dixon-Coles, eğitimde 1–9 maçı olan takımlarda (çoğunlukla yeni yükselenler, sezonun ilk haftaları) "
          f"belirgin biçimde bozuluyor: piyasaya farkı {s(az['dc_eksi_piyasa'].iloc[0], 4)}, 30+ maçta "
          f"{s(cok['dc_eksi_piyasa'].iloc[0], 4)}. Az maçla tahmin edilen hücum/savunma parametreleri uç "
          "olasılıklar üretiyor. 30+ maçlı takımlarda da model piyasadan iyi değil.")
        a("")

    # ---------------------------------------------------------------- kalibrasyon
    a("## Kalibrasyon")
    a("")
    a("Köşegene yakınlık iyi kalibrasyon demektir: \"%40\" denen olaylar yaklaşık %40 sıklıkla gerçekleşmeli.")
    a("")
    a("![1X2 kalibrasyonu](img/kalibrasyon_1x2.png)")
    a("")
    a("![2.5 üst kalibrasyonu](img/kalibrasyon_au25.png)")
    a("")
    a("Grafiğin tablo hali (n ≥ 20 kutular):")
    a("")
    a("| Pazar | Model | Kutu | Maç×seçenek | Ort. tahmin | Gözlenen |")
    a("|---|---|---|--:|--:|--:|")
    for _, r in kal[kal["n"] >= 20].iterrows():
        a(f"| {'1X2' if r.pazar == '1x2' else '2.5 üst'} | {r.model} | {s(r.alt, 1)}–{s(r.ust, 1)} | {r.n} | "
          f"{s(r.ort_tahmin, 3)} | {s(r.gozlenen, 3)} |")
    a("")

    # ---------------------------------------------------------------- değer
    a("## Değer simülasyonu (sabit 1 birim bahis)")
    a("")
    a("Kural: değer = model olasılığı − piyasanın marjsız olasılığı. Maç başına pazar başına en yüksek değerli "
      "tek seçenek; değeri eşiğe eşit/büyükse, piyasa kaynağının maç öncesi oranından 1 birim. Eşikler sonuçlar "
      "görülmeden sabitlendi. ROI = toplam kâr / bahis sayısı. %95 GA: bahisler üzerinden bootstrap.")
    a("")
    a("| Model | Pazar | Eşik | Bahis | İsabet | Modelin beklediği isabet | Ort. oran | Kâr (birim) | ROI | ROI %95 GA |")
    a("|---|---|--:|--:|--:|--:|--:|--:|--:|---|")
    for _, r in sim.iterrows():
        a(f"| {r.model} | {'1X2' if r.pazar == '1x2' else '2.5 A/Ü'} | {s(r.esik, 2)} | {r.bahis} | "
          f"{yz(r.isabet) if r.bahis else '—'} | {yz(r.beklenen_isabet) if r.bahis else '—'} | {s(r.ort_oran, 2)} | "
          f"{s(r.kar, 1)} | {y(r.roi)} | "
          f"{'[' + y(r.roi_ci_alt) + '; ' + y(r.roi_ci_ust) + ']' if r.bahis else '—'} |")
    a("")
    for c in _deger_hukmu(sim):
        a(f"- {c}")
    a("- \"Modelin beklediği isabet\" ile gerçekleşen isabet arasındaki fark, modelin seçtiği bahislerde ne kadar "
      "iyimser olduğunu gösterir.")
    a("")

    # ---------------------------------------------------------------- sınırlılıklar
    a("## Sınırlılıklar")
    a("")
    a("- Yalnızca sonuç ve skor kullanıldı: kadro, sakatlık, ceza, teknik direktör değişikliği, transfer, maç "
      "yoğunluğu, motivasyon modelde yok. Piyasa bunları fiyatlıyor; modelin piyasadan geri kalmasının ana nedeni bu "
      "olabilir.")
    a("- Simülasyon oranları football-data.co.uk'un maç öncesi oranları; gerçek hayatta bu fiyatın her zaman "
      "alınabileceği, bahis limitleri ve hesap kısıtlamaları hesaba katılmadı.")
    a("- Değer simülasyonunda 15 kombinasyon denendi. Çoklu deneme nedeniyle tek bir \"pozitif\" sonuç şans "
      "eseri olabilir.")
    a("- Dixon-Coles az maçlı takımlarda (yeni yükselen takımın ilk haftaları) uç olasılıklar üretiyor; bkz. "
      "\"Tanı\". Bu, önceden sabitlenen kurulumun bir zayıflığı. Düzeltme yapılırsa aynı test sezonlarında "
      "ölçülen iyileşme iyimser olur; düzeltme yeni (görülmemiş) maçlarda ölçülmeli.")
    a("- Elo yalnızca 1X2 üretir; 2.5 A/Ü için sadece Dixon-Coles değerlendirildi.")
    a("- Elo→1X2 eşlemesi sezon başında sabitlenir; sezon içi güncellenmez.")
    a("- Devam eden 2026-27 sezonu teste alınmadı (tamamlanmamış).")
    a("")
    a("## Çıktılar")
    a("")
    a("SQLite (`data/kupon.sqlite`): `model_tahminleri` (maç başına tüm olasılıklar, piyasa kaynağı, oranlar), "
      "`model_olcutleri`, `model_piyasa_karsilastirma`, `model_kalibrasyon`, `deger_simulasyonu`, "
      "`deger_bahisleri`, `model_calistirma` (ayarlar).")
    a("")
    a("Tek maç tahmini: `python -m kupon.model tahmin Galatasaray Fenerbahçe --tarih 2026-12-01` ya da "
      "`kupon.model.tahmin.tahmin_et(...)`.")
    a("")
    a("Kaynak adları: " + ", ".join(f"`{k}` = {v}" for k, v in KAYNAK_ADI.items()) + ".")
    a("")
    return "\n".join(L)


def yaz(sonuc: dict, docs_dizini: Path = DOCS_DIZINI) -> Path:
    docs_dizini.mkdir(parents=True, exist_ok=True)
    yol = docs_dizini / "model_raporu.md"
    yol.write_text(markdown(sonuc), encoding="utf-8")
    return yol
