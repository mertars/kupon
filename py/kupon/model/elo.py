"""Elo puanı (gol farkı çarpanlı, ev sahibi avantajlı) ve Elo → 1X2 eşlemesi.

penaltyblog'un `Elo` sınıfı gol farkını kullanmıyor ve beraberliği sabit bir
çan eğrisiyle veriyor; bu yüzden güncelleme burada yazıldı. Parametreler
geriye dönük testten ÖNCE sabitlendi:

- K = 20, ev sahibi avantajı H = 60 Elo puanı.
- Gol farkı çarpanı (World Football Elo): fark ≤ 1 → 1; 2 → 1.5;
  ≥ 3 → (11 + fark) / 8.
- Sezon başında her puan ortalamaya (1500) doğru %20 çekilir.
- Bir önceki sezonda ligde olmayan takım (yükselen/geri dönen), önceki
  sezonun en düşük puanlı 3 takımının ortalamasıyla başlar.
- Aynı gün oynanan maçlar birbirini görmez: gün başındaki puanlar kullanılır,
  güncellemeler gün sonunda uygulanır. Hükmen maçlar puanı değiştirmez.

1X2 olasılığı: sıralı lojistik model, P(sonuç ≤ k) = σ(c_k − b·fark/100),
sonuç sırası 2 < X < 1. Parametreler yalnızca tahmin edilen maçtan önceki
maçlarla (son 10 sezon) tahmin edilir.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.optimize import minimize

K = 20.0
EV_AVANTAJI = 60.0
BASLANGIC = 1500.0
SEZON_GERI_CEKME = 0.20
YUKSELEN_TAKIM_SAYISI = 3
LOJIT_SEZON = 10


def gol_farki_carpani(fark: int) -> float:
    fark = abs(int(fark))
    if fark <= 1:
        return 1.0
    if fark == 2:
        return 1.5
    return (11 + fark) / 8


def beklenen_skor(r_ev: float, r_dep: float, h: float = EV_AVANTAJI) -> float:
    return 1.0 / (1.0 + 10 ** (-(r_ev + h - r_dep) / 400))


@dataclass
class EloSistemi:
    k: float = K
    h: float = EV_AVANTAJI
    puan: dict[str, float] = field(default_factory=dict)
    sezon: str | None = None
    onceki_sezon_takimlari: set[str] = field(default_factory=set)
    bu_sezon_takimlari: set[str] = field(default_factory=set)
    yukselen_puani: float = BASLANGIC

    def _sezon_basla(self, sezon: str) -> None:
        if self.sezon is not None:
            self.onceki_sezon_takimlari = set(self.bu_sezon_takimlari)
            for t in self.puan:
                self.puan[t] += SEZON_GERI_CEKME * (BASLANGIC - self.puan[t])
            onceki = sorted(self.puan[t] for t in self.onceki_sezon_takimlari)
            self.yukselen_puani = float(np.mean(onceki[:YUKSELEN_TAKIM_SAYISI]))
        self.sezon = sezon
        self.bu_sezon_takimlari = set()

    def _takima_gir(self, t: str) -> None:
        """Takımın bu sezondaki ilk maçı: ligde yeni ise başlangıç puanını ata."""
        if t in self.bu_sezon_takimlari:
            return
        self.bu_sezon_takimlari.add(t)
        if not self.onceki_sezon_takimlari:  # ilk sezon
            self.puan.setdefault(t, BASLANGIC)
        elif t not in self.onceki_sezon_takimlari:
            self.puan[t] = self.yukselen_puani

    def oynat(self, df: pd.DataFrame) -> pd.DataFrame:
        """Maçları kronolojik oynatır; her maç için MAÇ ÖNCESİ puanları döndürür.
        `df` tarih sırasında olmalı; birden fazla sezon içerebilir."""
        sonuc = np.empty((len(df), 2))
        konum = 0
        for (sezon, _tarih), gun in df.groupby(["sezon", "tarih"], sort=False):
            if sezon != self.sezon:
                self._sezon_basla(sezon)
            for t in pd.concat([gun["ev_id"], gun["dep_id"]]):
                self._takima_gir(t)
            gun_basi = dict(self.puan)  # aynı günün maçları birbirini görmez
            degisim: dict[str, float] = {}
            for i, m in enumerate(gun.itertuples(index=False)):
                r_ev, r_dep = gun_basi[m.ev_id], gun_basi[m.dep_id]
                sonuc[konum + i] = (r_ev, r_dep)
                if m.hukmen:
                    continue
                w = 1.0 if m.ms_ev_gol > m.ms_dep_gol else (0.5 if m.ms_ev_gol == m.ms_dep_gol else 0.0)
                d = self.k * gol_farki_carpani(m.ms_ev_gol - m.ms_dep_gol) * (w - beklenen_skor(r_ev, r_dep, self.h))
                degisim[m.ev_id] = degisim.get(m.ev_id, 0.0) + d
                degisim[m.dep_id] = degisim.get(m.dep_id, 0.0) - d
            for t, d in degisim.items():
                self.puan[t] += d
            konum += len(gun)
        if konum != len(df):
            raise ValueError("df tarih/sezon sırasında değil")
        return pd.DataFrame(sonuc, columns=["elo_ev", "elo_dep"], index=df.index)

    def tahmin_puani(self, takim: str, sezon: str) -> tuple[float, bool]:
        """Henüz oynanmamış bir maç için puan. İkinci değer: başlangıç puanı mı atandı."""
        if sezon != self.sezon:
            # yeni sezon başlamadan sorulursa: sezon geçişini kopya üzerinde uygula
            kopya = EloSistemi(self.k, self.h, dict(self.puan), self.sezon,
                               set(self.onceki_sezon_takimlari), set(self.bu_sezon_takimlari), self.yukselen_puani)
            kopya._sezon_basla(sezon)
            return kopya.tahmin_puani(takim, sezon)
        if takim in self.bu_sezon_takimlari:
            return self.puan[takim], False
        if not self.onceki_sezon_takimlari:  # verideki ilk sezon
            return self.puan.get(takim, BASLANGIC), takim not in self.puan
        if takim in self.onceki_sezon_takimlari:
            return self.puan[takim], False
        return self.yukselen_puani, True


def _sigmoid(z):
    return 1.0 / (1.0 + np.exp(-z))


@dataclass
class SiraliLojit:
    """Elo farkından 1X2 olasılığı."""
    c0: float = 0.0
    c1: float = 1.0
    b: float = 1.0
    n: int = 0

    def egit(self, fark: np.ndarray, sonuc: np.ndarray) -> "SiraliLojit":
        """fark: elo_ev − elo_dep; sonuc: '1' / 'X' / '2'."""
        x = np.asarray(fark, dtype=float) / 100.0
        y = np.select([sonuc == "2", sonuc == "X"], [0, 1], 2)

        def nll(t):
            c0, d, b = t
            c1 = c0 + np.exp(d)
            f0, f1 = _sigmoid(c0 - b * x), _sigmoid(c1 - b * x)
            p = np.where(y == 0, f0, np.where(y == 1, f1 - f0, 1 - f1))
            return -np.sum(np.log(np.clip(p, 1e-12, 1)))

        r = minimize(nll, x0=[-1.0, 0.0, 0.5], method="BFGS")
        if not r.success and not np.isfinite(r.fun):
            raise RuntimeError(f"Sıralı lojit yakınsamadı: {r.message}")
        self.c0, self.c1, self.b, self.n = float(r.x[0]), float(r.x[0] + np.exp(r.x[1])), float(r.x[2]), len(x)
        return self

    def olasilik(self, fark) -> np.ndarray:
        """Sütunlar: p1, pX, p2."""
        x = np.atleast_1d(np.asarray(fark, dtype=float)) / 100.0
        f0, f1 = _sigmoid(self.c0 - self.b * x), _sigmoid(self.c1 - self.b * x)
        return np.column_stack([1 - f1, f1 - f0, f0])
