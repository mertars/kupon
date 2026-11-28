"""Model katmanı testleri.

Çoğu test yapay bir lig üretir (internetsiz, birkaç saniye). `test_gercek_*`
yalnızca data/kupon.sqlite varsa çalışır.
"""

from __future__ import annotations

import sqlite3

import numpy as np
import pandas as pd
import penaltyblog as pb
import pytest

from kupon.ayarlar import DB_YOLU
from kupon.model import deger as D
from kupon.model import olcutler as O
from kupon.model.dixon_coles import DCModeli
from kupon.model.elo import BASLANGIC, EloSistemi, SiraliLojit, beklenen_skor, gol_farki_carpani
from kupon.model.geriye_test import walk_forward
from kupon.model.piyasa import piyasa, piyasa_1x2, shin
from kupon.model.tahmin import tahmin_et
from kupon.model.veri import egitim_kumesi

TAKIMLAR = ["fenerbahce", "galatasaray", "besiktas", "trabzonspor", "konyaspor",
            "sivasspor", "kasimpasa", "alanyaspor", "rizespor", "antalyaspor"]
ADLAR = {"fenerbahce": "Fenerbahçe", "galatasaray": "Galatasaray", "besiktas": "Beşiktaş",
         "trabzonspor": "Trabzonspor", "konyaspor": "Konyaspor", "sivasspor": "Sivasspor",
         "kasimpasa": "Kasımpaşa", "alanyaspor": "Alanyaspor", "rizespor": "Çaykur Rizespor",
         "antalyaspor": "Antalyaspor"}


