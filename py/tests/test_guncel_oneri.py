"""Güncel oranlar, kupon motoru ve kendi oran girişi testleri (internetsiz)."""

from __future__ import annotations

import datetime as dt
import json
import urllib.request

import pytest

from kupon.guncel import depo, fixtures, oddsapi
from kupon.guncel.oddsapi import AnahtarYok, ApiHatasi, KrediSiniri, OddsApi, oranlari_duzle, tahmini_maliyet
from kupon.guncel.piyasa_gorunumu import maclar
from kupon.guncel.takim_eslestir import ApiTakimEslestirici
from kupon.oneri import depo as odepo
from kupon.oneri import motor
from kupon.oneri.oranlarim import bacak_coz, hesapla, oran_coz

ESLESTIRICI = ApiTakimEslestirici(
    {"galatasaray": ["Galatasaray"], "fenerbahce": ["Fenerbahçe", "Fenerbahce"], "besiktas": ["Beşiktaş", "Besiktas"],
     "konyaspor": ["Konyaspor"], "trabzonspor": ["Trabzonspor"], "goztepe": ["Göztepe", "Goztep"]},
)


def api_olayi(olay_id, ev, dep, zaman, kitaplar):
    """kitaplar: {anahtar: (1, X, 2, üst25, alt25 | None)}"""
    b = []
    for k, (o1, ox, o2, ust, alt) in kitaplar.items():
        mk = [{"key": "h2h", "outcomes": [{"name": ev, "price": o1}, {"name": dep, "price": o2},
                                          {"name": "Draw", "price": ox}]}]
        if ust:
            mk.append({"key": "totals", "outcomes": [
                {"name": "Over", "price": ust, "point": 2.5}, {"name": "Under", "price": alt, "point": 2.5},
                {"name": "Over", "price": 3.1, "point": 3.5}, {"name": "Under", "price": 1.35, "point": 3.5}]})
        b.append({"key": k, "title": k.title(), "last_update": zaman, "markets": mk})
    return {"id": olay_id, "sport_key": "x", "commence_time": zaman, "home_team": ev, "away_team": dep, "bookmakers": b}


CEKIM = {"cekim_id": "c1", "zaman_utc": "2026-11-28T10:00:00+00:00"}


# ------------------------------------------------------------------ The Odds API

def test_tahmini_maliyet():
    assert tahmini_maliyet("h2h,totals", "eu") == 2
    assert tahmini_maliyet("h2h,totals", "eu,uk") == 4
    assert tahmini_maliyet("h2h", bookmakers=",".join(f"b{i}" for i in range(11))) == 2


def test_api_yaniti_duzlestirme():
    veri = [api_olayi("e1", "Besiktas JK", "Galatasaray", "2026-11-30T18:00:00Z",
                      {"pinnacle": (2.16, 3.6, 3.2, 1.6, 2.4), "onexbet": (2.2, 3.7, 3.3, None, None)})]
    s = oranlari_duzle(veri, CEKIM, "super_lig", ESLESTIRICI)
    assert {(x["bahisci"], x["pazar"], x["secim"]) for x in s} >= {("pinnacle", "1x2", "X"), ("pinnacle", "au", "UST")}
    assert all(x["cizgi"] in (None, 2.5) for x in s)  # 3.5 çizgisi alınmadı
    assert len(s) == 3 + 2 + 3
    assert s[0]["ev_id"] == "besiktas" and s[0]["dep_id"] == "galatasaray"
    d = {(x["bahisci"], x["secim"]): x["oran"] for x in s}
    assert d[("pinnacle", "1")] == 2.16 and d[("pinnacle", "2")] == 3.2 and d[("pinnacle", "X")] == 3.6
    # Şampiyonlar Ligi'nde Süper Lig kimliği atanmaz
    assert oranlari_duzle(veri, CEKIM, "sampiyonlar_ligi", ESLESTIRICI)[0]["ev_id"] is None


