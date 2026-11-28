"""Kullanıcının kendi sitesinden (ör. Misli) girdiği oranlarla kupon hesabı.

Sadece hesap: oranlar elle girilir, hiçbir siteden otomatik çekilmez.

Giriş, kupondaki seçim sırasıyla birer oran:
    python -m kupon.oneri oranlarim K1 1,85 2,10 1,70
Ondalık virgül ya da nokta olur. Bir seçim için sitenin o pazardaki TÜM
oranları "/" ile yazılırsa (1X2 için 1/X/2, alt/üst için üst/alt sırası),
sitenin o pazardaki marjı da hesaplanır:
    python -m kupon.oneri oranlarim K1 1,85/3,40/4,10 2,10 1,70
JSON dosyası: {"K1": ["1,85", "2,10", "1,70"], "K2": [...]}
"""

from __future__ import annotations

import math

PAZAR_SIRASI = {"1x2": ("1", "X", "2"), "au": ("UST", "ALT")}


def oran_coz(metin: str | float) -> float:
    if isinstance(metin, (int, float)):
        x = float(metin)
    else:
        x = float(str(metin).strip().replace(",", "."))
    if not x > 1.0:
        raise ValueError(f"Oran 1'den büyük olmalı: {metin}")
    return x


def bacak_coz(girdi: str | float, pazar: str, secim: str) -> tuple[float, float | None]:
    """Dönüş: (seçimin oranı, sitenin o pazardaki marjı ya da None)."""
    if isinstance(girdi, str) and "/" in girdi:
        parcalar = [oran_coz(x) for x in girdi.split("/")]
        sira = PAZAR_SIRASI[pazar]
        if len(parcalar) != len(sira):
            raise ValueError(f"{pazar} için {len(sira)} oran gerekir ({'/'.join(sira)}), {len(parcalar)} verildi: {girdi}")
        return parcalar[sira.index(secim)], sum(1 / x for x in parcalar) - 1
    return oran_coz(girdi), None


def hesapla(kupon: dict, girdiler: list) -> dict:
    secimler = kupon["secimler"]
    if len(girdiler) != len(secimler):
        raise ValueError(f"{kupon['kupon_id']} kuponunda {len(secimler)} seçim var, {len(girdiler)} oran girildi")
    bacaklar = []
    for s, g in zip(secimler, girdiler):
        oran, site_marji = bacak_coz(g, s["pazar"], s["secim"])
        p = s["olasilik"]
        bacaklar.append({
            "mac": f"{s['ev']} – {s['deplasman']}", "secim_adi": s["secim_adi"],
            "piyasa_olasiligi": p, "adil_oran": round(1 / p, 3),
            "senin_oranin": oran, "senin_oraninin_ima_ettigi": round(1 / oran, 4),
            "referans_oran": s["oran"], "referans_bahisci": s["bahisci"],
            "referansa_gore_oran_farki": round(oran / s["oran"] - 1, 4),
            "beklenen_getiri": round(p * oran - 1, 4),
            "sitenin_marji": round(site_marji, 4) if site_marji is not None else None,
        })
    p = math.prod(b["piyasa_olasiligi"] for b in bacaklar)
    o = math.prod(b["senin_oranin"] for b in bacaklar)
    o_ref = math.prod(b["referans_oran"] for b in bacaklar)
    return {
        "kupon_id": kupon["kupon_id"], "profil_adi": kupon["profil_adi"],
        "bacaklar": bacaklar,
        "birlesik_olasilik": round(p, 5),
        "adil_birlesik_oran": round(1 / p, 3),
        "senin_birlesik_oranin": round(o, 3),
        "referans_birlesik_oran": round(o_ref, 3),
        "beklenen_getiri": round(p * o - 1, 5),
        "referans_beklenen_getiri": round(p * o_ref - 1, 5),
        # Adil orana göre eksik kalan pay: 100 birimlik kuponda beklenen kayıp (birim)
        "marj_kaybi": round(1 - p * o, 5),
        "referansa_gore_birlesik_oran_farki": round(o / o_ref - 1, 4),
        # Aynı kuponu referans bahisçide oynamaya göre fazladan beklenen kayıp (puan)
        "referansa_gore_ek_kayip": round((p * o_ref - 1) - (p * o - 1), 5),
        "notlar": ["Piyasa olasılığı referans bahisçinin oranlarından Shin yöntemiyle hesaplandı; bağımsızlık varsayıldı.",
                   "Beklenen getiri negatifse, bu oranlarla uzun vadede birim başına o kadar kayıp beklenir."],
    }