def yapay_lig(sezon_sayisi: int = 6, tohum: int = 1, ilk_yil: int = 2015) -> pd.DataFrame:
    """10 takımlı, çift devreli yapay lig. Son sezonda bir takım değişir (yükselen takım)."""
    rng = np.random.default_rng(tohum)
    guc = {t: rng.normal(0, 0.3) for t in TAKIMLAR + ["yeni_fk"]}
    satirlar = []
    for s in range(sezon_sayisi):
        yil = ilk_yil + s
        takimlar = TAKIMLAR if s < sezon_sayisi - 1 else TAKIMLAR[:-1] + ["yeni_fk"]
        eslesmeler = [(a, b) for a in takimlar for b in takimlar if a != b]
        rng.shuffle(eslesmeler)
        bas = pd.Timestamp(f"{yil}-08-10")
        for i, (ev, dep) in enumerate(eslesmeler):
            tarih = bas + pd.Timedelta(days=7 * (i // 5))  # günde 5 maç
            le, ld = np.exp(0.25 + guc[ev] - guc[dep]), np.exp(guc[dep] - guc[ev])
            ge, gd = int(rng.poisson(le)), int(rng.poisson(ld))
            p = pb.models.create_dixon_coles_grid(le, ld, 0.0)
            p1, px, p2 = p.home_win, p.draw, p.away_win
            alt, _, ust = p.totals(2.5)
            sezon = f"{yil}-{(yil + 1) % 100:02d}"
            satirlar.append({
                "mac_id": f"T1-{sezon}-{tarih.date()}-{ev}-{dep}", "lig": "T1", "sezon": sezon, "sezon_yili": yil,
                "tarih": tarih, "ev_id": ev, "dep_id": dep, "ev_takim": ADLAR.get(ev, "Yeni FK"),
                "dep_takim": ADLAR.get(dep, "Yeni FK"), "ev_kaynak_ad": ev.title(), "dep_kaynak_ad": dep.title(),
                "ms_ev_gol": ge, "ms_dep_gol": gd, "ms_sonuc": "1" if ge > gd else ("2" if ge < gd else "X"),
                "hukmen": 0,
                "oran_ps_1": 1 / (p1 * 1.05), "oran_ps_x": 1 / (px * 1.05), "oran_ps_2": 1 / (p2 * 1.05),
                "au25_ps_ust": 1 / (ust * 1.05), "au25_ps_alt": 1 / (alt * 1.05),
            })
    return pd.DataFrame(satirlar).sort_values(["tarih", "mac_id"]).reset_index(drop=True)


@pytest.fixture(scope="module")
def lig():
    return yapay_lig()


TAHMIN_SUTUNLARI = ["dc_1", "dc_x", "dc_2", "dc_ust25", "elo_1", "elo_x", "elo_2", "elo_ev", "elo_dep"]


# ------------------------------------------------------------------ sızıntı

def test_gelecek_degisince_gecmis_tahminler_degismez(lig):
    son = lig["sezon"].max()
    tarihler = sorted(lig.loc[lig.sezon == son, "tarih"].unique())
    kesim = tarihler[len(tarihler) // 2]
    a = walk_forward(lig, [son], ilerleme=False)

    bozuk = lig.copy()
    gelecek = bozuk["tarih"] >= kesim  # kesim günü DAHİL: aynı gün maçları da birbirini görmemeli
    bozuk.loc[gelecek, "ms_ev_gol"] = 9
    bozuk.loc[gelecek, "ms_dep_gol"] = 0
    bozuk.loc[gelecek, "ms_sonuc"] = "1"
    b = walk_forward(bozuk, [son], ilerleme=False)

    once = pd.to_datetime(a["tarih"]) <= kesim
    pd.testing.assert_frame_equal(a.loc[once, TAHMIN_SUTUNLARI], b.loc[once, TAHMIN_SUTUNLARI])
    # bozma işe yaradı mı? sonraki tahminler değişmeli
    assert not np.allclose(a.loc[~once, "dc_1"], b.loc[~once, "dc_1"])


def test_dc_gelecek_veya_hukmen_ile_egitilmez(lig):
    tarih = lig["tarih"].iloc[-1]
    with pytest.raises(ValueError, match="sızıntı"):
        DCModeli().egit(lig, lig["tarih"].iloc[100])
    h = egitim_kumesi(lig, tarih).copy()
    h.iloc[0, h.columns.get_loc("hukmen")] = 1
    with pytest.raises(ValueError, match="hükmen"):
        DCModeli().egit(h, tarih)


def test_hukmen_mac_tahminleri_etkilemez(lig):
    son = lig["sezon"].max()
    x = lig.copy()
    i = x.index[(x.sezon == son)][3]
    x.loc[i, ["hukmen", "ms_ev_gol", "ms_dep_gol", "ms_sonuc"]] = [1, 3, 0, "1"]
    y = x.copy()
    y.loc[i, ["ms_ev_gol", "ms_dep_gol"]] = [30, 0]
    a = walk_forward(x, [son], ilerleme=False)
    b = walk_forward(y, [son], ilerleme=False)
    assert x.loc[i, "mac_id"] not in set(a["mac_id"])  # değerlendirmeye de girmez
    pd.testing.assert_frame_equal(a[TAHMIN_SUTUNLARI], b[TAHMIN_SUTUNLARI])


def test_walk_forward_cikti_tutarli(lig):
    t = walk_forward(lig, [lig["sezon"].max()], ilerleme=False)
    for cols in (["dc_1", "dc_x", "dc_2"], ["elo_1", "elo_x", "elo_2"], ["piyasa_1", "piyasa_x", "piyasa_2"]):
        assert np.allclose(t[cols].sum(axis=1), 1.0)
    assert np.allclose(t["dc_ust25"] + t["dc_alt25"], 1.0)
    assert (t["dc_son_egitim_tarihi"] < t["tarih"]).all()
    assert set(t["piyasa_kaynak_1x2"]) == {"ps"}
    # yükselen takımın ilk maçında DC yedeği kullanılır, sonra kullanılmaz
    yeni = t[(t.ev_id == "yeni_fk") | (t.dep_id == "yeni_fk")]
    assert (yeni.iloc[0][["dc_ev_yedek", "dc_dep_yedek"]].sum()) == 1
    assert yeni.iloc[-1][["dc_ev_yedek", "dc_dep_yedek"]].sum() == 0


# ------------------------------------------------------------------ piyasa

def test_piyasa_kaynak_sirasi():
    tam = {"oran_ps_1": 2.0, "oran_ps_x": 3.4, "oran_ps_2": 3.9, "oran_b365_1": 2.1, "oran_b365_x": 3.3,
           "oran_b365_2": 3.6, "oran_ort_1": 2.05, "oran_ort_x": 3.3, "oran_ort_2": 3.7}
    assert piyasa_1x2(tam)["piyasa_kaynak_1x2"] == "ps"
    assert piyasa_1x2({**tam, "oran_ps_x": None})["piyasa_kaynak_1x2"] == "b365"
    assert piyasa_1x2({**tam, "oran_ps_1": float("nan"), "oran_b365_2": None})["piyasa_kaynak_1x2"] == "ort"
    assert piyasa_1x2({})["piyasa_kaynak_1x2"] is None
    r = piyasa({**tam, "au25_b365_ust": 1.9, "au25_b365_alt": 1.9})
    assert r["piyasa_kaynak_au"] == "b365" and r["piyasa_ust"] == pytest.approx(0.5)
    assert sum(r[k] for k in ("piyasa_1", "piyasa_x", "piyasa_2")) == pytest.approx(1.0)
    assert r["oran_1"] == 2.0 and r["marj_1x2"] > 0


def test_shin_kutuphane_ile_ayni():
    o = [2.1, 3.4, 3.6]
    p, marj = shin(o)
    ref = pb.implied.calculate_implied(o, method="shin")
    assert np.allclose(p, ref.probabilities, atol=1e-9) and marj == pytest.approx(ref.margin)
    assert p[0] < 1 / o[0]  # favoriden marj daha az düşülür ama yine de 1/oran'dan küçük


# ------------------------------------------------------------------ Dixon-Coles

def test_dc_parametrelestirme_penaltyblog_ile_ayni(lig):
    tarih = lig["tarih"].iloc[-1]
    e = egitim_kumesi(lig, tarih)
    m = DCModeli(xi=0.0).egit(e, tarih)
    ref = pb.models.DixonColesGoalModel(e.ms_ev_gol, e.ms_dep_gol, e.ev_id, e.dep_id)
    ref.fit()
    for ev, dep in (("fenerbahce", "galatasaray"), ("rizespor", "besiktas")):
        t, g = m.tahmin(ev, dep), ref.predict(ev, dep)
        assert [t.p1, t.px, t.p2] == pytest.approx([g.home_win, g.draw, g.away_win], abs=2e-3)
        assert t.ust25 == pytest.approx(g.totals(2.5)[2], abs=2e-3)


def test_dc_gorulmemis_takim_yedegi(lig):
    tarih = lig["tarih"].iloc[-1]
    ilk = lig.loc[(lig.ev_id == "yeni_fk") | (lig.dep_id == "yeni_fk"), "tarih"].min()
    m = DCModeli().egit(egitim_kumesi(lig, ilk), tarih)
    t = m.tahmin("yeni_fk", "fenerbahce")
    assert t.ev_yedek and not t.dep_yedek and t.ev_mac == 0
    assert t.p1 + t.px + t.p2 == pytest.approx(1.0)


# ------------------------------------------------------------------ Elo

def test_gol_farki_carpani():
    assert [gol_farki_carpani(d) for d in (0, 1, -1, 2, 3, 5)] == [1, 1, 1, 1.5, 14 / 8, 16 / 8]


def test_elo_sifir_toplam_ve_ayni_gun():
    df = pd.DataFrame({
        "sezon": ["2020-21"] * 3, "tarih": pd.to_datetime(["2020-08-10", "2020-08-10", "2020-08-17"]),
        "ev_id": ["a", "c", "a"], "dep_id": ["b", "a", "c"],
        "ms_ev_gol": [3, 0, 1], "ms_dep_gol": [0, 0, 1], "hukmen": [0, 0, 0],
    })
    # a aynı gün iki maç oynuyor (yapay): ikinci maçta da gün başı puanı görülmeli
    e = EloSistemi()
    p = e.oynat(df)
    assert p.loc[0, "elo_ev"] == BASLANGIC and p.loc[1, "elo_dep"] == BASLANGIC
    assert sum(e.puan.values()) == pytest.approx(3 * BASLANGIC)
    beklenen = 20 * 14 / 8 * (1 - beklenen_skor(1500, 1500))  # 3-0 galibiyet
    beklenen += 20 * (0.5 - (1 - beklenen_skor(1500, 1500)))   # deplasmanda 0-0
    assert p.loc[2, "elo_ev"] == pytest.approx(BASLANGIC + beklenen)


def test_elo_yukselen_takim_baslangici(lig):
    e = EloSistemi()
    p = e.oynat(lig).join(lig[["ev_id", "dep_id", "sezon"]])
    son = lig["sezon"].max()
    ilk = p[(p.sezon == son) & ((p.ev_id == "yeni_fk") | (p.dep_id == "yeni_fk"))].iloc[0]
    puan = ilk.elo_ev if ilk.ev_id == "yeni_fk" else ilk.elo_dep
    assert puan < BASLANGIC  # ortalamada değil, alt sıralar seviyesinde başlar
    assert e.tahmin_puani("yeni_fk", son) == (pytest.approx(e.puan["yeni_fk"]), False)


def test_sirali_lojit_bilinen_parametreleri_bulur():
    rng = np.random.default_rng(0)
    fark = rng.normal(0, 150, 20000)
    gercek = SiraliLojit(c0=-1.2, c1=0.0, b=0.9)
    p = gercek.olasilik(fark)
    u = rng.random(len(fark))
    sonuc = np.where(u < p[:, 2], "2", np.where(u < p[:, 2] + p[:, 1], "X", "1"))
    m = SiraliLojit().egit(fark, sonuc)
    assert (m.c0, m.c1, m.b) == pytest.approx((-1.2, 0.0, 0.9), abs=0.06)
    q = m.olasilik([-300, 0, 300])
    assert np.allclose(q.sum(axis=1), 1) and q[0, 0] < q[1, 0] < q[2, 0]


# ------------------------------------------------------------------ ölçütler

def test_olcutler():
    p = np.array([[0.5, 0.3, 0.2], [0.2, 0.3, 0.5], [1.0, 0.0, 0.0]])
    y = np.array([0, 1, 0])
    assert O.rps_dizi(p, y) == pytest.approx(pb.metrics.rps_array(p, y))
    assert O.rps_dizi(p, y)[2] == 0 and O.brier_dizi(p, y)[2] == 0
    assert O.brier_dizi(p, y)[0] == pytest.approx(0.25 + 0.09 + 0.04)
    assert O.logloss_dizi(p, y)[:2] == pytest.approx([-np.log(0.5), -np.log(0.3)])
    au = O.olcut_au(np.array([0.7, 0.4]), np.array([1, 0]))
    assert au["brier"] == pytest.approx((0.09 + 0.16) / 2)
    k = O.kalibrasyon(np.array([0.05, 0.07, 0.95]), np.array([0, 1, 1]))
    assert k["n"].tolist() == [2, 1] and k["gozlenen"].tolist() == [0.5, 1.0]
    f = O.eslestirilmis_fark(np.ones(100), np.zeros(100))
    assert f["fark"] == 1 and f["ci_alt"] == 1 and f["ci_ust"] == 1


# ------------------------------------------------------------------ değer simülasyonu

def test_deger_secimi_ve_kar():
    df = pd.DataFrame({
        "mac_id": ["a", "b", "c"], "sezon": ["s"] * 3, "ms_sonuc": ["1", "2", "X"], "toplam_gol": [3, 1, 2],
        "m1": [0.55, 0.30, 0.40], "mx": [0.25, 0.25, 0.30], "m2": [0.20, 0.45, 0.30],
        "piyasa_1": [0.50, 0.40, 0.40], "piyasa_x": [0.25, 0.25, 0.30], "piyasa_2": [0.25, 0.35, 0.30],
        "oran_1": [1.9, 2.4, 2.4], "oran_x": [3.8, 3.8, 3.2], "oran_2": [3.8, 2.7, 3.2],
    })
    b = D.bahisleri_sec(df, "1x2", ["m1", "mx", "m2"], 0.05)
    assert b["mac_id"].tolist() == ["a", "b"]  # c'de değer yok; eşik dahil (0.05)
    assert b["secim"].tolist() == ["1", "2"]
    assert b["kar"].tolist() == pytest.approx([0.9, 1.7])
    o = D.ozet(b)
    assert o["bahis"] == 2 and o["roi"] == pytest.approx(1.3) and o["isabet"] == 1.0
    assert D.ozet(D.bahisleri_sec(df, "1x2", ["m1", "mx", "m2"], 0.2))["bahis"] == 0
    assert D.ESIKLER == (0.02, 0.04, 0.06, 0.08, 0.10)  # önceden sabit


# ------------------------------------------------------------------ tahmin fonksiyonu

def test_tahmin_et(lig):
    r = tahmin_et("FENERBAHCE", "Çaykur Rizespor", tarih="2021-06-01", df=lig)
    assert r["ev"] == "fenerbahce" and r["dep"] == "rizespor" and r["sezon"] == "2020-21"
    d, e = r["dixon_coles"], r["elo"]
    assert d["1"] + d["X"] + d["2"] == pytest.approx(1) and d["ust_2_5"] + d["alt_2_5"] == pytest.approx(1)
    assert e["1"] + e["X"] + e["2"] == pytest.approx(1)
    assert r["egitim"]["son_mac_tarihi"] < "2021-06-01"
    with pytest.raises(ValueError, match="bulunamadı"):
        tahmin_et("Uydurma", "Fenerbahçe", tarih="2021-06-01", df=lig)
    # tarih geçmişteyse sonraki maçlar kullanılmaz
    a = tahmin_et("Galatasaray", "Beşiktaş", tarih="2018-01-01", df=lig)
    b = tahmin_et("Galatasaray", "Beşiktaş", tarih="2018-01-01", df=lig.assign(
        ms_ev_gol=np.where(lig.tarih >= "2018-01-01", 9, lig.ms_ev_gol)))
    assert a["dixon_coles"] == b["dixon_coles"] and a["elo"] == b["elo"]


# ------------------------------------------------------------------ SQLite

def test_veri_birlestirme_model_tablolarini_silmez(tmp_path):
    from kupon.veri.birlestir import yaz_sqlite
    db = tmp_path / "k.sqlite"
    with sqlite3.connect(db) as con:
        con.execute("CREATE TABLE model_olcutleri (x INTEGER)")
        con.execute("INSERT INTO model_olcutleri VALUES (7)")
    yaz_sqlite(pd.DataFrame({"mac_id": ["a"], "tarih": ["2020-01-01"], "ev_id": ["x"], "dep_id": ["y"]}), db)
    yaz_sqlite(pd.DataFrame({"mac_id": ["b"], "tarih": ["2020-01-02"], "ev_id": ["x"], "dep_id": ["y"]}), db)
    with sqlite3.connect(db) as con:
        assert con.execute("SELECT x FROM model_olcutleri").fetchall() == [(7,)]
        assert con.execute("SELECT mac_id FROM maclar").fetchall() == [("b",)]


# ------------------------------------------------------------------ gerçek veri

gercek = pytest.mark.skipif(not DB_YOLU.exists(), reason="data/kupon.sqlite yok")


@gercek
def test_gercek_tahmin():
    r = tahmin_et("Galatasaray", "Fenerbahçe", tarih="2026-12-01")
    assert r["egitim"]["son_mac_tarihi"] < "2026-12-01" and r["egitim"]["dc_mac"] > 1000
    assert 0.05 < r["dixon_coles"]["1"] < 0.9 and 0.05 < r["elo"]["1"] < 0.9


@gercek
def test_gercek_geriye_test_tablolari():
    with sqlite3.connect(DB_YOLU) as con:
        tablolar = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "model_tahminleri" not in tablolar:
            pytest.skip("geriye test henüz çalıştırılmadı")
        t = pd.read_sql("SELECT tarih, dc_son_egitim_tarihi, mac_id FROM model_tahminleri", con)
        h = pd.read_sql("SELECT mac_id FROM maclar WHERE hukmen = 1", con)
    assert (t["dc_son_egitim_tarihi"] < t["tarih"]).all()
    assert not set(t["mac_id"]) & set(h["mac_id"])
