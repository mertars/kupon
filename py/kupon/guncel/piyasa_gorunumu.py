"""Son çekilen oranlardan maç başına piyasa görünümü.

Ana olasılık = piyasanın marjsız (Shin) olasılığı. Referans bahisçi sırası:
Pinnacle → Bet365 → bahisçi ortalaması (kaynaktaki `Avg` ya da gelen
bahisçilerin ortalaması). Hangi bahisçinin kullanıldığı her pazar için yazılır.
"""

from __future__ import annotations

import pandas as pd

from kupon.model.piyasa import shin

REFERANS_SIRASI = ("pinnacle", "bet365", "ort")
HARIC = {"max"}  # "piyasa en yüksek" gerçek bir bahisçi değil; yalnızca bilgi
SECIMLER = {"1x2": ("1", "X", "2"), "au": ("UST", "ALT")}
KAYNAK_ONCELIGI = {"oddsapi": 0, "fd_fixtures": 1}


def _pazar_gorunumu(g: pd.DataFrame, pazar: str) -> dict | None:
    secimler = SECIMLER[pazar]
    tam: dict[str, dict[str, float]] = {}
    adlar: dict[str, str] = {}
    guncelleme: dict[str, str | None] = {}
    for b, bg in g.groupby("bahisci"):
        o = dict(zip(bg["secim"], bg["oran"]))
        if all(s in o for s in secimler):
            tam[b] = {s: float(o[s]) for s in secimler}
            adlar[b] = bg["bahisci_adi"].iloc[0] or b
            guncelleme[b] = bg["bahisci_guncelleme"].iloc[0]
    gercek = {b: o for b, o in tam.items() if b not in HARIC | {"ort"}}
    if "ort" not in tam and gercek:
        tam["ort"] = {s: sum(o[s] for o in gercek.values()) / len(gercek) for s in secimler}
        adlar["ort"] = f"Ortalama ({len(gercek)} bahisçi)"
        guncelleme["ort"] = None
    ref = next((b for b in REFERANS_SIRASI if b in tam), None)
    if ref is None:
        return None
    p, marj = shin([tam[ref][s] for s in secimler])
    marjlar = {b: sum(1 / x for x in o.values()) - 1 for b, o in gercek.items()}
    secenekler = {}
    for i, s in enumerate(secimler):
        en_iyi_b = max(gercek, key=lambda b: gercek[b][s]) if gercek else ref
        secenekler[s] = {
            "olasilik": p[i], "oran": tam[ref][s],
            "en_iyi_oran": (gercek[en_iyi_b][s] if gercek else tam[ref][s]),
            "en_iyi_bahisci": adlar.get(en_iyi_b, en_iyi_b),
        }
    return {
        "referans": ref, "referans_adi": adlar[ref], "referans_guncelleme": guncelleme.get(ref),
        "marj": marj, "bahisci_sayisi": len(gercek),
        "bahisci_marjlari": {adlar[b]: m for b, m in sorted(marjlar.items(), key=lambda x: x[1])},
        "bahisciler": [{"bahisci": b, "ad": adlar[b], "oranlar": gercek[b], "marj": marjlar[b],
                        "guncelleme": guncelleme.get(b)} for b in sorted(gercek, key=lambda b: marjlar[b])],
        "secenekler": secenekler,
    }


def maclar(oranlar: pd.DataFrame, eslestirici=None) -> list[dict]:
    """oran_kayitlari (son çekim) -> maç listesi. Aynı maç iki kaynaktan geldiyse
    öncelikli kaynak (The Odds API) tutulur. `eslestirici` verilirse The Odds API
    adları yeniden çözülür (takma ad dosyası sonradan güncellenmiş olabilir)."""
    if eslestirici is not None and len(oranlar):
        oranlar = oranlar.copy()
        m = oranlar["kaynak"] == "oddsapi"  # ŞL'deki Türk takımları da eşleşsin (bağımlı maç uyarısı için)
        oranlar.loc[m, "ev_id"] = oranlar.loc[m, "ev_ad"].map(eslestirici.bul)
        oranlar.loc[m, "dep_id"] = oranlar.loc[m, "dep_ad"].map(eslestirici.bul)
    sonuc = []
    for (kaynak, olay), g in oranlar.groupby(["kaynak", "olay_id"]):
        ilk = g.iloc[0]
        m = {
            "olay_id": olay, "kaynak": kaynak, "lig": ilk["lig"],
            "baslangic_utc": pd.Timestamp(ilk["baslangic_utc"]).tz_convert("UTC").isoformat(),
            "ev_ad": ilk["ev_ad"], "dep_ad": ilk["dep_ad"],
            "ev_id": ilk["ev_id"] if pd.notna(ilk["ev_id"]) else None,
            "dep_id": ilk["dep_id"] if pd.notna(ilk["dep_id"]) else None,
            "cekim_zamani_utc": g["cekim_zamani_utc"].max(),
            "ev_gosterim": ilk["ev_ad"], "dep_gosterim": ilk["dep_ad"],
            "pazarlar": {},
        }
        for pazar in SECIMLER:
            gp = g[g["pazar"] == pazar]
            if len(gp):
                v = _pazar_gorunumu(gp, pazar)
                if v:
                    m["pazarlar"][pazar] = v
        if eslestirici is not None:
            m["ev_gosterim"] = eslestirici.gosterim(m["ev_id"], m["ev_ad"])
            m["dep_gosterim"] = eslestirici.gosterim(m["dep_id"], m["dep_ad"])
        if m["pazarlar"]:
            sonuc.append(m)

    # aynı maç iki kaynakta: takım kimliği + gün ile eşle, öncelikli kaynağı tut
    sonuc.sort(key=lambda m: KAYNAK_ONCELIGI.get(m["kaynak"], 9))
    gorulen, tekil = set(), []
    for m in sonuc:
        anahtar = (m["ev_id"], m["dep_id"], m["baslangic_utc"][:10]) if m["ev_id"] and m["dep_id"] else (m["olay_id"],)
        if anahtar in gorulen:
            continue
        gorulen.add(anahtar)
        tekil.append(m)
    return sorted(tekil, key=lambda m: (m["baslangic_utc"], m["ev_ad"]))
