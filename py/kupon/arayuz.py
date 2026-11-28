"""Arayüz için maç detayları: data/export/mac_detaylari.json

Arayüz hesap yapmaz; maç sayfasında gösterilen her sayı burada üretilir:
piyasa olasılıkları ve bahisçi tablosu (son çekim), ikincil model, son form,
ikili geçmiş, veri uyarıları.

Kullanım: python -m kupon.arayuz   (kupon.guncel komutları da sonunda çağırır)
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pandas as pd

from kupon import kopru
from kupon.ayarlar import DB_YOLU
from kupon.guncel import depo
from kupon.guncel.piyasa_gorunumu import maclar
from kupon.guncel.takim_eslestir import ApiTakimEslestirici
from kupon.model.veri import maclari_yukle
from kupon.oneri import motor

FORM_MAC = 5
IKILI_MAC = 6
ESKI_GUN = 365


def _sonuc_harfi(gol: int, yenilen: int) -> str:
    return "G" if gol > yenilen else ("B" if gol == yenilen else "M")


def son_form(df: pd.DataFrame, takim: str, once: pd.Timestamp, n: int = FORM_MAC) -> list[dict]:
    g = df[((df["ev_id"] == takim) | (df["dep_id"] == takim)) & (df["tarih"] < once)].tail(n)
    satirlar = []
    for r in g.iloc[::-1].itertuples(index=False):
        ev = r.ev_id == takim
        gol, yen = (r.ms_ev_gol, r.ms_dep_gol) if ev else (r.ms_dep_gol, r.ms_ev_gol)
        satirlar.append({
            "tarih": r.tarih.date().isoformat(), "sezon": r.sezon, "saha": "İç" if ev else "Dış",
            "rakip": r.dep_takim if ev else r.ev_takim, "skor": f"{gol}-{yen}",
            "sonuc": _sonuc_harfi(int(gol), int(yen)), "hukmen": bool(r.hukmen),
            "eski": bool((once - r.tarih).days > ESKI_GUN),
        })
    return satirlar


def ikili_gecmis(df: pd.DataFrame, a: str, b: str, once: pd.Timestamp, n: int = IKILI_MAC) -> list[dict]:
    g = df[(((df["ev_id"] == a) & (df["dep_id"] == b)) | ((df["ev_id"] == b) & (df["dep_id"] == a)))
           & (df["tarih"] < once)].tail(n)
    return [{"tarih": r.tarih.date().isoformat(), "sezon": r.sezon, "ev": r.ev_takim, "dep": r.dep_takim,
             "skor": f"{r.ms_ev_gol}-{r.ms_dep_gol}", "hukmen": bool(r.hukmen)} for r in g.iloc[::-1].itertuples(index=False)]


def mac_detaylari(db_yolu: Path = DB_YOLU, model: bool = True) -> tuple[list[dict], list[str]]:
    df = maclari_yukle(db_yolu)
    esl = ApiTakimEslestirici.veritabanindan(df)
    ms = maclar(depo.son_oranlar(depo.baglan(db_yolu)), esl)
    notlar: list[str] = []
    baglam = None
    if model:
        try:
            from kupon.model.tahmin import ModelBaglami
            baglam = ModelBaglami(dt.date.today(), df=df)
        except Exception as e:  # model hatası maç listesini engellemesin
            notlar.append(f"Model hesaplanamadı: {e}")
    secenekler = motor.secenekleri_olustur(ms, baglam)
    uyari: dict[str, list[str]] = {}
    for s in secenekler:
        u = uyari.setdefault(s.mac["olay_id"], [])
        u.extend(x for x in s.uyarilar if x not in u and "puan farklı" not in x)

    detaylar = []
    for m in ms:
        bas = pd.Timestamp(m["baslangic_utc"]).tz_convert(motor.ISTANBUL)
        gun_basi = pd.Timestamp(bas.date())
        d = {
            "olay_id": m["olay_id"], "lig": m["lig"], "lig_adi": motor.LIG_ADI.get(m["lig"], m["lig"]),
            "lig_kisa": motor.LIG_KISA.get(m["lig"], m["lig"]),
            "baslangic_tr": bas.isoformat(), "gun": bas.date().isoformat(), "baslangic_utc": m["baslangic_utc"],
            "ev": m["ev_gosterim"], "dep": m["dep_gosterim"], "ev_id": m["ev_id"], "dep_id": m["dep_id"],
            "ev_kaynak_ad": m["ev_ad"], "dep_kaynak_ad": m["dep_ad"],
            "oran_kaynagi": m["kaynak"], "oran_cekim_zamani_utc": m["cekim_zamani_utc"],
            "pazarlar": m["pazarlar"],
            "model_ikincil": None, "form": None, "ikili": None,
            "uyarilar": uyari.get(m["olay_id"], []),
        }
        if m["lig"] == "super_lig" and m["ev_id"] and m["dep_id"]:
            d["form"] = {"ev": son_form(df, m["ev_id"], gun_basi), "dep": son_form(df, m["dep_id"], gun_basi)}
            d["ikili"] = ikili_gecmis(df, m["ev_id"], m["dep_id"], gun_basi)
            if baglam is not None:
                t = baglam.tahmin(m["ev_id"], m["dep_id"], bas.date())
                dc, elo = t["dixon_coles"], t["elo"]
                d["model_ikincil"] = {
                    "dixon_coles": {"1": dc["1"], "X": dc["X"], "2": dc["2"], "UST": dc["ust_2_5"], "ALT": dc["alt_2_5"],
                                    "beklenen_gol_ev": dc["beklenen_gol_ev"], "beklenen_gol_dep": dc["beklenen_gol_dep"]},
                    "elo": {"1": elo["1"], "X": elo["X"], "2": elo["2"], "puan_ev": elo["puan_ev"], "puan_dep": elo["puan_dep"]},
                    "egitim": t["egitim"],
                    "uyarilar": t["uyarilar"],
                    "not": "İkincil bilgi. Model geriye dönük testte piyasayı geçmedi; piyasadan farkı yalnızca belirsizliği gösterir.",
                }
                # model-piyasa ayrışması yalnızca belirsizlik uyarısı
                p = m["pazarlar"].get("1x2", {}).get("secenekler", {})
                for k in ("1", "X", "2"):
                    if k in p and abs(dc[k] - p[k]["olasilik"]) >= motor.MODEL_AYRISMA:
                        d["uyarilar"].append(
                            f"Model ile piyasa {k} için {100 * abs(dc[k] - p[k]['olasilik']):.0f} puan farklı: "
                            "belirsizlik işareti")
        elif m["lig"] == "super_lig":
            d["uyarilar"].append("Takım adı eşleşmedi; form ve geçmiş maçlar yok")
        elif not any("Şampiyonlar Ligi" in u for u in d["uyarilar"]):
            d["uyarilar"].append("Şampiyonlar Ligi: model ve geçmiş maç verisi yok")
        d["uyari_etiketleri"] = motor.etiketler(d["uyarilar"])
        detaylar.append(d)
    return detaylar, notlar


def yaz(db_yolu: Path = DB_YOLU, model: bool = True) -> Path:
    detaylar, notlar = mac_detaylari(db_yolu, model)
    return kopru.zarf_yaz("mac_detaylari", detaylar, {
        "aciklama": "Olasılıklar piyasanın marjsız (Shin) olasılığıdır; model ikincil bilgidir.",
        "notlar": notlar, "ligler": motor.LIG_ADI, "gunler": sorted({d["gun"] for d in detaylar}),
        "son_cekim_utc": max((d["oran_cekim_zamani_utc"] for d in detaylar), default=None),
    })


if __name__ == "__main__":
    print(f"mac_detaylari.json → {yaz()}")
