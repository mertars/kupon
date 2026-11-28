"""Walk-forward geriye dönük test (yalnızca Süper Lig).

Her test maçı, YALNIZCA o maçın gününden önceki (aynı gün hariç) ve hükmen
olmayan maçlarla tahmin edilir:
- Dixon-Coles: her maç günü için, o günden önceki 4 yıllık veriyle yeniden
  eğitilir.
- Elo: puanlar kronolojik olarak güncellenir; maç öncesi (gün başı) puan
  kullanılır. Elo→1X2 eşlemesi her test sezonunun başında, o tarihten önceki
  10 sezonla eğitilir.
- Naif kıyas: test sezonundan önceki 5 sezonun 1/X/2 ve 2.5 üst sıklıkları.
- Piyasa: maç öncesi oranlardan Shin ile marjsız olasılık (Pinnacle → B365 →
  ortalama).
Hükmen maçlar ne eğitime ne değerlendirmeye girer.
"""

from __future__ import annotations

import datetime as dt
import json
import sqlite3
import time
from pathlib import Path

import numpy as np
import pandas as pd

from kupon.ayarlar import DB_YOLU, DOCS_DIZINI
from kupon.model import deger as D
from kupon.model import olcutler as O
from kupon.model.dixon_coles import PENCERE_GUN, XI, DCModeli
from kupon.model.elo import LOJIT_SEZON, EloSistemi, SiraliLojit
from kupon.model.piyasa import piyasa
from kupon.model.veri import egitim_kumesi, maclari_yukle
from kupon.veri.indir import guncel_sezon_yili

TEST_SEZONU_SAYISI = 8
NAIF_SEZON = 5
IMG_DIZINI = DOCS_DIZINI / "img"

MODELLER_1X2 = {
    "Dixon-Coles": ["dc_1", "dc_x", "dc_2"],
    "Elo": ["elo_1", "elo_x", "elo_2"],
    "Naif": ["naif_1", "naif_x", "naif_2"],
    "Piyasa (Shin)": ["piyasa_1", "piyasa_x", "piyasa_2"],
}
MODELLER_AU = {
    "Dixon-Coles": "dc_ust25",
    "Naif": "naif_ust25",
    "Piyasa (Shin)": "piyasa_ust",
}


def test_sezonlari(df: pd.DataFrame, sayi: int = TEST_SEZONU_SAYISI, bugun: dt.date | None = None) -> list[str]:
    """Son `sayi` TAMAMLANMIŞ sezon (devam eden sezon dışarıda)."""
    guncel = guncel_sezon_yili(bugun)
    tamam = sorted(s for s in df["sezon"].unique() if int(s[:4]) < guncel)
    return tamam[-sayi:]


def elo_puanlari_ekle(df: pd.DataFrame) -> pd.DataFrame:
    return df.join(EloSistemi().oynat(df))


