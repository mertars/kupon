"""Dixon-Coles gol modeli (penaltyblog), zaman ağırlıklı.

- Düşük skor düzeltmesi (`rho`) ve ev sahibi avantajı modelin parçasıdır.
- Zaman ağırlığı: w = exp(-xi * gün_farkı), xi = 0.0018 (penaltyblog
  varsayılanı, yarı ömür ≈ 385 gün). Geriye dönük testten ÖNCE sabitlendi;
  test sonuçlarına bakılarak ayarlanmadı.
- Eğitim penceresi: tahmin tarihinden önceki 4 yıl (daha eski maçların
  ağırlığı < %7).
- Eğitim kümesinde hiç maçı olmayan takım (ör. uzun aradan sonra yükselen
  takım) için hücum/savunma parametresi, eğitimdeki en zayıf 3 takımın
  ortalaması alınır ve tahmin `yedek` olarak işaretlenir.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import penaltyblog as pb

XI = 0.0018
PENCERE_GUN = 4 * 365
YEDEK_TAKIM_SAYISI = 3
MIN_EGITIM_MAC = 200


@dataclass
class DCTahmin:
    p1: float
    px: float
    p2: float
    ust25: float
    alt25: float
    lambda_ev: float
    lambda_dep: float
    ev_yedek: bool
    dep_yedek: bool
    ev_mac: int  # takımın eğitim penceresindeki maç sayısı
    dep_mac: int


class DCModeli:
    def __init__(self, xi: float = XI):
        self.xi = xi
        self.params: dict[str, float] = {}
        self.takim_mac: dict[str, int] = {}
        self.egitim_mac = 0
        self.son_egitim_tarihi: pd.Timestamp | None = None
        self._yedek: tuple[float, float] | None = None

    def egit(self, egitim: pd.DataFrame, referans_tarih: pd.Timestamp) -> "DCModeli":
        """`egitim` kümesi çağıran tarafından süzülmüş olmalı (tarih < referans, hükmen yok)."""
        if len(egitim) < MIN_EGITIM_MAC:
            raise ValueError(f"Dixon-Coles için en az {MIN_EGITIM_MAC} maç gerekir, {len(egitim)} var")
        if egitim["tarih"].max() >= referans_tarih:
            raise ValueError("Eğitim kümesinde referans tarihine eşit/sonraki maç var (gelecek sızıntısı)")
        if (egitim["hukmen"] != 0).any():
            raise ValueError("Eğitim kümesinde hükmen maç var")
        w = pb.models.dixon_coles_weights(egitim["tarih"], self.xi, base_date=referans_tarih)
        m = pb.models.DixonColesGoalModel(
            egitim["ms_ev_gol"].astype(int).to_numpy(),
            egitim["ms_dep_gol"].astype(int).to_numpy(),
            egitim["ev_id"].to_numpy(),
            egitim["dep_id"].to_numpy(),
            weights=w,
        )
        m.fit()
        self.params = {k: float(v) for k, v in m.get_params().items()}
        sayim = pd.concat([egitim["ev_id"], egitim["dep_id"]]).value_counts()
        self.takim_mac = {k: int(v) for k, v in sayim.items()}
        self.egitim_mac = len(egitim)
        self.son_egitim_tarihi = egitim["tarih"].max()
        guc = {t: self.params[f"attack_{t}"] - self.params[f"defence_{t}"] for t in self.takim_mac}
        zayif = sorted(guc, key=guc.get)[:YEDEK_TAKIM_SAYISI]
        self._yedek = (
            float(np.mean([self.params[f"attack_{t}"] for t in zayif])),
            float(np.mean([self.params[f"defence_{t}"] for t in zayif])),
        )
        return self

    def _takim(self, t: str) -> tuple[float, float, bool]:
        if f"attack_{t}" in self.params:
            return self.params[f"attack_{t}"], self.params[f"defence_{t}"], False
        assert self._yedek is not None
        return self._yedek[0], self._yedek[1], True

    def tahmin(self, ev: str, dep: str) -> DCTahmin:
        if not self.params:
            raise RuntimeError("Model eğitilmedi")
        ah, dh, ev_yedek = self._takim(ev)
        aa, da, dep_yedek = self._takim(dep)
        # penaltyblog DixonColesGoalModel ile aynı parametreleştirme (testte doğrulanır)
        lam_ev = float(np.exp(ah + da + self.params["home_advantage"]))
        lam_dep = float(np.exp(aa + dh))
        g = pb.models.create_dixon_coles_grid(lam_ev, lam_dep, self.params["rho"], max_goals=15)
        p = np.array([g.home_win, g.draw, g.away_win], dtype=float)
        p = p / p.sum()
        alt, _, ust = g.totals(2.5)
        s = alt + ust
        return DCTahmin(
            p1=float(p[0]), px=float(p[1]), p2=float(p[2]),
            ust25=float(ust / s), alt25=float(alt / s),
            lambda_ev=lam_ev, lambda_dep=lam_dep,
            ev_yedek=ev_yedek, dep_yedek=dep_yedek,
            ev_mac=self.takim_mac.get(ev, 0), dep_mac=self.takim_mac.get(dep, 0),
        )
