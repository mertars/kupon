"""Veri kalitesi raporu: `docs/veri_raporu.md` ve `data/export/veri_raporu.json`."""

from __future__ import annotations

import json
from pathlib import Path

from kupon.ayarlar import DOCS_DIZINI, EXPORT_DIZINI

SORUN_ACIKLAMALARI = {
    "ICERIKSIZ_SATIR": "Tarih/takım yok, yalnızca artık hücre (ör. Excel `#REF!`). Satır alınmadı.",
    "TARIH_OKUNAMADI": "Tarih çözülemedi. Satır alınmadı.",
    "TAKIM_YOK": "Ev ya da deplasman takımı boş. Satır alınmadı.",
    "AYNI_TAKIM": "Ev ve deplasman aynı takım. Satır alınmadı.",
    "SKOR_YOK": "Maç sonu skoru boş. Satır alınmadı.",
    "SKOR_GECERSIZ": "Maç sonu skoru sayı değil. Satır alınmadı.",
    "TARIH_SEZON_DISI": "Tarih, sezonun 1 Temmuz – 31 Ağustos aralığı dışında. İşaretlendi.",
    "MS_SONUC_UYUMSUZ": "FTR skorla çelişiyor; sonuç skordan hesaplandı.",
    "IY_GECERSIZ": "Devre skoru sayı değil; boşaltıldı.",
    "IY_GOL_FAZLA": "Devre golü maç sonu golünden fazla. İşaretlendi.",
    "IY_SONUC_UYUMSUZ": "HTR devre skoruyla çelişiyor; skordan hesaplandı.",
    "ISTATISTIK_GECERSIZ": "İstatistik değeri sayı değil; boşaltıldı.",
    "ISABET_SUTTAN_FAZLA": "İsabetli şut toplam şuttan fazla. İşaretlendi.",
    "ORAN_GECERSIZ": "Oran sayı değil ya da 1.01–1000 dışında; boşaltıldı.",
    "MARJ_SUPHELI": "Tek bahisçinin 1X2 toplam ima olasılığı 1.00–1.35 dışında. İşaretlendi.",
    "FAZLA_ALAN": "Satırda başlıkta olmayan dolu alanlar vardı; `kaynak_not` sütununa taşındı.",
    "HUKMEN": "Kaynak notu maçın yarıda kaldığını/hükmen olduğunu söylüyor. `hukmen=1`.",
    "HUKMEN_OLASI": "3-0/0-3, hiç oran/istatistik/devre skoru yok. Büyük olasılıkla hükmen. `hukmen=1`.",
    "TEKRAR_AYNI": "Birebir tekrar eden satır. Tek kayda indirildi.",
    "TEKRAR_ESLESME": "Aynı sezonda aynı ev-deplasman eşleşmesi iki kez. İşaretlendi.",
    "BOS_DOSYA": "Dosya boş.",
}

# Otomatik kontrolle bulunamayan, elle eklenen bağlam notları.
BAGLAM_NOTLARI = [
    "**Saat dilimi:** `saat_kaynak` sütunu kaynakta olduğu gibidir; notes.txt saat dilimini belirtmiyor. "
    "fixtures.csv'deki Cuma 17:00 maçı (Alanyaspor–Konyaspor, 27/11/2026) TSİ 20:00 ile uyumlu, "
    "yani büyük olasılıkla Birleşik Krallık saati. **(doğrulanmadı)**",
    "**Piyasa ortalaması kaynağı değişiyor:** 2005-06 – 2018-19 arası `BbAv*`/`BbMx*` (Betbrain), "
    "2019-20 ve sonrası `Avg*`/`Max*`. `ort_kaynak` sütunu hangisi olduğunu gösterir; iki dizi doğrudan "
    "karşılaştırılırken dikkat.",
    "**Kapanış oranları** Pinnacle için 2012-13'ten, piyasa ortalaması/B365 için 2019-20'den itibaren var.",
    "**Pinnacle 2026-27'de yok:** devam eden sezonun CSV'sinde `PS*` sütunları hiç bulunmuyor. Güncel "
    "sezonda keskin piyasa referansı olarak piyasa ortalaması (`Avg*`) ya da The Odds API `eu` bölgesindeki "
    "Pinnacle kullanılmalı.",
    "**2009-10:** veride 17 takım ve 272 maç var. Ankaraspor sezon başında TFF kararıyla ligden "
    "çıkarılmıştı; o maçlar kaynakta hiç yok. **(genel bilgi, bu oturumda doğrulanmadı)**",
    "**Kayseri:** 2004'te Kayserispor ile Kayseri Erciyesspor arasında kulüp kimliği değişimi yaşandığı "
    "biliniyor. Eşleme kaynak adına göre yapıldı (`Kayseri`/`Kayserispor` → `kayserispor`, "
    "`Erciyesspor` → `kayseri_erciyesspor`). 2004 öncesi maçların modele etkisi zaman ağırlığıyla "
    "zaten çok düşük. **(genel bilgi, bu oturumda doğrulanmadı)**",
    "**Hükmen maçlar** (`hukmen=1`) tabloda tutulur ama gol modeline sokulmamalıdır.",
]


