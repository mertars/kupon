"""Değer (edge) simülasyonu: sabit 1 birim bahis.

Kurallar (sonuçlara bakmadan ÖNCE sabitlendi):
- Değer = model olasılığı − piyasanın marjsız (Shin) olasılığı.
- Eşikler: 0.02, 0.04, 0.06, 0.08, 0.10.
- Her maçta her pazar için en fazla BİR bahis: değeri en yüksek seçenek;
  o seçeneğin değeri eşiğe eşit ya da büyükse oynanır.
- Bahis oranı: piyasa olasılığının hesaplandığı kaynağın (Pinnacle → B365 →
  ortalama) maç öncesi oranı. "En iyi oran" kullanılmaz.
- Güven aralığı: bahisler üzerinden yeniden örnekleme, %95.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

ESIKLER = (0.02, 0.04, 0.06, 0.08, 0.10)
BOOTSTRAP_TEKRAR = 5000
TOHUM = 20261128

# pazar -> (seçenek etiketleri, piyasa olasılık sütunları, oran sütunları, sonuç sütunu değerleri)
PAZARLAR = {
    "1x2": (["1", "X", "2"], ["piyasa_1", "piyasa_x", "piyasa_2"], ["oran_1", "oran_x", "oran_2"]),
    "au25": (["Üst", "Alt"], ["piyasa_ust", "piyasa_alt"], ["oran_ust", "oran_alt"]),
}


def bahisleri_sec(df: pd.DataFrame, pazar: str, model_sutunlari: list[str], esik: float) -> pd.DataFrame:
    """Eşiği geçen bahisler: maç başına en yüksek değerli tek seçenek."""
    etiketler, p_sut, o_sut = PAZARLAR[pazar]
    gerekli = model_sutunlari + p_sut + o_sut
    d = df.dropna(subset=gerekli)
    model = d[model_sutunlari].to_numpy(float)
    piyasa = d[p_sut].to_numpy(float)
    oran = d[o_sut].to_numpy(float)
    deger = model - piyasa
    secim = deger.argmax(axis=1)
    sira = np.arange(len(d))
    en_iyi = deger[sira, secim]
    maske = en_iyi >= esik - 1e-12
    if pazar == "1x2":
        kazandi = d["ms_sonuc"].to_numpy() == np.array(etiketler)[secim]
    else:
        ust = (d["toplam_gol"].to_numpy() > 2.5)
        kazandi = np.where(secim == 0, ust, ~ust)
    b = pd.DataFrame({
        "mac_id": d["mac_id"].to_numpy(), "sezon": d["sezon"].to_numpy(),
        "secim": np.array(etiketler)[secim], "deger": en_iyi,
        "model_p": model[sira, secim], "piyasa_p": piyasa[sira, secim], "oran": oran[sira, secim],
        "kazandi": kazandi,
    })[maske]
    b["kar"] = np.where(b["kazandi"], b["oran"] - 1.0, -1.0)
    return b.reset_index(drop=True)


def ozet(b: pd.DataFrame, tekrar: int = BOOTSTRAP_TEKRAR, tohum: int = TOHUM) -> dict:
    n = len(b)
    if n == 0:
        return {"bahis": 0, "kazanan": 0, "isabet": None, "ort_oran": None, "beklenen_isabet": None,
                "kar": 0.0, "roi": None, "roi_ci_alt": None, "roi_ci_ust": None}
    kar = b["kar"].to_numpy()
    rng = np.random.default_rng(tohum)
    roi_ornek = kar[rng.integers(0, n, size=(tekrar, n))].mean(axis=1)
    return {
        "bahis": n,
        "kazanan": int(b["kazandi"].sum()),
        "isabet": float(b["kazandi"].mean()),
        "ort_oran": float(b["oran"].mean()),
        "beklenen_isabet": float(b["model_p"].mean()),  # modelin kendi beklentisi
        "kar": float(kar.sum()),
        "roi": float(kar.mean()),
        "roi_ci_alt": float(np.percentile(roi_ornek, 2.5)),
        "roi_ci_ust": float(np.percentile(roi_ornek, 97.5)),
    }


def simulasyon(df: pd.DataFrame, modeller: dict[tuple[str, str], list[str]],
               esikler=ESIKLER) -> tuple[pd.DataFrame, pd.DataFrame]:
    """modeller: {(model_adı, pazar): [olasılık sütunları]}. Dönüş: (özet tablo, tüm bahisler)."""
    ozetler, tum = [], []
    for (model, pazar), sutunlar in modeller.items():
        for e in esikler:
            b = bahisleri_sec(df, pazar, sutunlar, e)
            ozetler.append({"model": model, "pazar": pazar, "esik": e, **ozet(b)})
            tum.append(b.assign(model=model, pazar=pazar, esik=e))
    return pd.DataFrame(ozetler), pd.concat(tum, ignore_index=True)
