"""Kupon motorunu SQLite olmadan çalıştırmak için JSON kaynağı.

GitHub Actions her gün `mac_detaylari.json` üretip "veri" dalına koyar. Mac'te
SQLite yoktur; kupon oluşturma formu motoru bu dosyadan besler:
- piyasa verisi (referans bahisçi, Shin olasılıkları, oranlar, marjlar),
- önceden hesaplanmış ikincil model bilgisi (Dixon-Coles / Elo + uyarıları).
Hesap yine Python'da (kupon motoru) yapılır; yalnızca girdinin kaynağı değişir.
"""

from __future__ import annotations

import json
from pathlib import Path

from kupon import kopru
from kupon.ayarlar import EXPORT_DIZINI

MAC_DETAYLARI = EXPORT_DIZINI / "mac_detaylari.json"


class JsonBaglam:
    """`ModelBaglami.tahmin` ile aynı biçimde, önceden hesaplanmış model bilgisini döndürür."""

    def __init__(self, detaylar: list[dict]):
        self._model = {(d["ev_id"], d["dep_id"]): d["model_ikincil"] for d in detaylar
                       if d.get("model_ikincil") and d.get("ev_id") and d.get("dep_id")}

    def tahmin(self, ev_id: str, dep_id: str, tarih=None) -> dict | None:
        m = self._model.get((ev_id, dep_id))
        if m is None:
            return None
        dc, elo = m["dixon_coles"], m["elo"]
        return {
            "dixon_coles": {"1": dc["1"], "X": dc["X"], "2": dc["2"], "ust_2_5": dc["UST"], "alt_2_5": dc["ALT"],
                            "beklenen_gol_ev": dc["beklenen_gol_ev"], "beklenen_gol_dep": dc["beklenen_gol_dep"]},
            "elo": dict(elo),
            "uyarilar": list(m.get("uyarilar", [])),
        }


def json_maclari(yol: Path = MAC_DETAYLARI) -> tuple[list[dict], JsonBaglam, dict]:
    """mac_detaylari.json → (motorun beklediği maç listesi, model bağlamı, zarf üst bilgisi)."""
    if not yol.exists():
        raise FileNotFoundError(f"{yol} yok. Önce veriyi indir (./kupon.sh) ya da: python -m kupon.arayuz")
    zarf = json.loads(yol.read_text(encoding="utf-8"))
    if zarf.get("sema") != kopru.SEMA_SURUMU:
        raise ValueError(f"{yol.name} şema sürümü {zarf.get('sema')}, beklenen {kopru.SEMA_SURUMU}")
    detaylar = zarf["veri"]
    eksik = [d["olay_id"] for d in detaylar if "baslangic_utc" not in d or "ev_kaynak_ad" not in d]
    if eksik:
        raise ValueError(f"{yol.name} eski biçimde (baslangic_utc yok); veriyi yeniden üret")
    maclar = [{
        "olay_id": d["olay_id"], "kaynak": d["oran_kaynagi"], "lig": d["lig"],
        "baslangic_utc": d["baslangic_utc"], "ev_ad": d["ev_kaynak_ad"], "dep_ad": d["dep_kaynak_ad"],
        "ev_id": d["ev_id"], "dep_id": d["dep_id"], "cekim_zamani_utc": d["oran_cekim_zamani_utc"],
        "ev_gosterim": d["ev"], "dep_gosterim": d["dep"], "pazarlar": d["pazarlar"],
    } for d in detaylar]
    return maclar, JsonBaglam(detaylar), zarf.get("ust_bilgi", {})