class SahteYanit:
    def __init__(self, govde, basliklar, durum=200):
        self.govde, self.headers, self.status = govde, basliklar, durum

    def read(self):
        return self.govde

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_anahtar_basliga_gider_urlye_gitmez(tmp_path, monkeypatch):
    monkeypatch.setenv("ODDS_API_KEY", "gizli-deneme-degeri")
    yakalanan = {}

    def sahte_urlopen(istek, timeout=0):
        yakalanan["url"], yakalanan["basliklar"] = istek.full_url, dict(istek.header_items())
        veri = [api_olayi("e1", "Fenerbahce", "Konyaspor", "2030-01-01T18:00:00Z", {"pinnacle": (1.5, 4.2, 6.5, 1.8, 2.0)})]
        return SahteYanit(json.dumps(veri).encode(), {"x-requests-last": "2", "x-requests-remaining": "496",
                                                       "x-requests-used": "4"})

    monkeypatch.setattr(urllib.request, "urlopen", sahte_urlopen)
    api = OddsApi(db_yolu=tmp_path / "t.sqlite", eslestirici=ESLESTIRICI)
    s, cekim = api.oranlar("super_lig")
    assert "gizli-deneme-degeri" not in yakalanan["url"] and "apiKey" not in yakalanan["url"]
    assert yakalanan["basliklar"].get("X-api-key") == "gizli-deneme-degeri"
    assert cekim["maliyet"] == 2 and cekim["kalan"] == 496 and len(s) == 5
    with depo.baglan(tmp_path / "t.sqlite") as con:
        ham = con.execute("SELECT ham, parametreler FROM oran_cekimleri").fetchone()
        assert "gizli-deneme-degeri" not in ham[0] + ham[1]
        assert con.execute("SELECT COUNT(*) FROM oran_kayitlari").fetchone()[0] == 5


def test_kredi_siniri_agdan_once_durdurur(tmp_path, monkeypatch):
    monkeypatch.setenv("ODDS_API_KEY", "x")
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: pytest.fail("ağa gidilmemeliydi"))
    api = OddsApi(db_yolu=tmp_path / "t.sqlite")
    zaman = depo.simdi_utc().isoformat()
    depo.cekim_kaydet(api.con, {"cekim_id": "a", "zaman_utc": zaman, "kaynak": "oddsapi", "uc_nokta": "/x",
                                "maliyet": 2, "kullanilan": 499}, [])
    with pytest.raises(KrediSiniri):
        api.oranlar("super_lig")  # 499 + 2 > 500
    monkeypatch.setenv("ODDS_API_AYLIK_KREDI", "600")
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: SahteYanit(b"[]", {"x-requests-last": "0"}))
    api.oranlar("super_lig")  # sınır yükseltilince geçer


def test_bu_ay_kullanilan_ay_basinda_sifirlanir(tmp_path):
    con = depo.baglan(tmp_path / "t.sqlite")
    for i, (z, m, k) in enumerate([("2026-10-30T10:00:00+00:00", 2, 300), ("2026-11-02T10:00:00+00:00", 2, 2),
                                   ("2026-11-05T10:00:00+00:00", 2, 6)]):
        depo.cekim_kaydet(con, {"cekim_id": str(i), "zaman_utc": z, "kaynak": "oddsapi", "uc_nokta": "/x",
                                "maliyet": m, "kullanilan": k}, [])
    assert depo.bu_ay_kullanilan(con, dt.datetime(2026, 11, 28, tzinfo=dt.timezone.utc)) == 6  # max(2+2, 6)


def test_anahtar_yoksa_net_hata(tmp_path, monkeypatch):
    monkeypatch.delenv("ODDS_API_KEY", raising=False)
    monkeypatch.setattr(oddsapi, "anahtar", lambda ad: None)
    with pytest.raises(AnahtarYok, match="the-odds-api.com"):
        OddsApi(db_yolu=tmp_path / "t.sqlite").sporlar()


def test_http_hatasi_kaydedilir(tmp_path, monkeypatch):
    monkeypatch.setenv("ODDS_API_KEY", "x")
    monkeypatch.setattr(oddsapi, "_istek", lambda yol, params: (401, {}, b'{"message":"invalid key"}'))
    api = OddsApi(db_yolu=tmp_path / "t.sqlite")
    with pytest.raises(ApiHatasi, match="401"):
        api.oranlar("super_lig")
    assert api.con.execute("SELECT http, maliyet FROM oran_cekimleri").fetchone() == (401, 0)


# ------------------------------------------------------------------ fixtures.csv

