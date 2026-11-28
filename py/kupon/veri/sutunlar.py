"""football-data.co.uk sütunlarının standart `maclar` tablosuna eşlenmesi.

Kaynak sütun adları sezondan sezona değişir (ör. piyasa ortalaması eski
sezonlarda `BbAv*`, yenilerde `Avg*`). Burada her standart sütun için
öncelik sırasına göre aday kaynak sütunlar tanımlanır.
"""

from __future__ import annotations

# Sonuç ve maç bilgisi: standart ad -> kaynak sütun adayları
SONUC = {
    "ms_ev_gol": ["FTHG", "HG"],
    "ms_dep_gol": ["FTAG", "AG"],
    "ms_sonuc_kaynak": ["FTR", "Res"],
    "iy_ev_gol": ["HTHG"],
    "iy_dep_gol": ["HTAG"],
    "iy_sonuc_kaynak": ["HTR"],
    "hakem": ["Referee"],
}

ISTATISTIK = {
    "ev_sut": ["HS"],
    "dep_sut": ["AS"],
    "ev_isabetli_sut": ["HST"],
    "dep_isabetli_sut": ["AST"],
    "ev_faul": ["HF"],
    "dep_faul": ["AF"],
    "ev_korner": ["HC"],
    "dep_korner": ["AC"],
    "ev_sari": ["HY"],
    "dep_sari": ["AY"],
    "ev_kirmizi": ["HR"],
    "dep_kirmizi": ["AR"],
    "ev_xg": ["HxG"],
    "dep_xg": ["AxG"],
}

# 1X2 bahisçileri: standart önek -> kaynak önek(ler)i.
# Açılış (maç öncesi) oranları: {önek}H/D/A ; kapanış: {önek}CH/CD/CA
BAHISCI_1X2 = {
    "b365": ["B365"],
    "ps": ["PS"],  # Pinnacle
    "bw": ["BW"],
    "iw": ["IW"],
    "wh": ["WH"],
    "vc": ["VC"],
    "ort": ["Avg", "BbAv"],  # piyasa ortalaması
    "max": ["Max", "BbMx"],  # piyasa en yüksek
}

# 2.5 alt/üst: standart önek -> kaynak önek(ler)i ({önek}>2.5 / {önek}<2.5)
BAHISCI_AU = {
    "b365": ["B365"],
    "ps": ["P"],
    "ort": ["Avg", "BbAv"],
    "max": ["Max", "BbMx"],
}

SONEK_1X2 = {"1": "H", "x": "D", "2": "A"}


def oran_1x2_sutunlari() -> dict[str, list[str]]:
    """'oran_b365_1' -> ['B365H'], 'oran_b365k_1' -> ['B365CH'], ..."""
    m: dict[str, list[str]] = {}
    for std, kaynaklar in BAHISCI_1X2.items():
        for sec, son in SONEK_1X2.items():
            m[f"oran_{std}_{sec}"] = [f"{k}{son}" for k in kaynaklar]
            # Kapanış: 'Avg' -> 'AvgCH'. Betbrain (BbAv) için kapanış yok.
            kapanis = [f"{k}C{son}" for k in kaynaklar if not k.startswith("Bb")]
            if kapanis:
                m[f"oran_{std}k_{sec}"] = kapanis
    return m


def oran_au_sutunlari() -> dict[str, list[str]]:
    m: dict[str, list[str]] = {}
    for std, kaynaklar in BAHISCI_AU.items():
        for sec, isaret in (("ust", ">"), ("alt", "<")):
            m[f"au25_{std}_{sec}"] = [f"{k}{isaret}2.5" for k in kaynaklar]
            kapanis = [f"{k}C{isaret}2.5" for k in kaynaklar if not k.startswith("Bb")]
            if kapanis:
                m[f"au25_{std}k_{sec}"] = kapanis
    return m


ORAN_1X2 = oran_1x2_sutunlari()
ORAN_AU = oran_au_sutunlari()

TAMSAYI_SUTUNLAR = list(SONUC)[:2] + ["iy_ev_gol", "iy_dep_gol"] + [
    k for k in ISTATISTIK if not k.endswith("_xg")
]
ONDALIK_SUTUNLAR = ["ev_xg", "dep_xg"] + list(ORAN_1X2) + list(ORAN_AU)

# Kaynakta okunup bilinçli olarak kullanılan meta sütunlar
META_KAYNAK = {"Div", "Date", "Time", "HomeTeam", "AwayTeam"}


def kullanilan_kaynak_sutunlar() -> set[str]:
    s = set(META_KAYNAK)
    for d in (SONUC, ISTATISTIK, ORAN_1X2, ORAN_AU):
        for adaylar in d.values():
            s.update(adaylar)
    return s
