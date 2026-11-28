"""Kupon önerisi ve kendi oranlarınla hesap.

python -m kupon.oneri oner --kupon 3 --mac 3 [--bas 2026-11-29] [--bit 2026-12-01] [--model-yok]
python -m kupon.oneri oranlarim K1 1,85 2,10 1,70
python -m kupon.oneri oranlarim --dosya oranlarim.json      # {"K1": ["1,85", "2,10", "1,70"]}

Öneri son çekilen oranlarla yapılır (önce: python -m kupon.guncel cek).
Çıktılar: data/export/kuponlar.json, data/export/oranlarim.json
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

from kupon import kopru
from kupon.guncel import depo as gdepo
from kupon.guncel.piyasa_gorunumu import maclar
from kupon.guncel.takim_eslestir import ApiTakimEslestirici
from kupon.model.veri import maclari_yukle
from kupon.oneri import depo, motor
from kupon.oneri.json_kaynak import json_maclari
from kupon.oneri.oranlarim import hesapla


def yz(x: float | None, isaret: bool = False) -> str:
    if x is None:
        return "—"
    s = f"{100 * x:.1f}".replace(".", ",") + "%"
    return ("+" + s) if isaret and x > 0 else s


def o2(x: float) -> str:
    return f"{x:.2f}".replace(".", ",")


def oner(a) -> int:
    bugun = dt.datetime.now(motor.ISTANBUL).date()
    bas = dt.date.fromisoformat(a.bas) if a.bas else bugun
    bit = dt.date.fromisoformat(a.bit) if a.bit else bas + dt.timedelta(days=3)
    if a.kaynak == "json":
        # SQLite yok (Mac): girdi "veri" dalından gelen mac_detaylari.json; model bilgisi orada hazır.
        ms, baglam, _ = json_maclari()
        if a.model_yok:
            baglam = None
    else:
        df = maclari_yukle()
        ms = maclar(gdepo.son_oranlar(gdepo.baglan()), ApiTakimEslestirici.veritabanindan(df))
        baglam = None
        if not a.model_yok:
            from kupon.model.tahmin import ModelBaglami
            baglam = ModelBaglami(dt.date.today(), df=df)
    sonuc = motor.oner(ms, a.kupon, a.mac, bas, bit, baglam)
    set_id = depo.kaydet(sonuc) if a.kaynak == "sqlite" else depo.yeni_set_id()
    yol = kopru.zarf_yaz("kuponlar", sonuc["kuponlar"],
                         {"set_id": set_id, "istek": sonuc["istek"], "aday_mac_sayisi": sonuc["aday_mac_sayisi"],
                          "kurallar": sonuc["kurallar"], "notlar": sonuc["notlar"], "kaynak": a.kaynak})
    print(f"{bas:%d.%m.%Y} – {bit:%d.%m.%Y}: {sonuc['aday_mac_sayisi']} aday maç · set {set_id}\n")
    for k in sonuc["kuponlar"]:
        print(f"{k['kupon_id']} · {k['profil_adi']}")
        for s in k["secimler"]:
            zaman = dt.datetime.fromisoformat(s["baslangic_tr"])
            model = s["model_ikincil"]
            m = f"  model(ikincil) DC {yz(model['dixon_coles'])}" if model else ""
            print(f"  {zaman:%d.%m %H:%M} {s['lig_kisa']} {s['ev']} – {s['deplasman']}: {s['secim_adi']} "
                  f"· olasılık {yz(s['olasilik'])} · oran {o2(s['oran'])} ({s['bahisci']}, marj {yz(s['bahisci_marji'])}){m}")
            for u in s["uyarilar"]:
                print(f"      · {u}")
        if k["secimler"]:
            print(f"  Birleşik olasılık {yz(k['birlesik_olasilik'])} · kaybetme olasılığı {yz(k['kaybetme_olasiligi'])} · "
                  f"birleşik oran {o2(k['birlesik_oran'])} · beklenen getiri {yz(k['beklenen_getiri'], True)} · "
                  f"risk: {k['risk_seviyesi']}")
        for u in k["uyarilar"]:
            print(f"  ! {u}")
        print()
    for n in sonuc["notlar"]:
        print(f"Not: {n}")
    print(f"\nJSON: {yol}")
    return 0


def oranlarim(a) -> int:
    set_id, kuponlar = depo.set_oku(a.set)
    if a.dosya:
        girdi = json.loads(Path(a.dosya).read_text(encoding="utf-8"))
    else:
        if not a.kupon or not a.oranlar:
            print("Kullanım: python -m kupon.oneri oranlarim K1 1,85 2,10 1,70", file=sys.stderr)
            return 2
        girdi = {a.kupon.upper(): a.oranlar}
    sonuclar = []
    for kid, oranlar in girdi.items():
        if kid not in kuponlar:
            print(f"{kid} bu sette yok (set {set_id}: {', '.join(sorted(kuponlar))})", file=sys.stderr)
            return 2
        try:
            r = hesapla(kuponlar[kid], oranlar)
        except ValueError as e:
            print(f"Hata: {e}", file=sys.stderr)
            return 2
        sonuclar.append(r)
        print(f"{kid} · {r['profil_adi']} (set {set_id})")
        for b in r["bacaklar"]:
            marj = f" · sitenin marjı {yz(b['sitenin_marji'])}" if b["sitenin_marji"] is not None else ""
            print(f"  {b['mac']}: {b['secim_adi']} · senin oranın {o2(b['senin_oranin'])} "
                  f"(adil {o2(b['adil_oran'])}, referans {o2(b['referans_oran'])} {b['referans_bahisci']}) "
                  f"· beklenen getiri {yz(b['beklenen_getiri'], True)}{marj}")
        print(f"  Birleşik oran: senin {o2(r['senin_birlesik_oranin'])} · referans {o2(r['referans_birlesik_oran'])} "
              f"· adil {o2(r['adil_birlesik_oran'])}")
        print(f"  Birleşik olasılık {yz(r['birlesik_olasilik'])} · beklenen getiri {yz(r['beklenen_getiri'], True)} "
              f"(referansla {yz(r['referans_beklenen_getiri'], True)}) · marj kaybı {yz(r['marj_kaybi'])}, "
              f"bunun {f'{100 * r['referansa_gore_ek_kayip']:.1f}'.replace('.', ',')} puanı referansa göre fazladan\n")
    yol = kopru.zarf_yaz("oranlarim", sonuclar, {"set_id": set_id})
    print(f"JSON: {yol}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m kupon.oneri")
    alt = p.add_subparsers(dest="komut", required=True)
    o = alt.add_parser("oner")
    o.add_argument("--kupon", type=int, default=3)
    o.add_argument("--mac", type=int, default=3)
    o.add_argument("--bas")
    o.add_argument("--bit")
    o.add_argument("--model-yok", action="store_true", help="ikincil model bilgisini hesaplama")
    o.add_argument("--kaynak", choices=["sqlite", "json"], default="sqlite",
                   help="sqlite: data/kupon.sqlite (Actions); json: data/export/mac_detaylari.json (SQLite gerekmez)")
    r = alt.add_parser("oranlarim")
    r.add_argument("kupon", nargs="?")
    r.add_argument("oranlar", nargs="*")
    r.add_argument("--dosya")
    r.add_argument("--set")
    a = p.parse_args(argv)
    return oner(a) if a.komut == "oner" else oranlarim(a)


if __name__ == "__main__":
    raise SystemExit(main())