def walk_forward(df: pd.DataFrame, sezonlar: list[str], ilerleme: bool = True) -> pd.DataFrame:
    df = elo_puanlari_ekle(df) if "elo_ev" not in df else df
    satirlar: list[dict] = []
    t0 = time.time()
    for sezon in sezonlar:
        sezon_df = df[df["sezon"] == sezon]
        sezon_bas = sezon_df["tarih"].min()
        yil = int(sezon[:4])
        onceki = df[(df["tarih"] < sezon_bas) & (df["hukmen"] == 0)]

        lojit_veri = onceki[onceki["sezon_yili"] >= yil - LOJIT_SEZON]
        lojit = SiraliLojit().egit((lojit_veri["elo_ev"] - lojit_veri["elo_dep"]).to_numpy(),
                                   lojit_veri["ms_sonuc"].to_numpy())

        naif_veri = onceki[onceki["sezon_yili"] >= yil - NAIF_SEZON]
        naif = naif_veri["ms_sonuc"].value_counts(normalize=True)
        naif_ust = float(((naif_veri["ms_ev_gol"] + naif_veri["ms_dep_gol"]) > 2.5).mean())

        test = sezon_df[sezon_df["hukmen"] == 0]
        for tarih, gun in test.groupby("tarih", sort=True):
            egitim = egitim_kumesi(df, tarih, PENCERE_GUN)
            dc = DCModeli().egit(egitim, tarih)
            elo_p = lojit.olasilik((gun["elo_ev"] - gun["elo_dep"]).to_numpy())
            for i, m in enumerate(gun.to_dict("records")):
                t = dc.tahmin(m["ev_id"], m["dep_id"])
                satirlar.append({
                    "mac_id": m["mac_id"], "sezon": sezon, "tarih": tarih.date().isoformat(),
                    "ev_id": m["ev_id"], "dep_id": m["dep_id"], "ev_takim": m["ev_takim"], "dep_takim": m["dep_takim"],
                    "ms_sonuc": m["ms_sonuc"], "toplam_gol": int(m["ms_ev_gol"] + m["ms_dep_gol"]),
                    "dc_1": t.p1, "dc_x": t.px, "dc_2": t.p2, "dc_ust25": t.ust25, "dc_alt25": t.alt25,
                    "dc_lambda_ev": t.lambda_ev, "dc_lambda_dep": t.lambda_dep,
                    "dc_egitim_mac": dc.egitim_mac, "dc_son_egitim_tarihi": dc.son_egitim_tarihi.date().isoformat(),
                    "dc_ev_mac": t.ev_mac, "dc_dep_mac": t.dep_mac,
                    "dc_ev_yedek": int(t.ev_yedek), "dc_dep_yedek": int(t.dep_yedek),
                    "elo_ev": m["elo_ev"], "elo_dep": m["elo_dep"],
                    "elo_1": float(elo_p[i, 0]), "elo_x": float(elo_p[i, 1]), "elo_2": float(elo_p[i, 2]),
                    "naif_1": float(naif.get("1", 0)), "naif_x": float(naif.get("X", 0)), "naif_2": float(naif.get("2", 0)),
                    "naif_ust25": naif_ust,
                    **piyasa(m),
                })
        if ilerleme:
            print(f"  {sezon}: {len(test)} maç, {test['tarih'].nunique()} DC eğitimi ({time.time() - t0:.0f} sn)", flush=True)
    return pd.DataFrame(satirlar)


# ------------------------------------------------------------------ değerlendirme

def _y(t: pd.DataFrame) -> np.ndarray:
    return t["ms_sonuc"].map(O.SONUC_INDEKS).to_numpy()


def olcut_tablosu(t: pd.DataFrame) -> pd.DataFrame:
    """Her kapsamda (tüm + sezon) tüm modeller AYNI maç kümesinde ölçülür:
    piyasa olasılığı olan maçlar."""
    satirlar = []
    for kapsam, g in [("tum", t)] + list(t.groupby("sezon")):
        g1 = g.dropna(subset=MODELLER_1X2["Piyasa (Shin)"])
        for model, sut in MODELLER_1X2.items():
            satirlar.append({"kapsam": kapsam, "pazar": "1x2", "model": model,
                             **O.olcut_1x2(g1[sut].to_numpy(), _y(g1))})
        g2 = g.dropna(subset=["piyasa_ust"])
        for model, sut in MODELLER_AU.items():
            satirlar.append({"kapsam": kapsam, "pazar": "au25", "model": model,
                             **O.olcut_au(g2[sut].to_numpy(), (g2["toplam_gol"] > 2.5).astype(int).to_numpy())})
    return pd.DataFrame(satirlar)


def piyasa_karsilastirma(t: pd.DataFrame) -> pd.DataFrame:
    """Model − piyasa farkı (maç başına), eşleştirilmiş bootstrap %95 GA.
    Negatif fark = model piyasadan iyi."""
    satirlar = []
    g1 = t.dropna(subset=MODELLER_1X2["Piyasa (Shin)"])
    y = _y(g1)
    pp = g1[MODELLER_1X2["Piyasa (Shin)"]].to_numpy()
    for model in ("Dixon-Coles", "Elo"):
        pm = g1[MODELLER_1X2[model]].to_numpy()
        for olcut, f in (("rps", O.rps_dizi), ("log_loss", O.logloss_dizi), ("brier", O.brier_dizi)):
            satirlar.append({"pazar": "1x2", "model": model, "olcut": olcut,
                             **O.eslestirilmis_fark(f(pm, y), f(pp, y))})
    g2 = t.dropna(subset=["piyasa_ust"])
    ust = (g2["toplam_gol"] > 2.5).astype(int).to_numpy()
    for olcut in ("rps", "log_loss", "brier"):
        if olcut == "brier":
            fm, fp = O.brier_ikili_dizi(g2["dc_ust25"], ust), O.brier_ikili_dizi(g2["piyasa_ust"], ust)
        else:
            yy = np.where(ust == 1, 0, 1)
            pm = np.column_stack([g2["dc_ust25"], 1 - g2["dc_ust25"]])
            pp2 = np.column_stack([g2["piyasa_ust"], 1 - g2["piyasa_ust"]])
            f = O.rps_dizi if olcut == "rps" else O.logloss_dizi
            fm, fp = f(pm, yy), f(pp2, yy)
        satirlar.append({"pazar": "au25", "model": "Dixon-Coles", "olcut": olcut, **O.eslestirilmis_fark(fm, fp)})
    return pd.DataFrame(satirlar)


