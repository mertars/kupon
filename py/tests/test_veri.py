"""Veri katmanı testleri. İnternet gerektirmez: örnek CSV'ler test içinde üretilir.

`test_gercek_*` testleri yalnızca `data/ham/` doluysa çalışır (önce
`python -m kupon.veri indir`), aksi halde atlanır.
"""

from __future__ import annotations

import datetime as dt
import json
import sqlite3
from pathlib import Path

import pytest

from kupon import kopru
from kupon.ayarlar import HAM_DIZINI
from kupon.veri import rapor
from kupon.veri.birlestir import birlestir, sezon_oku, tarih_coz
from kupon.veri.indir import guncel_sezon_yili, sezon_adi, sezon_kodu
from kupon.veri.takimlar import BilinmeyenTakim, TakimSozlugu

SOZLUK = TakimSozlugu()


def yaz(dizin: Path, kod: str, metin: str) -> Path:
    yol = dizin / f"T1_{kod}.csv"
    yol.write_text(metin, encoding="utf-8")
    return yol


# ---------------------------------------------------------------- indir


def test_sezon_kodlari():
    assert sezon_kodu(1994) == "9495"
    assert sezon_kodu(1999) == "9900"
    assert sezon_kodu(2026) == "2627"
    assert sezon_adi(1999) == "1999-00"
    assert guncel_sezon_yili(dt.date(2026, 11, 28)) == 2026
    assert guncel_sezon_yili(dt.date(2027, 3, 1)) == 2026
    assert guncel_sezon_yili(dt.date(2027, 7, 1)) == 2027


def test_tarih_iki_bicim():
    assert tarih_coz("13/08/94") == dt.date(1994, 8, 13)
    assert tarih_coz("05/05/05") == dt.date(2005, 5, 5)
    assert tarih_coz("17/03/2007") == dt.date(2007, 3, 17)
    assert tarih_coz("") is None
    assert tarih_coz("2007-03-17") is None


# ---------------------------------------------------------------- takımlar


def test_sezona_gore_esleme():
    assert SOZLUK.bul("Erzurumspor", "1999-00").takim_id == "erzurumspor_1968"
    assert SOZLUK.bul("Erzurumspor", "2026-27").takim_id == "erzurumspor_fk"
    assert SOZLUK.bul("Erzurum BB", "2018-19").takim_id == "erzurumspor_fk"
    assert SOZLUK.bul("Buyuksehyr", "2010-11").standart_ad == "Başakşehir"
    assert SOZLUK.bul("Osmanlispor", "2016-17").takim_id == SOZLUK.bul("Ankaraspor", "2005-06").takim_id
    assert SOZLUK.bul("Gaziantep", "2020-21").takim_id != SOZLUK.bul("Gaziantepspor", "2010-11").takim_id


def test_bilinmeyen_takim_hata_verir():
    with pytest.raises(BilinmeyenTakim):
        SOZLUK.bul("Uydurma FK", "2020-21")
    with pytest.raises(BilinmeyenTakim):  # aralık dışı
        SOZLUK.bul("Erzurumspor", "2015-16")


def test_cakisan_aralik_reddedilir(tmp_path):
    f = tmp_path / "e.csv"
    f.write_text("kaynak_ad,ilk_sezon,son_sezon,takim_id,standart_ad,not\n"
                 "X,2000-01,2010-11,a,A,\nX,2005-06,,b,B,\n", encoding="utf-8")
    with pytest.raises(ValueError):
        TakimSozlugu(f)


# ---------------------------------------------------------------- birleştirme

BASLIK_YENI = "Div,Date,Time,HomeTeam,AwayTeam,FTHG,FTAG,FTR,HTHG,HTAG,HTR,HS,AS,HST,AST,B365H,B365D,B365A,AvgH,AvgD,AvgA,Avg>2.5,Avg<2.5"