FIXTURES = """﻿Div,Date,Time,HomeTeam,AwayTeam,B365H,B365D,B365A,AvgH,AvgD,AvgA,MaxH,MaxD,MaxA,B365>2.5,B365<2.5
T1,29/11/2026,16:00,Fenerbahce,Goztep,1.30,5.50,9.00,1.31,5.40,8.80,1.36,5.9,10.0,1.70,2.10
T1,15/08/2026,19:00,Besiktas,Trabzonspor,1.90,3.60,3.90,1.92,3.55,3.85,2.0,3.8,4.1,,
E0,29/11/2026,15:00,Arsenal,Chelsea,1.9,3.6,4.0,1.9,3.6,4.0,2,3.8,4.2,1.8,2.0
"""


def test_fixtures_duzle_saat_ve_kimlik():
    from kupon.veri.takimlar import TakimSozlugu
    s, u = fixtures.duzle(FIXTURES, CEKIM, TakimSozlugu())
    assert u == []
    olaylar = {x["olay_id"]: x for x in s}
    assert len(olaylar) == 2  # E0 alınmadı
    fb = next(x for x in s if x["ev_ad"] == "Fenerbahce")
    assert fb["baslangic_utc"] == "2026-11-29T16:00:00+00:00"  # kış: UK = UTC
    bjk = next(x for x in s if x["ev_ad"] == "Besiktas")
    assert bjk["baslangic_utc"] == "2026-08-15T18:00:00+00:00"  # yaz: UK = UTC+1
    assert fb["ev_id"] == "fenerbahce" and fb["dep_id"] == "goztepe"
    assert not any(x["pazar"] == "au" for x in s if x["ev_ad"] == "Besiktas")  # boş A/Ü alınmadı


# ------------------------------------------------------------------ piyasa görünümü

def _oranlar_df(satirlar):
    import pandas as pd
    return pd.DataFrame(satirlar)


def test_referans_sirasi_ve_tekillestirme():
    import pandas as pd
    z = "2030-01-01T18:00:00Z"
    v1 = oranlari_duzle([api_olayi("e1", "Fenerbahce", "Konyaspor", z, {
        "pinnacle": (1.50, 4.2, 6.5, 1.8, 2.0), "onexbet": (1.55, 4.3, 6.8, 1.85, 2.05)})], CEKIM, "super_lig", ESLESTIRICI)
    v2 = oranlari_duzle([api_olayi("e2", "Goztepe", "Trabzonspor", z, {
        "onexbet": (3.0, 3.3, 2.4, None, None), "betsson": (2.9, 3.2, 2.5, None, None)})], CEKIM, "super_lig", ESLESTIRICI)
    fd = [dict(x, kaynak="fd_fixtures", olay_id="fd-1", bahisci="bet365") for x in v1]  # aynı maç yedekte
    ms = maclar(pd.DataFrame(v1 + v2 + fd))
    assert len(ms) == 2  # aynı maç iki kaynaktan: The Odds API tutuldu
    fb = next(m for m in ms if m["ev_id"] == "fenerbahce")
    assert fb["kaynak"] == "oddsapi" and fb["pazarlar"]["1x2"]["referans"] == "pinnacle"
    p = fb["pazarlar"]["1x2"]["secenekler"]
    assert sum(x["olasilik"] for x in p.values()) == pytest.approx(1)
    assert p["1"]["oran"] == 1.50 and p["1"]["en_iyi_oran"] == 1.55 and p["1"]["en_iyi_bahisci"] == "Onexbet"
    gz = next(m for m in ms if m["ev_id"] == "goztepe")
    assert gz["pazarlar"]["1x2"]["referans"] == "ort"  # Pinnacle ve Bet365 yok
    assert gz["pazarlar"]["1x2"]["secenekler"]["1"]["oran"] == pytest.approx(2.95)
    assert "au" not in gz["pazarlar"]


# ------------------------------------------------------------------ kupon motoru

