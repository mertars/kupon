"""Olasılık tahmini ölçütleri. Hepsinde düşük değer daha iyidir.

1X2 olasılıkları sütun sırası: [1, X, 2]. Sonuç indeksi: 0 = 1, 1 = X, 2 = 2.
- RPS: sıralı olasılık skoru, 1/(r−1) Σ_k (F_k − O_k)², r = 3.
- Brier (1X2): Σ_sınıf (p − o)², maç başına 0–2 arası.
- Brier (2.5 A/Ü): (p_üst − o_üst)², maç başına 0–1 arası.
- Log loss: −ln p(gerçekleşen), doğal logaritma.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

SONUC_INDEKS = {"1": 0, "X": 1, "2": 2}
BOOTSTRAP_TEKRAR = 5000
TOHUM = 20261128


def _onehot(y: np.ndarray, k: int) -> np.ndarray:
    o = np.zeros((len(y), k))
    o[np.arange(len(y)), y] = 1.0
    return o


def rps_dizi(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    p = np.asarray(p, float)
    o = _onehot(np.asarray(y), p.shape[1])
    return np.sum((np.cumsum(p, 1) - np.cumsum(o, 1))[:, :-1] ** 2, axis=1) / (p.shape[1] - 1)


def brier_dizi(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    p = np.asarray(p, float)
    return np.sum((p - _onehot(np.asarray(y), p.shape[1])) ** 2, axis=1)


def brier_ikili_dizi(p_evet: np.ndarray, o: np.ndarray) -> np.ndarray:
    return (np.asarray(p_evet, float) - np.asarray(o, float)) ** 2


def logloss_dizi(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    p = np.asarray(p, float)
    return -np.log(np.clip(p[np.arange(len(p)), np.asarray(y)], 1e-15, 1.0))


def olcut_1x2(p: np.ndarray, y: np.ndarray) -> dict:
    return {"n": int(len(y)), "rps": float(rps_dizi(p, y).mean()),
            "brier": float(brier_dizi(p, y).mean()), "log_loss": float(logloss_dizi(p, y).mean())}


def olcut_au(p_ust: np.ndarray, ust: np.ndarray) -> dict:
    p2 = np.column_stack([p_ust, 1 - np.asarray(p_ust, float)])
    y = np.where(np.asarray(ust) == 1, 0, 1)
    return {"n": int(len(y)), "rps": float(rps_dizi(p2, y).mean()),
            "brier": float(brier_ikili_dizi(p_ust, ust).mean()), "log_loss": float(logloss_dizi(p2, y).mean())}


def eslestirilmis_fark(a: np.ndarray, b: np.ndarray, tekrar: int = BOOTSTRAP_TEKRAR, tohum: int = TOHUM) -> dict:
    """mean(a − b) ve maç düzeyinde yeniden örneklemeyle %95 güven aralığı."""
    d = np.asarray(a, float) - np.asarray(b, float)
    rng = np.random.default_rng(tohum)
    idx = rng.integers(0, len(d), size=(tekrar, len(d)))
    ort = d[idx].mean(axis=1)
    return {"fark": float(d.mean()), "ci_alt": float(np.percentile(ort, 2.5)),
            "ci_ust": float(np.percentile(ort, 97.5)), "n": int(len(d))}


def kalibrasyon(p: np.ndarray, o: np.ndarray, kutu: int = 10) -> pd.DataFrame:
    """Olasılıkları eşit genişlikte kutulara ayırır: ortalama tahmin vs gözlenen sıklık."""
    p = np.asarray(p, float).ravel()
    o = np.asarray(o, float).ravel()
    k = np.clip((p * kutu).astype(int), 0, kutu - 1)
    satirlar = []
    for i in range(kutu):
        m = k == i
        if m.any():
            satirlar.append({"kutu": i, "alt": i / kutu, "ust": (i + 1) / kutu, "n": int(m.sum()),
                             "ort_tahmin": float(p[m].mean()), "gozlenen": float(o[m].mean())})
    return pd.DataFrame(satirlar)