def test_bicim_sorunlari_ve_isaretler(tmp_path):
    satirlar = [
        BASLIK_YENI,
        # normal
        "T1,10/08/2024,19:00,Fenerbahce,Galatasaray,2,1,H,1,0,H,10,8,5,3,2.1,3.4,3.3,2.0,3.3,3.5,1.8,2.0",
        # FTR skorla çelişiyor
        "T1,11/08/2024,19:00,Besiktas,Trabzonspor,0,0,H,0,0,D,9,9,3,3,2.0,3.3,3.6,2.0,3.3,3.5,1.9,1.9",
        # geçersiz oran + isabet > şut
        "T1,12/08/2024,19:00,Galatasaray,Besiktas,1,1,D,1,1,D,4,9,6,3,0.5,abc,3.0,2.0,3.3,3.5,1.9,1.9",
        # tarih okunamıyor
        "T1,2024-08-13,19:00,Trabzonspor,Fenerbahce,1,0,H,0,0,D,5,5,2,2,2.0,3.3,3.6,2.0,3.3,3.5,1.9,1.9",
        # skor yok
        "T1,14/08/2024,19:00,Trabzonspor,Galatasaray,,,,,,,,,,,2.0,3.3,3.6,2.0,3.3,3.5,1.9,1.9",
        # boş satır ve Excel artığı
        ",,,,,,,,,,,,,,,,,,,,,,",
        ",,,,,,,,,,,,,,,,,,,#REF!,,,",
        # başlıktan uzun, fazlası dolu: yarıda kalan maç notu
        "T1,15/08/2024,19:00,Fenerbahce,Besiktas,0,3,A,,,,,,,,1.6,3.6,4.7,1.6,3.6,4.6,1.9,1.9,,Fenerbahce,Besiktas,1,1,Abandoned",
        # birebir tekrar (ilk satırın aynısı)
        "T1,10/08/2024,19:00,Fenerbahce,Galatasaray,2,1,H,1,0,H,10,8,5,3,2.1,3.4,3.3,2.0,3.3,3.5,1.8,2.0",
        # başlıktan kısa satır
        "T1,16/08/2024,19:00,Galatasaray,Trabzonspor,3,2,H",
    ]
    s = sezon_oku(yaz(tmp_path, "2425", "\n".join(satirlar) + "\n"), SOZLUK)
    kodlar = [x.kod for x in s.sorunlar]
    assert kodlar.count("TARIH_OKUNAMADI") == 1
    assert kodlar.count("SKOR_YOK") == 1
    assert kodlar.count("ICERIKSIZ_SATIR") == 1
    assert kodlar.count("TEKRAR_AYNI") == 1
    assert {"MS_SONUC_UYUMSUZ", "ORAN_GECERSIZ", "ISABET_SUTTAN_FAZLA", "FAZLA_ALAN", "HUKMEN"} <= set(kodlar)
    assert s.bos_satir == 1 and s.eksik_alan == 1

    m = {(x["ev_kaynak_ad"], x["dep_kaynak_ad"]): x for x in s.maclar}
    assert len(s.maclar) == 5
    assert m[("Besiktas", "Trabzonspor")]["ms_sonuc"] == "X"  # skordan hesaplandı
    gs_bjk = m[("Galatasaray", "Besiktas")]
    assert gs_bjk["oran_b365_1"] is None and gs_bjk["oran_b365_x"] is None and gs_bjk["oran_b365_2"] == 3.0
    hk = m[("Fenerbahce", "Besiktas")]
    assert hk["hukmen"] == 1 and "Abandoned" in hk["kaynak_not"]
    fb_gs = m[("Fenerbahce", "Galatasaray")]
    assert fb_gs["ev_takim"] == "Fenerbahçe" and fb_gs["tarih"] == "2024-08-10" and fb_gs["iy_sonuc"] == "1"
    assert fb_gs["ort_kaynak"] == "Avg" and fb_gs["au25_ort_ust"] == 1.8
    assert m[("Galatasaray", "Trabzonspor")]["oran_ort_1"] is None


def test_eski_betbrain_ortalamasi_ve_yy_tarih(tmp_path):
    metin = ("Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,FTR,BbAvH,BbAvD,BbAvA,BbMxH,BbMxD,BbMxA\n"
             "T1,20/08/05,Fenerbahce,Galatasaray,1,1,D,2.2,3.2,3.1,2.4,3.4,3.3\n")
    s = sezon_oku(yaz(tmp_path, "0506", metin), SOZLUK)
    (m,) = s.maclar
    assert m["tarih"] == "2005-08-20" and m["sezon"] == "2005-06"
    assert m["oran_ort_1"] == 2.2 and m["ort_kaynak"] == "BbAv" and m["oran_max_2"] == 3.3
    assert m["oran_ortk_1"] is None  # Betbrain için kapanış yok


def test_hukmen_olasi_yalnizca_oran_kapsami_yuksekse(tmp_path):
    satir = "T1,{g:02d}/09/2023,Fenerbahce,Galatasaray,1,0,H,0,0,D,2.0,3.3,3.6"
    baslik = "Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,FTR,HTHG,HTAG,HTR,B365H,B365D,B365A"
    takimlar = ["Fenerbahce", "Galatasaray", "Besiktas", "Trabzonspor", "Konyaspor", "Sivasspor"]
    govde = []
    g = 1
    for ev in takimlar:  # 30 oranlı maç
        for dep in takimlar:
            if ev != dep:
                govde.append(satir.format(g=(g % 28) + 1).replace("Fenerbahce,Galatasaray", f"{ev},{dep}"))
                g += 1
    govde[-1] = "T1,28/09/2023,Sivasspor,Konyaspor,0,3,A,,,,,,"  # oransız 3-0
    s = sezon_oku(yaz(tmp_path, "2324", baslik + "\n" + "\n".join(govde) + "\n"), SOZLUK)
    sv = [m for m in s.maclar if m["ev_kaynak_ad"] == "Sivasspor" and m["dep_kaynak_ad"] == "Konyaspor"][0]
    assert sv["hukmen"] == 1 and "HUKMEN_OLASI" in sv["sorunlar"]
    assert sum(m["hukmen"] for m in s.maclar) == 1

    # Oransız eski sezonda 3-0 hükmen sayılmamalı
    eski = "Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,FTR\nT1,01/09/95,Fenerbahce,Galatasaray,3,0,H\n"
    (m,) = sezon_oku(yaz(tmp_path, "9596", eski), SOZLUK).maclar
    assert m["hukmen"] == 0


