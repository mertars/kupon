"""Kupon motoru.

Ana olasılık piyasanın marjsız (Shin) olasılığıdır. Model (Dixon-Coles/Elo)
yalnızca İKİNCİL bilgi olarak eklenir: geriye dönük testte piyasayı geçmediği
için hiçbir çıktıda "değer" ya da "fırsat" etiketi üretilmez (bkz. CLAUDE.md).

Sabit kurallar (çıktılara bakmadan önce belirlendi):
- Profil, seçimlerin piyasa olasılığı bandıyla tanımlanır (PROFILLER).
- Risk seviyesi, kuponun birleşik olasılığına göre sabit eşiklerle verilir (RISK_ESIKLERI).
- Bir kuponda bir maçtan tek seçim (1X2 ile alt/üst birlikte değil) ve aynı
  takım iki kez yok. Maçlar kuponlar arasında mümkünse tekrar kullanılmaz.
- Birleşik olasılık, maçlar bağımsız varsayılarak çarpımla hesaplanır.
"""

from __future__ import annotations

import datetime as dt
import math
from dataclasses import dataclass
from zoneinfo import ZoneInfo

import pandas as pd

from kupon.guncel.takim_eslestir import _kok

ISTANBUL = ZoneInfo("Europe/Istanbul")

PROFILLER = {
    "dusuk_risk": {"ad": "Düşük risk", "p_min": 0.60, "p_max": 1.00},
    "dengeli": {"ad": "Dengeli", "p_min": 0.45, "p_max": 0.60},
    "yuksek_oran": {"ad": "Yüksek oran", "p_min": 0.28, "p_max": 0.45},
}
PROFIL_SIRASI = ("dusuk_risk", "dengeli", "yuksek_oran")

# (alt sınır, seviye): birleşik olasılık >= alt sınır ise o seviye
RISK_ESIKLERI = ((0.30, "düşük"), (0.12, "orta"), (0.04, "yüksek"), (0.0, "çok yüksek"))

SECIM_ADI = {"1": "1 (ev sahibi)", "X": "X (beraberlik)", "2": "2 (deplasman)", "UST": "2,5 üst", "ALT": "2,5 alt"}
LIG_ADI = {"super_lig": "Süper Lig", "sampiyonlar_ligi": "Şampiyonlar Ligi"}
LIG_KISA = {"super_lig": "SL", "sampiyonlar_ligi": "ŞL"}

PAZAR_ADI = {"1x2": "1X2", "au": "2,5 alt/üst"}

# Uyarı metni → satırda gösterilecek kısa etiket (sırayla ilk eşleşen). Metinler bu modülde,
# model/tahmin.py ve arayuz.py'de üretilir; testler her metnin bir etikete düştüğünü denetler.
ETIKET_KURALLARI = (
    # Pazara özgü: 1X2 olasılığı Pinnacle'dan gelirken yalnızca alt/üst ortalamadan gelebilir.
    ("1X2 için Pinnacle oranı yok; referans Bet365", "1X2 ref: Bet365"),
    ("1X2 için Pinnacle oranı yok", "1X2 ref: ortalama"),  # Pinnacle ve Bet365 yoksa referans ortalamadır
    ("2,5 alt/üst için Pinnacle oranı yok; referans Bet365", "A/Ü ref: Bet365"),
    ("2,5 alt/üst için Pinnacle oranı yok", "A/Ü ref: ortalama"),
    ("1X2: yalnızca", "1X2: az bahisçi"),
    ("2,5 alt/üst: yalnızca", "A/Ü: az bahisçi"),
    ("Süper Lig maçı yok", "Az veri"),
    ("lig maçı, model için az veri", "Az veri"),
    ("ligde değildi", "Yeni takım"),
    ("gün eski", "Eski veri"),
    ("saat önce çekildi", "Eski oran"),
    ("yedek kaynaktan", "Yedek kaynak"),
    ("puan farklı", "Model farklı"),
    ("eşleşmedi", "Ad eşleşmedi"),
    ("aynı gün", "Aynı gün"),
    ("aynı ligde", "Aynı lig"),  # "Şampiyonlar Ligi" kuralından önce gelmeli
    ("Model bilgisi", "Model yok"),
    ("Şampiyonlar Ligi", "Model yok"),
    ("Bağımlı maç", "Bağımlı maç"),
    ("başka bir kuponda", "Maç tekrarı"),
    ("profil bandı dışından", "Bant dışı"),
    ("bulunabildi", "Eksik maç"),
    ("Uygun maç yok", "Maç yok"),
)