def yapay_mac(i, ev, dep, p1, px, gun=1, lig="super_lig", ev_id=None, dep_id=None, referans="pinnacle"):
    p2 = 1 - p1 - px
    m = 0.05
    secenekler = {s: {"olasilik": p, "oran": round(1 / (p * (1 + m)), 2), "en_iyi_oran": round(1 / (p * (1 + m / 2)), 2),
                      "en_iyi_bahisci": "Onexbet"} for s, p in (("1", p1), ("X", px), ("2", p2))}
    return {"olay_id": f"o{i}", "kaynak": "oddsapi", "lig": lig, "baslangic_utc": f"2030-01-0{gun}T17:00:00+00:00",
            "ev_ad": ev, "dep_ad": dep, "ev_id": ev_id, "dep_id": dep_id, "cekim_zamani_utc": "2029-12-31T10:00:00+00:00",
            "pazarlar": {"1x2": {"referans": referans, "referans_adi": referans.title(), "marj": m, "bahisci_sayisi": 12,
                                 "secenekler": secenekler}}}


SIMDI = dt.datetime(2029, 12, 31, 12, tzinfo=dt.timezone.utc)
ARALIK = (dt.date(2030, 1, 1), dt.date(2030, 1, 9))


@pytest.fixture
def ornek_maclar():
    return [
        yapay_mac(1, "A", "B", 0.75, 0.15, gun=1), yapay_mac(2, "C", "D", 0.68, 0.18, gun=2),
        yapay_mac(3, "E", "F", 0.62, 0.20, gun=3), yapay_mac(4, "G", "H", 0.52, 0.25, gun=4),
        yapay_mac(5, "I", "J", 0.50, 0.26, gun=5), yapay_mac(6, "K", "L", 0.47, 0.27, gun=6),
        yapay_mac(7, "M", "N", 0.40, 0.28, gun=7), yapay_mac(8, "O", "P", 0.36, 0.29, gun=8),
        yapay_mac(9, "R", "S", 0.33, 0.30, gun=9),
    ]


def test_uc_profil_bantlara_uyar(ornek_maclar):
    r = motor.oner(ornek_maclar, 3, 3, *ARALIK, simdi=SIMDI)
    k1, k2, k3 = r["kuponlar"]
    assert [k["profil"] for k in r["kuponlar"]] == ["dusuk_risk", "dengeli", "yuksek_oran"]
    for k in r["kuponlar"]:
        lo, hi = k["profil_bandi"]
        assert all(lo <= s["olasilik"] < hi or (hi >= 1 and s["olasilik"] >= lo) for s in k["secimler"]), k["kupon_id"]
        assert not any("bant dışından" in u for u in k["uyarilar"])
    tum = [s["olay_id"] for k in r["kuponlar"] for s in k["secimler"]]
    assert len(tum) == len(set(tum)) == 9  # maçlar kuponlar arasında tekrar etmedi
    p = 1
    for s in k1["secimler"]:
        p *= s["olasilik"]
    assert k1["birlesik_olasilik"] == pytest.approx(p, abs=1e-5)
    o = 1
    for s in k1["secimler"]:
        o *= s["oran"]
    assert k1["birlesik_oran"] == pytest.approx(o, abs=1e-3)
    assert k1["beklenen_getiri"] == pytest.approx(p * o - 1, abs=1e-4) and k1["beklenen_getiri"] < 0
    assert k1["risk_seviyesi"] == motor.risk_seviyesi(p)
    assert k1["birlesik_olasilik"] > k2["birlesik_olasilik"] > k3["birlesik_olasilik"]


def test_risk_esikleri_sabit():
    assert [motor.risk_seviyesi(x) for x in (0.5, 0.30, 0.2999, 0.12, 0.05, 0.04, 0.0399, 0.0)] == \
        ["düşük", "düşük", "orta", "orta", "yüksek", "yüksek", "çok yüksek", "çok yüksek"]


def test_ayni_mac_ayni_takim_ve_tekrar_uyarilari():
    ms = [yapay_mac(1, "A", "B", 0.75, 0.15, gun=1, ev_id="a"), yapay_mac(2, "A", "C", 0.72, 0.16, gun=2, ev_id="a"),
          yapay_mac(3, "D", "E", 0.70, 0.17, gun=2)]
    r = motor.oner(ms, 2, 2, *ARALIK, simdi=SIMDI)
    k1 = r["kuponlar"][0]
    ids = [s["olay_id"] for s in k1["secimler"]]
    assert len(set(ids)) == len(ids)
    assert not ({"o1", "o2"} <= set(ids))  # A takımı aynı kuponda iki kez yok
    k2 = r["kuponlar"][1]
    assert any("başka bir kuponda" in u for u in k2["uyarilar"]) or len(k2["secimler"]) < 2