def veri_hacmi_tanisi(t: pd.DataFrame) -> pd.DataFrame:
    """Tanı: maçtaki iki takımdan az maçlı olanın Dixon-Coles eğitim penceresindeki
    maç sayısına göre RPS (1X2). Model ayarı için değil, zayıf noktayı göstermek için."""
    g1 = t.dropna(subset=MODELLER_1X2["Piyasa (Shin)"]).copy()
    y = _y(g1)
    for ad, sut in (("dc", "Dixon-Coles"), ("elo", "Elo"), ("piyasa", "Piyasa (Shin)")):
        g1[f"rps_{ad}"] = O.rps_dizi(g1[MODELLER_1X2[sut]].to_numpy(), y)
    g1["az_mac"] = g1[["dc_ev_mac", "dc_dep_mac"]].min(axis=1)
    g1["grup"] = pd.cut(g1["az_mac"], [-1, 0, 9, 29, 10**6], labels=["0 (yedek)", "1–9", "10–29", "30+"])
    r = g1.groupby("grup", observed=True).agg(
        n=("rps_dc", "size"), rps_dc=("rps_dc", "mean"), rps_elo=("rps_elo", "mean"), rps_piyasa=("rps_piyasa", "mean"))
    r["dc_eksi_piyasa"] = r["rps_dc"] - r["rps_piyasa"]
    r["elo_eksi_piyasa"] = r["rps_elo"] - r["rps_piyasa"]
    return r.reset_index().assign(grup=lambda d: d["grup"].astype(str))


def kalibrasyon_verisi(t: pd.DataFrame) -> pd.DataFrame:
    parcalar = []
    g1 = t.dropna(subset=MODELLER_1X2["Piyasa (Shin)"])
    o = O._onehot(_y(g1), 3)
    for model in ("Dixon-Coles", "Elo", "Piyasa (Shin)"):
        k = O.kalibrasyon(g1[MODELLER_1X2[model]].to_numpy(), o)
        parcalar.append(k.assign(pazar="1x2", model=model))
    g2 = t.dropna(subset=["piyasa_ust"])
    ust = (g2["toplam_gol"] > 2.5).astype(int).to_numpy()
    for model in ("Dixon-Coles", "Piyasa (Shin)"):
        k = O.kalibrasyon(g2[MODELLER_AU[model]].to_numpy(), ust)
        parcalar.append(k.assign(pazar="au25", model=model))
    return pd.concat(parcalar, ignore_index=True)


RENK = {"Dixon-Coles": "#257de0", "Elo": "#f47230", "Piyasa (Shin)": "#00b894"}  # dataviz varsayılanı, doğrulandı
ISARET = {"Dixon-Coles": "o", "Elo": "s", "Piyasa (Shin)": "^"}


def kalibrasyon_grafigi(k: pd.DataFrame, n_mac: dict[str, int], hedef: Path = IMG_DIZINI) -> list[Path]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    hedef.mkdir(parents=True, exist_ok=True)
    yollar = []
    basliklar = {"1x2": "1X2 kalibrasyonu (her maçın 1, X, 2 olasılıkları birlikte)",
                 "au25": "2.5 gol üst olasılığı kalibrasyonu"}
    for pazar in ("1x2", "au25"):
        fig, ax = plt.subplots(figsize=(7, 6.2), dpi=150)
        ax.plot([0, 1], [0, 1], color="#9c9c9c", lw=1, ls="--", zorder=1)
        for model, g in k[k["pazar"] == pazar].groupby("model", sort=False):
            g = g[g["n"] >= 20]  # çok az örnekli kutular gösterilmez
            ax.plot(g["ort_tahmin"], g["gozlenen"], color=RENK[model], lw=2, marker=ISARET[model],
                    ms=8, mec="white", mew=2, label=model, zorder=3)
        ax.set_xlim(0, 1 if pazar == "1x2" else 0.9)
        ax.set_ylim(0, 1 if pazar == "1x2" else 0.9)
        ax.set_xlabel("Ortalama tahmin olasılığı")
        ax.set_ylabel("Gözlenen sıklık")
        ax.set_title(basliklar[pazar], fontsize=11, loc="left")
        ax.grid(color="#e6e6e6", lw=0.6)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.legend(frameon=False, loc="upper left")
        ax.text(0.99, 0.01, f"{n_mac[pazar]} maç · 10 eşit kutu · n<20 kutular gizli · köşegen = kusursuz",
                transform=ax.transAxes, ha="right", va="bottom", fontsize=8, color="#6b6b6b")
        fig.tight_layout()
        yol = hedef / f"kalibrasyon_{pazar}.png"
        fig.savefig(yol)
        plt.close(fig)
        yollar.append(yol)
    return yollar