def test_bilinmeyen_takim_birlestirmeyi_durdurur(tmp_path):
    yaz(tmp_path, "2425", "Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,FTR\nT1,10/08/2024,Uydurma FK,Fenerbahce,1,0,H\n")
    with pytest.raises(BilinmeyenTakim):
        birlestir(ham_dizini=tmp_path, db_yolu=None)


def test_sqlite_rapor_ve_kopru(tmp_path):
    ham = tmp_path / "ham"
    ham.mkdir()
    takimlar = ["Fenerbahce", "Galatasaray", "Besiktas"]
    satirlar = ["Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,FTR,AvgH,AvgD,AvgA"]
    for i, (ev, dep) in enumerate([(a, b) for a in takimlar for b in takimlar if a != b], start=1):
        ev_gol = i % 3  # 0, 1, 2 -> deplasman 1 golle: A, D, H
        ftr = {0: "A", 1: "D", 2: "H"}[ev_gol]
        satirlar.append(f"T1,{i:02d}/09/2020,{ev},{dep},{ev_gol},1,{ftr},2.0,3.3,3.6")
    yaz(ham, "2021", "\n".join(satirlar) + "\n")
    db = tmp_path / "t.sqlite"
    df, r = birlestir(ham_dizini=ham, db_yolu=db, guncel_yil=2030)
    assert r["sezonlar"][0]["beklenen_mac"] == 6 and r["sezonlar"][0]["fark"] == 0
    assert r["sorun_sayilari"] == {}
    with sqlite3.connect(db) as con:
        assert con.execute("SELECT COUNT(*), COUNT(DISTINCT mac_id) FROM maclar").fetchone() == (6, 6)

    md, js = rapor.yaz(r, docs_dizini=tmp_path / "docs", export_dizini=tmp_path / "export")
    assert "Toplam maç: **6**" in md.read_text(encoding="utf-8")
    assert json.loads(js.read_text(encoding="utf-8"))["toplam_mac"] == 6

    yazilan = kopru.disari_aktar(db_yolu=db, hedef=tmp_path / "export")
    zarf = json.loads(yazilan["sezonlar"].read_text(encoding="utf-8"))
    assert zarf["sema"] == kopru.SEMA_SURUMU and zarf["satir_sayisi"] == 1
    assert zarf["veri"][0]["mac"] == 6 and zarf["veri"][0]["takim"] == 3


# ---------------------------------------------------------------- gerçek veri

gercek = pytest.mark.skipif(not any(HAM_DIZINI.glob("T1_*.csv")), reason="data/ham boş (önce indir)")


@pytest.fixture(scope="module")
def gercek_veri():
    return birlestir(db_yolu=None)


@gercek
def test_gercek_tum_sezonlar_tutarli(gercek_veri):
    df, r = gercek_veri
    tamam = [s for s in r["sezonlar"] if s["beklenen_mac"] is not None]
    assert r["sezonlar"][0]["sezon"] == "1994-95"
    assert all(s["fark"] == 0 for s in tamam), [(s["sezon"], s["fark"]) for s in tamam if s["fark"]]
    assert df["mac_id"].is_unique
    assert df["ms_ev_gol"].notna().all() and df["ms_dep_gol"].notna().all()


@gercek
def test_gercek_2022_23_hukmenleri(gercek_veri):
    df, _ = gercek_veri
    s = df[(df.sezon == "2022-23") & (df.hukmen == 1)]
    assert len(s) == 29
    assert set(s.ev_id).union(s.dep_id) >= {"hatayspor", "gaziantep_fk"}


@gercek
def test_gercek_puan_tablosu_2023_24(gercek_veri):
    df, _ = gercek_veri
    s = df[df.sezon == "2023-24"]
    puan: dict[str, int] = {}
    for r in s.itertuples():
        puan[r.ev_id] = puan.get(r.ev_id, 0) + {"1": 3, "X": 1, "2": 0}[r.ms_sonuc]
        puan[r.dep_id] = puan.get(r.dep_id, 0) + {"1": 0, "X": 1, "2": 3}[r.ms_sonuc]
    assert puan["galatasaray"] == 102 and puan["fenerbahce"] == 99  # resmi puan tablosu