def test_ayni_gun_ve_ayni_lig_uyarisi(ornek_maclar):
    ms = [yapay_mac(1, "A", "B", 0.75, 0.15, gun=1), yapay_mac(2, "C", "D", 0.70, 0.18, gun=1)]
    k = motor.oner(ms, 1, 2, *ARALIK, simdi=SIMDI)["kuponlar"][0]
    assert any("aynı gün" in u for u in k["uyarilar"]) and any("aynı ligde" in u for u in k["uyarilar"])


def test_az_mac_ve_bant_disi_uyarisi(ornek_maclar):
    r = motor.oner(ornek_maclar[:2], 1, 3, *ARALIK, simdi=SIMDI)
    assert any("2 maç bulunabildi" in u for u in r["kuponlar"][0]["uyarilar"])
    r = motor.oner(ornek_maclar[6:], 1, 2, *ARALIK, simdi=SIMDI)  # düşük risk bandında maç yok
    assert any("profil bandı dışından" in u for u in r["kuponlar"][0]["uyarilar"])


def test_gecmis_ve_aralik_disi_maclar_alinmaz(ornek_maclar):
    r = motor.oner(ornek_maclar, 1, 3, dt.date(2030, 1, 4), dt.date(2030, 1, 5), simdi=SIMDI)
    assert r["aday_mac_sayisi"] == 2
    r = motor.oner(ornek_maclar, 1, 1, *ARALIK, simdi=dt.datetime(2030, 1, 9, 18, tzinfo=dt.timezone.utc))
    assert r["aday_mac_sayisi"] == 0 and r["kuponlar"][0]["secimler"] == []


class SahteBaglam:
    def tahmin(self, ev, dep, tarih):
        return {"dixon_coles": {"1": 0.30, "X": 0.30, "2": 0.40, "ust_2_5": 0.5, "alt_2_5": 0.5},
                "elo": {"1": 0.35, "X": 0.30, "2": 0.35},
                "uyarilar": ["A: son 4 yılda yalnızca 8 lig maçı, model için az veri"]}


def test_model_ikincil_ve_deger_etiketi_yok(ornek_maclar):
    ms = [yapay_mac(1, "Fenerbahce", "Konyaspor", 0.62, 0.20, ev_id="fenerbahce", dep_id="konyaspor"),
          yapay_mac(2, "Bayern", "Inter", 0.61, 0.21, lig="sampiyonlar_ligi", referans="ort")]
    r = motor.oner(ms, 1, 2, *ARALIK, baglam=SahteBaglam(), simdi=SIMDI)
    sl = next(s for s in r["kuponlar"][0]["secimler"] if s["lig"] == "super_lig")
    sampiyon = next(s for s in r["kuponlar"][0]["secimler"] if s["lig"] == "sampiyonlar_ligi")
    assert sl["olasilik"] == 0.62  # ana olasılık piyasa
    assert sl["model_ikincil"]["dixon_coles"] == 0.30
    assert any("puan farklı" in u and "belirsizlik" in u for u in sl["uyarilar"])
    assert "Model farklı" in sl["uyari_etiketleri"] and sl["secim_gosterim"].startswith("MS ")
    assert any("8 lig maçı" in u for u in sl["uyarilar"]) and "Az veri" in sl["uyari_etiketleri"]
    assert sampiyon["model_ikincil"] is None and any("Pinnacle oranı yok" in u for u in sampiyon["uyarilar"])
    assert any("Şampiyonlar Ligi" in n for n in r["notlar"])

    metin = json.dumps(r, ensure_ascii=False).casefold()
    for anahtar in ('"deger"', '"değer"', '"value"', '"edge"'):
        assert anahtar not in metin
    for yasak in ("garanti", "banko", "güvenli", "kesin", "kaçmaz", "risksiz", "sağlam kupon", "%100", "değer", "fırsat"):
        assert yasak not in metin, yasak


# ------------------------------------------------------------------ kendi oranların