def uyari_etiketi(metin: str) -> str:
    for parca, etiket in ETIKET_KURALLARI:
        if parca in metin:
            return etiket
    return "Uyarı"


def etiketler(uyarilar: list[str]) -> list[str]:
    return list(dict.fromkeys(uyari_etiketi(u) for u in uyarilar))

ORAN_YAS_SAAT = 12
AZ_BAHISCI = 5
MODEL_AYRISMA = 0.10

GENEL_NOTLAR = [
    "Olasılıklar piyasanın marjsız (Shin yöntemi) olasılıklarıdır; model tahmini değildir.",
    "Model (Dixon-Coles / Elo) yalnızca ikincil bilgidir: geriye dönük testte piyasayı geçmediği için "
    "hiçbir seçim modele göre öne çıkarılmaz.",
    "Şampiyonlar Ligi maçlarında model ve geçmiş veri yok; yalnızca piyasa olasılığı kullanılır.",
    "Birleşik olasılık maçların birbirinden bağımsız olduğu varsayımıyla hesaplanır.",
    "Beklenen getiri bahisçi marjı yüzünden normalde negatiftir. Olasılıklar tahmindir; kayıp her zaman mümkündür.",
]


def takim_anahtari(mac: dict, taraf: str) -> str:
    """Takım karşılaştırma anahtarı: kimlik varsa kimlik, yoksa sadeleştirilmiş ad."""
    return mac[f"{taraf}_id"] or _kok(mac[f"{taraf}_ad"])


def secim_gosterim(secim: str, ev: str, dep: str) -> str:
    """Ekranda okunacak seçim adı (ör. "MS 1 · Fenerbahçe")."""
    return {"1": f"MS 1 · {ev}", "X": "MS X · Beraberlik", "2": f"MS 2 · {dep}",
            "UST": "2,5 Üst", "ALT": "2,5 Alt"}[secim]


def risk_seviyesi(p: float) -> str:
    for esik, ad in RISK_ESIKLERI:
        if p >= esik:
            return ad
    return RISK_ESIKLERI[-1][1]


@dataclass
class Secenek:
    mac: dict
    pazar: str
    secim: str
    olasilik: float
    oran: float
    marj: float
    en_iyi_oran: float
    en_iyi_bahisci: str
    referans_adi: str
    model: dict | None
    uyarilar: list[str]

    @property
    def takimlar(self) -> set[str]:
        return {takim_anahtari(self.mac, "ev"), takim_anahtari(self.mac, "dep")}

    def sozluk(self) -> dict:
        m = self.mac
        bas = pd.Timestamp(m["baslangic_utc"]).tz_convert(ISTANBUL)
        return {
            "olay_id": m["olay_id"], "lig": m["lig"], "lig_adi": LIG_ADI.get(m["lig"], m["lig"]),
            "lig_kisa": LIG_KISA.get(m["lig"], m["lig"]),
            "baslangic_tr": bas.isoformat(), "ev": m.get("ev_gosterim", m["ev_ad"]),
            "deplasman": m.get("dep_gosterim", m["dep_ad"]), "ev_kaynak_ad": m["ev_ad"], "dep_kaynak_ad": m["dep_ad"],
            "ev_id": m["ev_id"], "dep_id": m["dep_id"],
            "pazar": self.pazar, "secim": self.secim, "secim_adi": SECIM_ADI[self.secim],
            "secim_gosterim": secim_gosterim(self.secim, m.get("ev_gosterim", m["ev_ad"]), m.get("dep_gosterim", m["dep_ad"])),
            "olasilik": round(self.olasilik, 4),
            "oran": self.oran, "bahisci": self.referans_adi, "bahisci_marji": round(self.marj, 4),
            "en_iyi_oran": self.en_iyi_oran, "en_iyi_bahisci": self.en_iyi_bahisci,
            "oran_kaynagi": m["kaynak"], "oran_cekim_zamani_utc": m["cekim_zamani_utc"],
            "model_ikincil": self.model,
            "uyarilar": self.uyarilar,
            "uyari_etiketleri": etiketler(self.uyarilar),
        }


