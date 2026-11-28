"""Ham sezon CSV'lerini tek `maclar` tablosunda birleştirir ve doğrular.

Kurallar:
- Satırlar `csv` modülüyle tek tek okunur; başlıktan uzun/kısa satırlar
  atlanmaz (pandas'ın sessizce attığı satırlar dahil), düzeltilip raporlanır.
- Skoru ya da tarihi okunamayan satır tabloya alınmaz, rapora yazılır.
- Diğer sorunlar satırı silmez; `sorunlar` sütununa kod olarak işlenir.
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import re
import sqlite3
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from kupon.ayarlar import DB_YOLU, HAM_DIZINI
from kupon.veri import sutunlar as S
from kupon.veri.indir import guncel_sezon_yili
from kupon.veri.takimlar import BilinmeyenTakim, TakimSozlugu

LIG = "T1"
ORAN_MIN, ORAN_MAX = 1.01, 1000.0
MARJ_MIN, MARJ_MAX = 1.0, 1.35  # tek bahisçi 1X2 toplam ima olasılığı
MARJ_DISI_ONEKLER = {"max"}  # en yüksek oranlar karışımı: marj < 1 olabilir


@dataclass
class Sorun:
    sezon: str
    satir: int | None
    mac: str
    kod: str
    aciklama: str
    eylem: str  # "satır alınmadı" | "işaretlendi" | "değer boşaltıldı" | "düzeltildi"


@dataclass
class SezonSonucu:
    sezon: str
    dosya: str
    satir_ham: int = 0
    bos_satir: int = 0
    fazla_bos_alan: int = 0
    eksik_alan: int = 0
    maclar: list[dict] = field(default_factory=list)
    sorunlar: list[Sorun] = field(default_factory=list)
    kaynak_sutunlar: list[str] = field(default_factory=list)


def sezon_from_dosya(yol: Path) -> tuple[str, int]:
    """'T1_9495.csv' -> ('1994-95', 1994)."""
    kod = re.search(r"_(\d{4})\.csv$", yol.name).group(1)
    a = int(kod[:2])
    yil = 1900 + a if a >= 90 else 2000 + a
    return f"{yil}-{(yil + 1) % 100:02d}", yil


def _metin(b: bytes) -> str:
    try:
        return b.decode("utf-8-sig")
    except UnicodeDecodeError:
        return b.decode("latin-1")


def tarih_coz(deger: str) -> dt.date | None:
    deger = (deger or "").strip()
    for bicim in ("%d/%m/%Y", "%d/%m/%y"):
        try:
            d = dt.datetime.strptime(deger, bicim).date()
        except ValueError:
            continue
        if bicim == "%d/%m/%y":  # 94 -> 1994, 05 -> 2005
            yil = 1900 + d.year % 100 if d.year % 100 >= 90 else 2000 + d.year % 100
            d = d.replace(year=yil)
        return d
    return None


def _tamsayi(deger: str) -> int | None | str:
    """Boş -> None, geçerli -> int, geçersiz -> 'HATA'."""
    deger = (deger or "").strip()
    if deger == "":
        return None
    try:
        f = float(deger)
    except ValueError:
        return "HATA"
    if f != int(f) or f < 0:
        return "HATA"
    return int(f)


def _ondalik(deger: str) -> float | None | str:
    deger = (deger or "").strip()
    if deger == "":
        return None
    try:
        return float(deger)
    except ValueError:
        return "HATA"


def _sonuc(ev: int, dep: int) -> str:
    return "1" if ev > dep else ("2" if ev < dep else "X")


KAYNAK_SONUC = {"H": "1", "D": "X", "A": "2"}


def _ilk_dolu(kayit: dict[str, str], adaylar: list[str]) -> tuple[str, str | None]:
    """Adaylardan ilk dolu olanın (değer, sütun adı)."""
    for a in adaylar:
        v = (kayit.get(a) or "").strip()
        if v != "":
            return v, a
    return "", None


def sezon_oku(yol: Path, sozluk: TakimSozlugu) -> SezonSonucu:
    sezon, sezon_yili = sezon_from_dosya(yol)
    sonuc = SezonSonucu(sezon=sezon, dosya=yol.name)
    satirlar = list(csv.reader(io.StringIO(_metin(yol.read_bytes()))))
    if not satirlar:
        sonuc.sorunlar.append(Sorun(sezon, None, "", "BOS_DOSYA", "Dosya boş", "satır alınmadı"))
        return sonuc

    baslik = [h.strip() for h in satirlar[0]]
    sonuc.kaynak_sutunlar = [h for h in baslik if h]
    n = len(baslik)
    pencere = (dt.date(sezon_yili, 7, 1), dt.date(sezon_yili + 1, 8, 31))

    for satir_no, ham in enumerate(satirlar[1:], start=2):
        sonuc.satir_ham += 1
        if not any(x.strip() for x in ham):
            sonuc.bos_satir += 1
            continue
        kaynak_not = ""
        sorun_kodlari: list[str] = []
        if len(ham) > n:
            fazla = ham[n:]
            if any(x.strip() for x in fazla):
                kaynak_not = " | ".join(x.strip() for x in fazla if x.strip())
            else:
                sonuc.fazla_bos_alan += 1
            ham = ham[:n]
        elif len(ham) < n:
            sonuc.eksik_alan += 1
            ham = ham + [""] * (n - len(ham))
        k = {baslik[i]: ham[i] for i in range(n) if baslik[i]}

        ev_ad, dep_ad = k.get("HomeTeam", "").strip(), k.get("AwayTeam", "").strip()
        mac_etiket = f"{ev_ad} - {dep_ad}"

        def sorun(kod: str, aciklama: str, eylem: str = "işaretlendi") -> None:
            sonuc.sorunlar.append(Sorun(sezon, satir_no, mac_etiket, kod, aciklama, eylem))
            if eylem != "satır alınmadı":
                sorun_kodlari.append(kod)

        if kaynak_not:
            sorun("FAZLA_ALAN", f"Başlıkta olmayan dolu alanlar: {kaynak_not}", "düzeltildi")

        # --- Zorunlu alanlar: tarih, takımlar, skor ---
        if not (k.get("Date", "").strip() or ev_ad or dep_ad):
            dolu = [f"{b}={v.strip()}" for b, v in k.items() if v.strip()]
            sorun("ICERIKSIZ_SATIR", "Tarih ve takım yok; içerik: " + ", ".join(dolu[:5]), "satır alınmadı")
            continue
        tarih = tarih_coz(k.get("Date", ""))
        if tarih is None:
            sorun("TARIH_OKUNAMADI", f"Tarih: '{k.get('Date', '')}'", "satır alınmadı")
            continue
        if not ev_ad or not dep_ad:
            sorun("TAKIM_YOK", "Ev ya da deplasman takımı boş", "satır alınmadı")
            continue
        try:
            ev = sozluk.bul(ev_ad, sezon)
            dep = sozluk.bul(dep_ad, sezon)
        except BilinmeyenTakim:
            raise
        if ev.takim_id == dep.takim_id:
            sorun("AYNI_TAKIM", "Ev ve deplasman aynı takım", "satır alınmadı")
            continue

        ev_gol = _tamsayi(_ilk_dolu(k, S.SONUC["ms_ev_gol"])[0])
        dep_gol = _tamsayi(_ilk_dolu(k, S.SONUC["ms_dep_gol"])[0])
        if ev_gol is None or dep_gol is None:
            sorun("SKOR_YOK", "Maç sonu skoru boş", "satır alınmadı")
            continue
        if ev_gol == "HATA" or dep_gol == "HATA":
            sorun("SKOR_GECERSIZ", "Maç sonu skoru sayı değil", "satır alınmadı")
            continue

        if not (pencere[0] <= tarih <= pencere[1]):
            sorun("TARIH_SEZON_DISI", f"{tarih.isoformat()} sezon aralığı dışında")

        ms_sonuc = _sonuc(ev_gol, dep_gol)
        ftr = _ilk_dolu(k, S.SONUC["ms_sonuc_kaynak"])[0].upper()
        if ftr and KAYNAK_SONUC.get(ftr) != ms_sonuc:
            sorun("MS_SONUC_UYUMSUZ", f"FTR='{ftr}' ama skor {ev_gol}-{dep_gol}; skordan hesaplandı", "düzeltildi")

        kayit: dict = {
            "lig": LIG,
            "sezon": sezon,
            "sezon_yili": sezon_yili,
            "tarih": tarih.isoformat(),
            "saat_kaynak": (k.get("Time") or "").strip() or None,
            "ev_id": ev.takim_id,
            "dep_id": dep.takim_id,
            "ev_takim": ev.standart_ad,
            "dep_takim": dep.standart_ad,
            "ev_kaynak_ad": ev_ad,
            "dep_kaynak_ad": dep_ad,
            "ms_ev_gol": ev_gol,
            "ms_dep_gol": dep_gol,
            "ms_sonuc": ms_sonuc,
        }

        # --- Devre ---
        iy_ev = _tamsayi(k.get("HTHG", ""))
        iy_dep = _tamsayi(k.get("HTAG", ""))
        if "HATA" in (iy_ev, iy_dep):
            sorun("IY_GECERSIZ", "Devre skoru sayı değil", "değer boşaltıldı")
            iy_ev = iy_dep = None
        if iy_ev is not None and iy_dep is not None:
            if iy_ev > ev_gol or iy_dep > dep_gol:
                sorun("IY_GOL_FAZLA", f"Devre {iy_ev}-{iy_dep} > maç sonu {ev_gol}-{dep_gol}")
            htr = (k.get("HTR") or "").strip().upper()
            if htr and KAYNAK_SONUC.get(htr) != _sonuc(iy_ev, iy_dep):
                sorun("IY_SONUC_UYUMSUZ", f"HTR='{htr}' ama devre {iy_ev}-{iy_dep}; skordan hesaplandı", "düzeltildi")
            kayit["iy_sonuc"] = _sonuc(iy_ev, iy_dep)
        else:
            kayit["iy_sonuc"] = None
        kayit["iy_ev_gol"], kayit["iy_dep_gol"] = iy_ev, iy_dep
        kayit["hakem"] = (k.get("Referee") or "").strip() or None

        # --- İstatistik ---
        for std, adaylar in S.ISTATISTIK.items():
            v, _ = _ilk_dolu(k, adaylar)
            deger = _ondalik(v) if std.endswith("_xg") else _tamsayi(v)
            if deger == "HATA":
                sorun("ISTATISTIK_GECERSIZ", f"{std}='{v}'", "değer boşaltıldı")
                deger = None
            kayit[std] = deger
        for taraf in ("ev", "dep"):
            sut, isabet = kayit[f"{taraf}_sut"], kayit[f"{taraf}_isabetli_sut"]
            if sut is not None and isabet is not None and isabet > sut:
                sorun("ISABET_SUTTAN_FAZLA", f"{taraf}: isabetli {isabet} > şut {sut}")

        # --- Oranlar ---
        ort_kaynak = None
        for std, adaylar in {**S.ORAN_1X2, **S.ORAN_AU}.items():
            v, kaynak_sutun = _ilk_dolu(k, adaylar)
            deger = _ondalik(v)
            if deger == "HATA" or (deger is not None and not (ORAN_MIN <= deger <= ORAN_MAX)):
                sorun("ORAN_GECERSIZ", f"{kaynak_sutun}='{v}'", "değer boşaltıldı")
                deger = None
            kayit[std] = deger
            if std == "oran_ort_1" and kaynak_sutun:
                ort_kaynak = "Avg" if kaynak_sutun.startswith("Avg") else "BbAv"
        kayit["ort_kaynak"] = ort_kaynak

        for onek in S.BAHISCI_1X2:
            if onek in MARJ_DISI_ONEKLER:
                continue
            for k_ek in ("", "k"):
                ucl = [kayit.get(f"oran_{onek}{k_ek}_{s}") for s in ("1", "x", "2")]
                if all(isinstance(o, float) for o in ucl):
                    marj = sum(1 / o for o in ucl)
                    if not (MARJ_MIN <= marj <= MARJ_MAX):
                        sorun("MARJ_SUPHELI", f"oran_{onek}{k_ek}: 1X2 toplam ima olasılığı {marj:.3f}")

        hukmen = bool(re.search(r"abandon|award|hükmen", kaynak_not, re.I))
        if hukmen:
            sorun("HUKMEN", f"Kaynak notu: {kaynak_not}. Skor sahada oluşmadı; modelde kullanılmamalı")
        kayit["hukmen"] = int(hukmen)
        kayit["kaynak_not"] = kaynak_not or None
        kayit["kaynak_dosya"] = yol.name
        kayit["kaynak_satir"] = satir_no
        kayit["sorunlar"] = ",".join(dict.fromkeys(sorun_kodlari)) or None
        sonuc.maclar.append(kayit)

    _tekrarlari_isle(sonuc)
    _hukmen_olasi_isle(sonuc)
    return sonuc


HUKMEN_SKORLARI = {(3, 0), (0, 3)}
HUKMEN_KAPSAM_ESIGI = 0.90


def _hukmen_olasi_isle(sonuc: SezonSonucu) -> None:
    """Oran kapsamı yüksek bir sezonda oranı ve istatistiği tamamen boş olan
    3-0 / 0-3 maçlar büyük olasılıkla hükmendir (ör. 2022-23 depremi sonrası
    çekilen takımların maçları). Satır silinmez, `hukmen=1` işaretlenir."""
    if not sonuc.maclar:
        return
    oran_sutunlari = list(S.ORAN_1X2) + list(S.ORAN_AU)
    ist_sutunlari = [c for c in S.ISTATISTIK if not c.endswith("_xg")]

    def oransiz(m: dict) -> bool:
        return all(m.get(c) is None for c in oran_sutunlari)

    kapsam = 1 - sum(oransiz(m) for m in sonuc.maclar) / len(sonuc.maclar)
    if kapsam < HUKMEN_KAPSAM_ESIGI:
        return
    for m in sonuc.maclar:
        if m["hukmen"] or (m["ms_ev_gol"], m["ms_dep_gol"]) not in HUKMEN_SKORLARI:
            continue
        if oransiz(m) and all(m.get(c) is None for c in ist_sutunlari) and m["iy_ev_gol"] is None:
            m["hukmen"] = 1
            m["sorunlar"] = ",".join(filter(None, [m["sorunlar"], "HUKMEN_OLASI"]))
            sonuc.sorunlar.append(Sorun(
                sonuc.sezon, m["kaynak_satir"], f"{m['ev_kaynak_ad']} - {m['dep_kaynak_ad']}", "HUKMEN_OLASI",
                f"Skor {m['ms_ev_gol']}-{m['ms_dep_gol']}, oran/istatistik/devre skoru yok "
                f"(sezon oran kapsamı %{100 * kapsam:.0f}); modelde kullanılmamalı", "işaretlendi"))


def _tekrarlari_isle(sonuc: SezonSonucu) -> None:
    """Aynı sezonda aynı ev-deplasman eşleşmesi birden fazlaysa işaretle.
    Tamamen aynı satırlar (kaynak satır no hariç) tek kayda indirilir."""
    gruplar: dict[tuple, list[dict]] = defaultdict(list)
    for m in sonuc.maclar:
        gruplar[(m["ev_id"], m["dep_id"])].append(m)
    silinecek: set[int] = set()
    for (ev, dep), liste in gruplar.items():
        if len(liste) < 2:
            continue
        ilk = liste[0]
        for m in liste[1:]:
            ayni = all(m[c] == ilk[c] for c in m if c not in ("kaynak_satir", "sorunlar"))
            etiket = f"{m['ev_kaynak_ad']} - {m['dep_kaynak_ad']}"
            if ayni:
                silinecek.add(id(m))
                sonuc.sorunlar.append(Sorun(sonuc.sezon, m["kaynak_satir"], etiket, "TEKRAR_AYNI",
                                            f"Satır {ilk['kaynak_satir']} ile birebir aynı", "satır alınmadı"))
            else:
                for x in (ilk, m):
                    x["sorunlar"] = ",".join(filter(None, [x["sorunlar"], "TEKRAR_ESLESME"]))
                sonuc.sorunlar.append(Sorun(sonuc.sezon, m["kaynak_satir"], etiket, "TEKRAR_ESLESME",
                                            f"Aynı ev-deplasman eşleşmesi satır {ilk['kaynak_satir']}'de de var "
                                            f"({ilk['tarih']} {ilk['ms_ev_gol']}-{ilk['ms_dep_gol']} / "
                                            f"{m['tarih']} {m['ms_ev_gol']}-{m['ms_dep_gol']})", "işaretlendi"))
    sonuc.maclar = [m for m in sonuc.maclar if id(m) not in silinecek]


def sezon_ozeti(s: SezonSonucu, guncel_yil: int) -> dict:
    df = pd.DataFrame(s.maclar)
    takimlar = sorted(set(df["ev_id"]) | set(df["dep_id"])) if len(df) else []
    n = len(takimlar)
    devam = int(s.sezon[:4]) >= guncel_yil
    beklenen = None if devam else n * (n - 1)

    def kapsam(sutun: str) -> float:
        return round(100 * df[sutun].notna().mean(), 1) if len(df) and sutun in df else 0.0

    ev_sayilari = Counter(df["ev_id"]) if len(df) else Counter()
    eksik_ev = {} if devam else {t: n - 1 - ev_sayilari.get(t, 0) for t in takimlar if ev_sayilari.get(t, 0) != n - 1}
    return {
        "sezon": s.sezon,
        "dosya": s.dosya,
        "durum": "devam ediyor" if devam else "tamamlandı",
        "satir_ham": s.satir_ham,
        "bos_satir": s.bos_satir,
        "mac": len(df),
        "takim_sayisi": n,
        "beklenen_mac": beklenen,
        "fark": None if beklenen is None else len(df) - beklenen,
        "ev_maci_eksik_takimlar": eksik_ev,
        "ilk_tarih": df["tarih"].min() if len(df) else None,
        "son_tarih": df["tarih"].max() if len(df) else None,
        "kapsam_yuzde": {
            "devre_skoru": kapsam("iy_ev_gol"),
            "sut_istatistigi": kapsam("ev_sut"),
            "korner": kapsam("ev_korner"),
            "kart": kapsam("ev_sari"),
            "saat": kapsam("saat_kaynak"),
            "oran_b365": kapsam("oran_b365_1"),
            "oran_pinnacle": kapsam("oran_ps_1"),
            "oran_ortalama": kapsam("oran_ort_1"),
            "kapanis_pinnacle": kapsam("oran_psk_1"),
            "kapanis_ortalama": kapsam("oran_ortk_1"),
            "au25_ortalama": kapsam("au25_ort_ust"),
        },
        "ortalama_kaynagi": sorted(df["ort_kaynak"].dropna().unique().tolist()) if len(df) else [],
        "kaynak_sutun_sayisi": len(s.kaynak_sutunlar),
        "fazla_bos_alanli_satir": s.fazla_bos_alan,
        "eksik_alanli_satir": s.eksik_alan,
    }


SUTUN_SIRASI = (
    ["mac_id", "lig", "sezon", "sezon_yili", "tarih", "saat_kaynak",
     "ev_id", "dep_id", "ev_takim", "dep_takim", "ev_kaynak_ad", "dep_kaynak_ad",
     "ms_ev_gol", "ms_dep_gol", "ms_sonuc", "iy_ev_gol", "iy_dep_gol", "iy_sonuc", "hakem"]
    + list(S.ISTATISTIK) + list(S.ORAN_1X2) + list(S.ORAN_AU)
    + ["ort_kaynak", "hukmen", "sorunlar", "kaynak_not", "kaynak_dosya", "kaynak_satir"]
)


def birlestir(ham_dizini: Path = HAM_DIZINI, db_yolu: Path | None = DB_YOLU,
              sozluk: TakimSozlugu | None = None, guncel_yil: int | None = None) -> tuple[pd.DataFrame, dict]:
    sozluk = sozluk or TakimSozlugu()
    guncel_yil = guncel_yil if guncel_yil is not None else guncel_sezon_yili()
    dosyalar = sorted(ham_dizini.glob(f"{LIG}_*.csv"), key=lambda p: sezon_from_dosya(p)[1])
    if not dosyalar:
        raise FileNotFoundError(f"{ham_dizini} içinde {LIG}_*.csv yok. Önce: python -m kupon.veri indir")

    tum_maclar: list[dict] = []
    tum_sorunlar: list[Sorun] = []
    ozetler: list[dict] = []
    kaynak_sutun_sayac: Counter = Counter()
    for yol in dosyalar:
        s = sezon_oku(yol, sozluk)
        tum_maclar.extend(s.maclar)
        tum_sorunlar.extend(s.sorunlar)
        ozetler.append(sezon_ozeti(s, guncel_yil))
        kaynak_sutun_sayac.update(s.kaynak_sutunlar)

    df = pd.DataFrame(tum_maclar)
    df["mac_id"] = df["lig"] + "-" + df["sezon"] + "-" + df["tarih"] + "-" + df["ev_id"] + "-" + df["dep_id"]
    df = df[SUTUN_SIRASI].sort_values(["tarih", "saat_kaynak", "ev_id"], na_position="first").reset_index(drop=True)
    if df["mac_id"].duplicated().any():
        raise ValueError("mac_id benzersiz değil: " + ", ".join(df.loc[df["mac_id"].duplicated(), "mac_id"]))

    for c in S.TAMSAYI_SUTUNLAR:
        df[c] = df[c].astype("Int64")

    kullanilan = S.kullanilan_kaynak_sutunlar()
    rapor = {
        "olusturulma": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "lig": LIG,
        "toplam_mac": int(len(df)),
        "sezon_sayisi": len(ozetler),
        "ilk_tarih": df["tarih"].min(),
        "son_tarih": df["tarih"].max(),
        "takim_sayisi": int(pd.concat([df["ev_id"], df["dep_id"]]).nunique()),
        "sezonlar": ozetler,
        "sorun_sayilari": dict(Counter(s.kod for s in tum_sorunlar).most_common()),
        "sorunlar": [s.__dict__ for s in tum_sorunlar],
        "sutun_doluluk_yuzde": {c: round(100 * df[c].notna().mean(), 1) for c in SUTUN_SIRASI},
        "kullanilmayan_kaynak_sutunlar": {c: n for c, n in sorted(kaynak_sutun_sayac.items()) if c not in kullanilan},
        "takimlar": _takim_ozeti(df),
    }

    if db_yolu is not None:
        yaz_sqlite(df, db_yolu)
    return df, rapor


def _takim_ozeti(df: pd.DataFrame) -> list[dict]:
    satirlar = []
    for taraf in ("ev", "dep"):
        satirlar.append(df[[f"{taraf}_id", f"{taraf}_takim", f"{taraf}_kaynak_ad", "sezon"]]
                        .set_axis(["takim_id", "standart_ad", "kaynak_ad", "sezon"], axis=1))
    t = pd.concat(satirlar)
    ozet = []
    for tid, g in t.groupby("takim_id"):
        ozet.append({
            "takim_id": tid,
            "adlar": sorted(g["standart_ad"].unique().tolist()),
            "kaynak_adlar": sorted(g["kaynak_ad"].unique().tolist()),
            "sezon_sayisi": int(g["sezon"].nunique()),
            "ilk_sezon": g["sezon"].min(),
            "son_sezon": g["sezon"].max(),
        })
    return ozet


def yaz_sqlite(df: pd.DataFrame, db_yolu: Path) -> None:
    """`maclar` tablosunu tek işlemde değiştirir; aynı dosyadaki diğer tablolara
    (ör. model çıktıları) dokunmaz. Yarıda kalırsa eski tablo yerinde kalır."""
    db_yolu.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_yolu)
    try:
        con.execute("DROP TABLE IF EXISTS maclar_yeni")
        df.to_sql("maclar_yeni", con, index=False)
        con.execute("BEGIN")
        con.execute("DROP TABLE IF EXISTS maclar")
        con.execute("ALTER TABLE maclar_yeni RENAME TO maclar")
        con.execute("CREATE UNIQUE INDEX ix_maclar_id ON maclar(mac_id)")
        con.execute("CREATE INDEX ix_maclar_tarih ON maclar(tarih)")
        con.execute("CREATE INDEX ix_maclar_takim ON maclar(ev_id, dep_id)")
        con.execute("COMMIT")
    except Exception:
        if con.in_transaction:
            con.execute("ROLLBACK")
        raise
    finally:
        con.close()