def test_oran_girisi_cozumleme():
    assert oran_coz("1,85") == 1.85 and oran_coz("2.10") == 2.10 and oran_coz(1.5) == 1.5
    with pytest.raises(ValueError):
        oran_coz("0,95")
    o, marj = bacak_coz("1,85/3,40/4,10", "1x2", "X")
    assert o == 3.40 and marj == pytest.approx(1 / 1.85 + 1 / 3.4 + 1 / 4.1 - 1)
    o, marj = bacak_coz("1,90/1,90", "au", "ALT")
    assert o == 1.90 and marj == pytest.approx(2 / 1.9 - 1)
    with pytest.raises(ValueError, match="3 oran"):
        bacak_coz("1,85/3,40", "1x2", "1")


def test_kendi_oranlarinla_hesap(ornek_maclar):
    k = motor.oner(ornek_maclar, 1, 2, *ARALIK, simdi=SIMDI)["kuponlar"][0]
    s1, s2 = k["secimler"]
    r = hesapla(k, ["1,20", 1.30])
    p = s1["olasilik"] * s2["olasilik"]
    assert r["senin_birlesik_oranin"] == pytest.approx(1.2 * 1.3, abs=1e-3)
    assert r["beklenen_getiri"] == pytest.approx(p * 1.56 - 1, abs=1e-4)
    assert r["adil_birlesik_oran"] == pytest.approx(1 / p, abs=1e-3)
    assert r["marj_kaybi"] == pytest.approx(-r["beklenen_getiri"], abs=1e-5)
    assert r["referansa_gore_ek_kayip"] == pytest.approx(r["referans_beklenen_getiri"] - r["beklenen_getiri"], abs=1e-5)
    assert r["bacaklar"][0]["senin_oraninin_ima_ettigi"] == pytest.approx(1 / 1.2, abs=1e-4)
    with pytest.raises(ValueError, match="2 seçim var, 1 oran"):
        hesapla(k, ["1,2"])


def test_oneri_kaydi_ve_okuma(tmp_path, ornek_maclar):
    r = motor.oner(ornek_maclar, 3, 3, *ARALIK, simdi=SIMDI)
    set_id = odepo.kaydet(r, tmp_path / "t.sqlite")
    sid, kuponlar = odepo.set_oku(db_yolu=tmp_path / "t.sqlite", json_yolu=tmp_path / "yok.json")
    assert sid == set_id and set(kuponlar) == {"K1", "K2", "K3"}
    assert kuponlar["K2"]["secimler"] == r["kuponlar"][1]["secimler"]
    with pytest.raises(LookupError):
        odepo.set_oku("yok", tmp_path / "t.sqlite", json_yolu=tmp_path / "yok.json")


# ------------------------------------------------------------------ JSON kaynağı (Mac: SQLite yok)

def test_set_oku_json_yedegi(tmp_path, ornek_maclar):
    from kupon import kopru
    r = motor.oner(ornek_maclar, 3, 3, *ARALIK, simdi=SIMDI)
    js = kopru.zarf_yaz("kuponlar", r["kuponlar"], {"set_id": "20300101T000000Z"}, hedef=tmp_path)
    yok_db = tmp_path / "yok.sqlite"
    sid, kuponlar = odepo.set_oku(db_yolu=yok_db, json_yolu=js)
    assert sid == "20300101T000000Z" and set(kuponlar) == {"K1", "K2", "K3"}
    assert not yok_db.exists()  # okuma SQLite dosyası oluşturmaz
    assert odepo.set_oku("20300101T000000Z", db_yolu=yok_db, json_yolu=js)[0] == sid
    with pytest.raises(LookupError):
        odepo.set_oku("19990101T000000Z", db_yolu=yok_db, json_yolu=js)
    # SQLite'ta daha eski bir set olsa bile set verilmezse arayüzde görünen (JSON) set seçilir
    db = tmp_path / "t.sqlite"
    eski = odepo.kaydet(r, db)
    assert odepo.set_oku(db_yolu=db, json_yolu=js)[0] == sid
    assert odepo.set_oku(eski, db_yolu=db, json_yolu=js)[0] == eski


gercek_db = pytest.mark.skipif(
    not __import__("kupon.ayarlar", fromlist=["DB_YOLU"]).DB_YOLU.exists(), reason="data/kupon.sqlite yok")