def _model_bilgisi(mac: dict, pazar: str, secim: str, baglam) -> tuple[dict | None, list[str]]:
    if mac["lig"] != "super_lig":
        return None, []  # genel notta belirtiliyor; her seçimde tekrar edilmez
    if baglam is None:
        return None, ["Model bilgisi hesaplanmadı"]
    if not (mac["ev_id"] and mac["dep_id"]):
        eksik = [a for a, i in ((mac["ev_ad"], mac["ev_id"]), (mac["dep_ad"], mac["dep_id"])) if not i]
        return None, [f"Takım adı eşleşmedi ({', '.join(eksik)}); model bilgisi yok"]
    t = baglam.tahmin(mac["ev_id"], mac["dep_id"], pd.Timestamp(mac["baslangic_utc"]).tz_convert(ISTANBUL).date())
    if t is None:
        return None, ["Model bilgisi yok"]
    anahtar = {"1": "1", "X": "X", "2": "2", "UST": "ust_2_5", "ALT": "alt_2_5"}[secim]
    dc = t["dixon_coles"][anahtar]
    elo = t["elo"].get(anahtar) if pazar == "1x2" else None
    return {"dixon_coles": round(dc, 4), "elo": round(elo, 4) if elo is not None else None,
            "not": "İkincil bilgi; geriye dönük testte piyasayı geçmedi."}, list(t["uyarilar"])


def secenekleri_olustur(maclar: list[dict], baglam=None, simdi: dt.datetime | None = None) -> list[Secenek]:
    simdi = simdi or dt.datetime.now(dt.timezone.utc)
    sonuc = []
    model_onbellek: dict = {}
    for m in maclar:
        yas = (simdi - pd.Timestamp(m["cekim_zamani_utc"]).to_pydatetime()).total_seconds() / 3600
        for pazar, v in m["pazarlar"].items():
            for secim, s in v["secenekler"].items():
                u = []
                if v["referans"] != "pinnacle":
                    marj = f"{100 * v['marj']:.1f}".replace(".", ",")
                    u.append(f"{PAZAR_ADI[pazar]} için Pinnacle oranı yok; referans {v['referans_adi']}, marj %{marj}")
                if v["bahisci_sayisi"] < AZ_BAHISCI:
                    u.append(f"{PAZAR_ADI[pazar]}: yalnızca {v['bahisci_sayisi']} bahisçi var")
                if yas > ORAN_YAS_SAAT:
                    u.append(f"Oranlar {yas:.0f} saat önce çekildi")
                if m["kaynak"] == "fd_fixtures":
                    u.append("Oranlar yedek kaynaktan (football-data.co.uk)")
                anahtar = (m["olay_id"], pazar, secim)
                if anahtar not in model_onbellek:
                    model_onbellek[anahtar] = _model_bilgisi(m, pazar, secim, baglam)
                model, mu = model_onbellek[anahtar]
                u += mu
                if model and abs(model["dixon_coles"] - s["olasilik"]) >= MODEL_AYRISMA:
                    u.append(f"Model ile piyasa {100 * abs(model['dixon_coles'] - s['olasilik']):.0f} puan farklı: "
                             "belirsizlik işareti")
                sonuc.append(Secenek(m, pazar, secim, s["olasilik"], s["oran"], v["marj"], s["en_iyi_oran"],
                                     s["en_iyi_bahisci"], v["referans_adi"], model, u))
    return sonuc


def _uzaklik(p: float, profil: dict) -> float:
    return 0.0 if profil["p_min"] <= p < profil["p_max"] or (profil["p_max"] >= 1 and p >= profil["p_min"]) \
        else min(abs(p - profil["p_min"]), abs(p - profil["p_max"]))


def _kupon_sec(secenekler: list[Secenek], profil_anahtar: str, n: int, kullanilan_mac: set) -> tuple[list[Secenek], list[str]]:
    profil = PROFILLER[profil_anahtar]
    # önce bant içi (yüksek olasılık, düşük marj önce), sonra banda en yakın
    sirali = sorted(secenekler, key=lambda s: (_uzaklik(s.olasilik, profil), -s.olasilik, s.marj))
    secilen: list[Secenek] = []
    uyarilar: list[str] = []
    for tekrar_serbest in (False, True):
        for s in sirali:
            if len(secilen) == n:
                break
            if any(s.mac["olay_id"] == x.mac["olay_id"] for x in secilen):
                continue
            if any(s.takimlar & x.takimlar for x in secilen):
                continue
            if not tekrar_serbest and s.mac["olay_id"] in kullanilan_mac:
                continue
            secilen.append(s)
        if len(secilen) == n:
            break
    disarida = sum(1 for s in secilen if _uzaklik(s.olasilik, profil) > 0)
    if disarida:
        uyarilar.append(f"{disarida} seçim profil bandı dışından (%{100 * profil['p_min']:.0f}–"
                        f"%{100 * profil['p_max']:.0f} bandında yeterli maç yok)")
    tekrar = [s for s in secilen if s.mac["olay_id"] in kullanilan_mac]
    if tekrar:
        uyarilar.append(f"{len(tekrar)} maç başka bir kuponda da var: kuponlar birbirinden bağımsız değil")
    if len(secilen) < n:
        uyarilar.append(f"İstenen {n} maç yerine {len(secilen)} maç bulunabildi")
    return secilen, uyarilar


