"""Piyasanın marjsız (Shin) olasılıkları.

Oran kaynağı her pazar için sırayla: Pinnacle → Bet365 → piyasa ortalaması.
Kullanılan sütunlar maç öncesi (kapanış olmayan) oranlardır: bahis anında
gerçekten alınabilecek fiyat budur. Hangi kaynağın kullanıldığı her maç için
kaydedilir.
"""

from __future__ import annotations

import math

import penaltyblog as pb

KAYNAK_SIRASI = ("ps", "b365", "ort")
KAYNAK_ADI = {"ps": "Pinnacle", "b365": "Bet365", "ort": "Piyasa ortalaması"}


def _gecerli(o) -> bool:
    return o is not None and not (isinstance(o, float) and math.isnan(o)) and o > 1.0


def shin(oranlar: list[float]) -> tuple[list[float], float]:
    """Shin yöntemiyle marjsız olasılıklar ve marj (toplam ima − 1)."""
    r = pb.implied.calculate_implied(list(oranlar), method="shin")
    p = [float(x) for x in r.probabilities]
    s = sum(p)
    return [x / s for x in p], float(r.margin)


def piyasa_1x2(mac: dict) -> dict:
    for k in KAYNAK_SIRASI:
        o = [mac.get(f"oran_{k}_1"), mac.get(f"oran_{k}_x"), mac.get(f"oran_{k}_2")]
        if all(_gecerli(x) for x in o):
            p, marj = shin(o)
            return {"piyasa_kaynak_1x2": k, "oran_1": o[0], "oran_x": o[1], "oran_2": o[2],
                    "piyasa_1": p[0], "piyasa_x": p[1], "piyasa_2": p[2], "marj_1x2": marj}
    return {"piyasa_kaynak_1x2": None, "oran_1": None, "oran_x": None, "oran_2": None,
            "piyasa_1": None, "piyasa_x": None, "piyasa_2": None, "marj_1x2": None}


def piyasa_au25(mac: dict) -> dict:
    for k in KAYNAK_SIRASI:
        o = [mac.get(f"au25_{k}_ust"), mac.get(f"au25_{k}_alt")]
        if all(_gecerli(x) for x in o):
            p, marj = shin(o)
            return {"piyasa_kaynak_au": k, "oran_ust": o[0], "oran_alt": o[1],
                    "piyasa_ust": p[0], "piyasa_alt": p[1], "marj_au": marj}
    return {"piyasa_kaynak_au": None, "oran_ust": None, "oran_alt": None,
            "piyasa_ust": None, "piyasa_alt": None, "marj_au": None}


def piyasa(mac: dict) -> dict:
    return {**piyasa_1x2(mac), **piyasa_au25(mac)}
