"""Güncel maçlar ve oranlar.

python -m kupon.guncel cek [--lig super_lig|sampiyonlar_ligi|hepsi] [--bolge eu] [--pazar h2h,totals]
python -m kupon.guncel yedek          # Süper Lig: football-data.co.uk fixtures.csv (kredisiz)
python -m kupon.guncel kredi          # bu ayki The Odds API kredi kullanımı
python -m kupon.guncel maclar         # son oranlardan maç listesi → data/export/guncel_maclar.json
"""

from __future__ import annotations

import argparse
import sys

from kupon import kopru
from kupon.guncel import depo, fixtures
from kupon.guncel.oddsapi import LIGLER, AnahtarYok, ApiHatasi, KrediSiniri, OddsApi, aylik_sinir, tahmini_maliyet
from kupon.guncel.piyasa_gorunumu import maclar
from kupon.guncel.takim_eslestir import ApiTakimEslestirici
from kupon.model.veri import maclari_yukle


def maclari_yaz() -> list[dict]:
    ms = maclar(depo.son_oranlar(depo.baglan()), ApiTakimEslestirici.veritabanindan(maclari_yukle()))
    kopru.zarf_yaz("guncel_maclar", ms, {"aciklama": "Son çekilen oranlar; olasılıklar Shin ile marjsız"})
    return ms


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m kupon.guncel")
    alt = p.add_subparsers(dest="komut", required=True)
    c = alt.add_parser("cek")
    c.add_argument("--lig", default="hepsi", choices=[*LIGLER, "hepsi"])
    c.add_argument("--bolge", default="eu")
    c.add_argument("--pazar", default="h2h,totals")
    alt.add_parser("yedek")
    alt.add_parser("kredi")
    alt.add_parser("maclar")
    a = p.parse_args(argv)

    if a.komut == "kredi":
        con = depo.baglan()
        print(f"Bu ay harcanan: {depo.bu_ay_kullanilan(con)} / {aylik_sinir()} kredi")
        for r in con.execute("SELECT zaman_utc, uc_nokta, http, maliyet, kalan FROM oran_cekimleri "
                             "WHERE kaynak='oddsapi' ORDER BY zaman_utc DESC LIMIT 10"):
            print("  ", *r)
        return 0
    if a.komut == "yedek":
        s, u = fixtures.cek()
        print(f"fixtures.csv: {len({x['olay_id'] for x in s})} Süper Lig maçı, {len(s)} oran")
        for x in u:
            print("  uyarı:", x)
    if a.komut == "cek":
        api = OddsApi(eslestirici=ApiTakimEslestirici.veritabanindan(maclari_yukle()))
        try:
            # Ücretsiz çağrı: API'nin kendi kredi sayacını deftere yazar. Böylece bütçe kontrolü,
            # bu klasörün yerel defteri eksik olsa bile (yeni klon, başka makine) doğru sayar.
            api.sporlar()
        except (AnahtarYok, ApiHatasi) as e:
            print(f"Kredi sayacı okunamadı: {e}", file=sys.stderr)
        ligler = list(LIGLER) if a.lig == "hepsi" else [a.lig]
        print(f"Tahmini maliyet: {len(ligler) * tahmini_maliyet(a.pazar, a.bolge)} kredi "
              f"(bu ay {depo.bu_ay_kullanilan(api.con)} / {aylik_sinir()} harcandı)")
        for lig in ligler:
            try:
                s, cekim = api.oranlar(lig, a.bolge, a.pazar)
            except (AnahtarYok, KrediSiniri, ApiHatasi) as e:
                print(f"{lig}: {e}", file=sys.stderr)
                if lig == "super_lig":
                    print("Süper Lig için yedek kaynak deneniyor (fixtures.csv)…", file=sys.stderr)
                    s, _ = fixtures.cek()
                    print(f"  yedek: {len({x['olay_id'] for x in s})} maç")
                continue
            print(f"{lig}: {cekim['olay_sayisi']} maç, {len(s)} oran, maliyet {cekim['maliyet']}, kalan {cekim['kalan']}")
    if a.komut in ("cek", "yedek", "maclar"):
        ms = maclari_yaz()
        print(f"guncel_maclar.json: {len(ms)} yaklaşan maç")
        from kupon import arayuz
        print(f"mac_detaylari.json → {arayuz.yaz()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