def kupon_ozeti(secilenler: list[Secenek]) -> dict:
    p = math.prod(s.olasilik for s in secilenler)
    o = math.prod(s.oran for s in secilenler)
    o_iyi = math.prod(s.en_iyi_oran for s in secilenler)
    return {
        "birlesik_olasilik": round(p, 5), "kaybetme_olasiligi": round(1 - p, 5),
        "birlesik_oran": round(o, 3), "adil_oran": round(1 / p, 3) if p > 0 else None,
        "beklenen_getiri": round(p * o - 1, 5),
        "en_iyi_oranlarla_birlesik_oran": round(o_iyi, 3),
        "en_iyi_oranlarla_beklenen_getiri": round(p * o_iyi - 1, 5),
        "risk_seviyesi": risk_seviyesi(p),
    }


def kupon_uyarilari(secilenler: list[Secenek]) -> list[str]:
    u = []
    gunler = pd.Series([pd.Timestamp(s.mac["baslangic_utc"]).tz_convert(ISTANBUL).date() for s in secilenler])
    for gun, n in gunler.value_counts().items():
        if n > 1:
            u.append(f"{n} maç aynı gün ({gun:%d.%m.%Y})")
    ligler = {s.mac["lig"] for s in secilenler}
    if len(secilenler) > 1 and len(ligler) == 1:
        u.append(f"Tüm maçlar aynı ligde ({LIG_ADI.get(next(iter(ligler)))})")
    sayac: dict[str, int] = {}
    ad: dict[str, str] = {}
    for s in secilenler:
        for taraf in ("ev", "dep"):
            t = takim_anahtari(s.mac, taraf)
            sayac[t] = sayac.get(t, 0) + 1
            ad[t] = s.mac.get(f"{taraf}_gosterim", s.mac[f"{taraf}_ad"])
    bagimli = [ad[t] for t, n in sayac.items() if n > 1]
    if bagimli:
        u.append(f"Bağımlı maç: {', '.join(bagimli)} birden fazla maçta (yorgunluk, rotasyon)")
    return u


def oner(maclar: list[dict], kupon_sayisi: int, mac_sayisi: int, bas: dt.date, bit: dt.date,
         baglam=None, simdi: dt.datetime | None = None) -> dict:
    if kupon_sayisi < 1 or mac_sayisi < 1:
        raise ValueError("Kupon ve maç sayısı en az 1 olmalı")
    simdi = simdi or dt.datetime.now(dt.timezone.utc)
    secili = []
    for m in maclar:
        b = pd.Timestamp(m["baslangic_utc"])
        if b.to_pydatetime() <= simdi:
            continue
        if bas <= b.tz_convert(ISTANBUL).date() <= bit:
            secili.append(m)
    secenekler = secenekleri_olustur(secili, baglam, simdi)

    kuponlar = []
    kullanilan: set = set()
    for i in range(kupon_sayisi):
        profil = PROFIL_SIRASI[i % len(PROFIL_SIRASI)]
        sec, pu = _kupon_sec(secenekler, profil, mac_sayisi, kullanilan)
        kullanilan |= {s.mac["olay_id"] for s in sec}
        sec = sorted(sec, key=lambda s: s.mac["baslangic_utc"])
        kuponlar.append({
            "kupon_id": f"K{i + 1}", "profil": profil, "profil_adi": PROFILLER[profil]["ad"],
            "profil_bandi": [PROFILLER[profil]["p_min"], PROFILLER[profil]["p_max"]],
            "secimler": [s.sozluk() for s in sec],
            **(kupon_ozeti(sec) if sec else {}),
            "uyarilar": (ku := pu + (kupon_uyarilari(sec) if sec else ["Uygun maç yok"])),
            "uyari_etiketleri": etiketler(ku),
        })
    return {
        "istek": {"kupon_sayisi": kupon_sayisi, "mac_sayisi": mac_sayisi,
                  "baslangic": bas.isoformat(), "bitis": bit.isoformat()},
        "aday_mac_sayisi": len(secili),
        "kuponlar": kuponlar,
        "kurallar": {"profiller": PROFILLER, "risk_esikleri": [list(x) for x in RISK_ESIKLERI]},
        "notlar": GENEL_NOTLAR,
    }