# ------------------------------------------------------------------ çalıştırma ve kayıt

def calistir(db_yolu: Path = DB_YOLU, sezon_sayisi: int = TEST_SEZONU_SAYISI, yaz: bool = True) -> dict:
    df = maclari_yukle(db_yolu)
    sezonlar = test_sezonlari(df, sezon_sayisi)
    print(f"Test sezonları: {sezonlar[0]} … {sezonlar[-1]} ({len(sezonlar)})")
    t = walk_forward(df, sezonlar)
    olc = olcut_tablosu(t)
    kar = piyasa_karsilastirma(t)
    kal = kalibrasyon_verisi(t)
    tani = veri_hacmi_tanisi(t)
    sim, bahisler = D.simulasyon(t, {
        ("Dixon-Coles", "1x2"): MODELLER_1X2["Dixon-Coles"],
        ("Elo", "1x2"): MODELLER_1X2["Elo"],
        ("Dixon-Coles", "au25"): ["dc_ust25", "dc_alt25"],
    })
    meta = {
        "calistirma_zamani": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "test_sezonlari": sezonlar,
        "test_mac": int(len(t)),
        "hukmen_disarida": int(df[df["sezon"].isin(sezonlar) & (df["hukmen"] == 1)].shape[0]),
        "maclar_satir": int(len(df)),
        "maclar_son_tarih": df["tarih"].max().date().isoformat(),
        "parametreler": {
            "dc_xi": XI, "dc_pencere_gun": PENCERE_GUN,
            "elo": {"k": 20, "ev_avantaji": 60, "sezon_geri_cekme": 0.2, "lojit_sezon": LOJIT_SEZON},
            "naif_sezon": NAIF_SEZON, "esikler": list(D.ESIKLER),
            "piyasa_kaynak_sirasi": ["ps", "b365", "ort"], "marj_yontemi": "shin",
        },
    }
    sonuc = {"meta": meta, "tahminler": t, "olcutler": olc, "karsilastirma": kar,
             "kalibrasyon": kal, "tani": tani, "simulasyon": sim, "bahisler": bahisler}
    if yaz:
        n_mac = {"1x2": int(t.dropna(subset=["piyasa_1"]).shape[0]), "au25": int(t.dropna(subset=["piyasa_ust"]).shape[0])}
        sonuc["grafikler"] = kalibrasyon_grafigi(kal, n_mac)
        sqlite_yaz(sonuc, db_yolu)
    return sonuc


TABLOLAR = {
    "model_tahminleri": "tahminler",
    "model_olcutleri": "olcutler",
    "model_piyasa_karsilastirma": "karsilastirma",
    "model_kalibrasyon": "kalibrasyon",
    "model_tani_veri_hacmi": "tani",
    "deger_simulasyonu": "simulasyon",
    "deger_bahisleri": "bahisler",
}


def sqlite_yaz(sonuc: dict, db_yolu: Path) -> None:
    con = sqlite3.connect(db_yolu)
    try:
        for tablo, anahtar in TABLOLAR.items():
            sonuc[anahtar].to_sql(f"{tablo}_yeni", con, index=False, if_exists="replace")
        pd.DataFrame([{"anahtar": k, "deger": json.dumps(v, ensure_ascii=False)} for k, v in sonuc["meta"].items()]) \
            .to_sql("model_calistirma_yeni", con, index=False, if_exists="replace")
        con.execute("BEGIN")
        for tablo in list(TABLOLAR) + ["model_calistirma"]:
            con.execute(f"DROP TABLE IF EXISTS {tablo}")
            con.execute(f"ALTER TABLE {tablo}_yeni RENAME TO {tablo}")
        con.execute("COMMIT")
    except Exception:
        if con.in_transaction:
            con.execute("ROLLBACK")
        raise
    finally:
        con.close()