@gercek_db
def test_gercek_json_modu_sqlite_ile_ayni_kuponlari_uretir(tmp_path):
    import datetime as dt2
    from kupon import arayuz, kopru
    from kupon.guncel import depo as gdepo
    from kupon.model.tahmin import ModelBaglami
    from kupon.model.veri import maclari_yukle
    from kupon.oneri.json_kaynak import json_maclari
    con = gdepo.baglan()
    if con.execute("SELECT COUNT(*) FROM oran_kayitlari").fetchone()[0] == 0:
        pytest.skip("oran kaydı yok")
    df = maclari_yukle()
    ms = maclar(gdepo.son_oranlar(con), ApiTakimEslestirici.veritabanindan(df))
    if not ms:
        pytest.skip("yaklaşan maç yok")
    detaylar, _ = arayuz.mac_detaylari()
    yol = kopru.zarf_yaz("mac_detaylari", detaylar, {}, hedef=tmp_path)
    jm, jb, _ = json_maclari(yol)
    bas, bit = dt2.date.today(), dt2.date.today() + dt2.timedelta(days=30)
    a = motor.oner(ms, 3, 3, bas, bit, ModelBaglami(dt2.date.today(), df=df))
    b = motor.oner(jm, 3, 3, bas, bit, jb)
    assert a["kuponlar"] == b["kuponlar"] and a["aday_mac_sayisi"] == b["aday_mac_sayisi"]


# ------------------------------------------------------------------ uyarı etiketleri (arayüz okunabilirliği)

def test_secim_gosterimi():
    assert motor.secim_gosterim("1", "Fenerbahçe", "Konyaspor") == "MS 1 · Fenerbahçe"
    assert motor.secim_gosterim("X", "A", "B") == "MS X · Beraberlik"
    assert motor.secim_gosterim("2", "A", "Galatasaray") == "MS 2 · Galatasaray"
    assert motor.secim_gosterim("UST", "A", "B") == "2,5 Üst"


def test_etiket_kural_sirasi():
    assert motor.uyari_etiketi("Tüm maçlar aynı ligde (Şampiyonlar Ligi)") == "Aynı lig"
    assert motor.uyari_etiketi("Şampiyonlar Ligi: model ve geçmiş maç verisi yok") == "Model yok"
    assert motor.uyari_etiketi("1X2 için Pinnacle oranı yok; referans Piyasa ortalaması, marj %8,0") == "1X2 ref: ortalama"
    assert motor.uyari_etiketi("1X2 için Pinnacle oranı yok; referans Bet365, marj %8,0") == "1X2 ref: Bet365"
    assert motor.uyari_etiketi("2,5 alt/üst için Pinnacle oranı yok; referans Ortalama (2 bahisçi), marj %7,4") == "A/Ü ref: ortalama"
    assert motor.uyari_etiketi("2,5 alt/üst: yalnızca 2 bahisçi var") == "A/Ü: az bahisçi"


def test_her_uyari_bir_etikete_duser(ornek_maclar):
    ms = [yapay_mac(1, "Fenerbahce", "Konyaspor", 0.62, 0.20, ev_id="fenerbahce", dep_id="konyaspor"),
          yapay_mac(2, "Bayern", "Inter", 0.61, 0.21, lig="sampiyonlar_ligi", referans="ort"),
          yapay_mac(3, "A", "B", 0.70, 0.15, gun=1)]
    ms[1]["pazarlar"]["1x2"]["bahisci_sayisi"] = 2
    r = motor.oner(ms, 2, 3, *ARALIK, baglam=SahteBaglam(), simdi=SIMDI)
    metinler = [u for k in r["kuponlar"] for u in k["uyarilar"]] + \
               [u for k in r["kuponlar"] for s in k["secimler"] for u in s["uyarilar"]]
    assert metinler
    sahipsiz = [u for u in metinler if motor.uyari_etiketi(u) == "Uyarı"]
    assert sahipsiz == [], sahipsiz
    for k in r["kuponlar"]:
        assert k["uyari_etiketleri"] == motor.etiketler(k["uyarilar"])


@gercek_db
def test_gercek_uyarilarda_ham_kimlik_yok():
    import re
    from kupon import arayuz
    detaylar, _ = arayuz.mac_detaylari()
    metinler = [u for d in detaylar for u in d["uyarilar"]]
    kimlik = re.compile(r"\b[a-z]+_[a-z0-9_]+\b")
    assert not [u for u in metinler if kimlik.search(u)]
    assert not [u for u in metinler if motor.uyari_etiketi(u) == "Uyarı"]