def _yuzde(v: float | None) -> str:
    return "—" if v is None else f"{v:.0f}"


def markdown(rapor: dict) -> str:
    satirlar: list[str] = []
    ekle = satirlar.append
    ekle("# Veri raporu — Süper Lig (football-data.co.uk)")
    ekle("")
    ekle(f"Üretim: {rapor['olusturulma']} · Komut: `python -m kupon.veri hepsi`")
    ekle("")
    ekle("## Özet")
    ekle("")
    ekle(f"- Toplam maç: **{rapor['toplam_mac']}**")
    ekle(f"- Sezon: **{rapor['sezon_sayisi']}** ({rapor['sezonlar'][0]['sezon']} – {rapor['sezonlar'][-1]['sezon']})")
    ekle(f"- Tarih aralığı: {rapor['ilk_tarih']} – {rapor['son_tarih']}")
    ekle(f"- Farklı takım (kalıcı kimlik): **{rapor['takim_sayisi']}**")
    hukmen = rapor["sorun_sayilari"].get("HUKMEN", 0) + rapor["sorun_sayilari"].get("HUKMEN_OLASI", 0)
    alinmayan = sum(1 for s in rapor["sorunlar"] if s["eylem"] == "satır alınmadı")
    ekle(f"- Tabloya alınmayan satır: **{alinmayan}** · Hükmen/hükmen olası işaretli maç: **{hukmen}**")
    tamam = [s for s in rapor["sezonlar"] if s["beklenen_mac"] is not None]
    uyumsuz = [s for s in tamam if s["fark"] != 0]
    ekle(f"- Tamamlanmış {len(tamam)} sezonun {len(tamam) - len(uyumsuz)} tanesinde maç sayısı = "
         f"takım × (takım − 1)")
    ekle("")

    ekle("## Sezonlar")
    ekle("")
    ekle("Kapsam sütunları: o sezondaki maçların yüzde kaçında alanın dolu olduğu.")
    ekle("")
    ekle("| Sezon | Durum | Maç | Takım | Beklenen | Fark | Boş satır | Devre | Şut | Korner | B365 | Pinnacle | Ort. | Kap. PS | Kap. ort. | 2.5 A/Ü ort. | Ort. kaynağı |")
    ekle("|---|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|---|")
    for s in rapor["sezonlar"]:
        k = s["kapsam_yuzde"]
        ekle(f"| {s['sezon']} | {s['durum']} | {s['mac']} | {s['takim_sayisi']} | "
             f"{s['beklenen_mac'] if s['beklenen_mac'] is not None else '—'} | "
             f"{s['fark'] if s['fark'] is not None else '—'} | {s['bos_satir']} | "
             f"{_yuzde(k['devre_skoru'])} | {_yuzde(k['sut_istatistigi'])} | {_yuzde(k['korner'])} | "
             f"{_yuzde(k['oran_b365'])} | {_yuzde(k['oran_pinnacle'])} | {_yuzde(k['oran_ortalama'])} | "
             f"{_yuzde(k['kapanis_pinnacle'])} | {_yuzde(k['kapanis_ortalama'])} | {_yuzde(k['au25_ortalama'])} | "
             f"{', '.join(s['ortalama_kaynagi']) or '—'} |")
    ekle("")
    eksik_ev = [(s["sezon"], s["ev_maci_eksik_takimlar"]) for s in rapor["sezonlar"] if s["ev_maci_eksik_takimlar"]]
    if eksik_ev:
        ekle("Ev maçı sayısı (takım − 1) tutmayan takımlar:")
        for sezon, d in eksik_ev:
            ekle(f"- {sezon}: " + ", ".join(f"{t} ({v:+d})" for t, v in d.items()))
        ekle("")

    ekle("## Bulunan sorunlar")
    ekle("")
    if rapor["sorun_sayilari"]:
        ekle("| Kod | Adet | Anlamı / yapılan |")
        ekle("|---|--:|---|")
        for kod, adet in rapor["sorun_sayilari"].items():
            ekle(f"| `{kod}` | {adet} | {SORUN_ACIKLAMALARI.get(kod, '')} |")
        ekle("")
        ekle("### Satır satır")
        ekle("")
        ekle("| Sezon | Kaynak satır | Maç | Kod | Açıklama | Yapılan |")
        ekle("|---|--:|---|---|---|---|")
        for s in rapor["sorunlar"][:300]:
            ekle(f"| {s['sezon']} | {s['satir'] or ''} | {s['mac']} | `{s['kod']}` | "
                 f"{s['aciklama'].replace('|', '/')} | {s['eylem']} |")
        if len(rapor["sorunlar"]) > 300:
            ekle(f"| … | | | | {len(rapor['sorunlar']) - 300} satır daha (JSON raporunda) | |")
    else:
        ekle("Sorun bulunmadı.")
    ekle("")
    ekle("Bunlara ek olarak, sorun sayılmayan biçim düzeltmeleri: boş satırlar atlandı, başlıktan kısa satırlar "
         "boş hücreyle tamamlandı, başlıktan uzun ama fazlası boş satırlar kırpıldı (sezon başına sayılar JSON'da).")
    ekle("")

    ekle("## Bağlam notları")
    ekle("")
    for n in BAGLAM_NOTLARI:
        ekle(f"- {n}")
    ekle("")

    ekle("## Takım adı standartlaştırma")
    ekle("")
    ekle("Birden fazla kaynak adı ya da dönem adı birleştirilen takımlar (`py/veri/takim_adlari.csv`):")
    ekle("")
    ekle("| takim_id | Kaynak adları | Standart adlar | Sezon | İlk – son |")
    ekle("|---|---|---|--:|---|")
    for t in rapor["takimlar"]:
        if len(t["kaynak_adlar"]) > 1 or len(t["adlar"]) > 1:
            ekle(f"| `{t['takim_id']}` | {', '.join(t['kaynak_adlar'])} | {', '.join(t['adlar'])} | "
                 f"{t['sezon_sayisi']} | {t['ilk_sezon']} – {t['son_sezon']} |")
    ekle("")
    ekle(f"Toplam {rapor['takim_sayisi']} takım kimliği. Tam liste JSON raporunda.")
    ekle("")

    ekle("## Sütun doluluğu (tüm tablo, %)")
    ekle("")
    d = rapor["sutun_doluluk_yuzde"]
    ekle("| Sütun | Dolu % |")
    ekle("|---|--:|")
    for c, v in d.items():
        if v < 100:
            ekle(f"| `{c}` | {v} |")
    ekle("")
    ekle("Listede olmayan sütunlar %100 dolu.")
    ekle("")

    ekle("## Kaynakta olup tabloya alınmayan sütunlar")
    ekle("")
    ekle("Diğer bahisçiler, Asya handikap ve 2.5 dışı pazarlar şimdilik alınmadı (ham CSV'ler duruyor). "
         "Sütun: kaç sezonda geçtiği.")
    ekle("")
    ekle(", ".join(f"`{c}` ({n})" for c, n in rapor["kullanilmayan_kaynak_sutunlar"].items()))
    ekle("")
    return "\n".join(satirlar)


def yaz(rapor: dict, docs_dizini: Path = DOCS_DIZINI, export_dizini: Path = EXPORT_DIZINI) -> tuple[Path, Path]:
    docs_dizini.mkdir(parents=True, exist_ok=True)
    export_dizini.mkdir(parents=True, exist_ok=True)
    md = docs_dizini / "veri_raporu.md"
    js = export_dizini / "veri_raporu.json"
    md.write_text(markdown(rapor), encoding="utf-8")
    js.write_text(json.dumps(rapor, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    return md, js
