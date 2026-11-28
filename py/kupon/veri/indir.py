"""football-data.co.uk'tan Süper Lig (T1) sezon CSV'lerini indirir.

Her sezon `data/ham/T1_{kod}.csv` olarak saklanır; her denemenin sonucu
(`data/ham/indirme_kaydi.json`) kaydedilir. Bulunamayan sezon hata sayılmaz,
kayda düşülür.
"""

from __future__ import annotations

import datetime as dt
import json
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass

from kupon.ayarlar import HAM_DIZINI

TABAN_URL = "https://www.football-data.co.uk/mmz4281/{kod}/{lig}.csv"
ILK_SEZON = 1994  # 1994/95
KULLANICI_AJANI = "kupon-veri/0.1 (+football-data.co.uk notes.txt kosullari)"


def sezon_kodu(baslangic_yili: int) -> str:
    """1994 -> '9495', 2026 -> '2627'."""
    return f"{baslangic_yili % 100:02d}{(baslangic_yili + 1) % 100:02d}"


def sezon_adi(baslangic_yili: int) -> str:
    """1994 -> '1994-95'."""
    return f"{baslangic_yili}-{(baslangic_yili + 1) % 100:02d}"


def guncel_sezon_yili(bugun: dt.date | None = None) -> int:
    """Temmuz ve sonrası yeni sezon sayılır."""
    bugun = bugun or dt.date.today()
    return bugun.year if bugun.month >= 7 else bugun.year - 1


def sezon_yillari(bugun: dt.date | None = None) -> list[int]:
    return list(range(ILK_SEZON, guncel_sezon_yili(bugun) + 1))


@dataclass
class IndirmeSonucu:
    sezon: str
    kod: str
    url: str
    durum: str  # "indirildi" | "onbellekte" | "bulunamadi" | "hata"
    http: int | None
    bayt: int
    not_: str = ""


def _getir(url: str, deneme: int = 3) -> tuple[int, bytes]:
    istek = urllib.request.Request(url, headers={"User-Agent": KULLANICI_AJANI})
    son_hata: Exception | None = None
    for i in range(deneme):
        try:
            with urllib.request.urlopen(istek, timeout=60) as yanit:
                return yanit.status, yanit.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return 404, b""
            son_hata = e
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            son_hata = e
        time.sleep(2 * (i + 1))
    raise RuntimeError(f"{url} indirilemedi: {son_hata}")


def indir(lig: str = "T1", yenile_son: int = 1, bekleme: float = 0.5) -> list[IndirmeSonucu]:
    """Tüm sezonları indirir.

    yenile_son: önbellekte olsa bile yeniden indirilecek son N sezon
    (devam eden sezon her çalıştırmada güncellenir).
    """
    HAM_DIZINI.mkdir(parents=True, exist_ok=True)
    yillar = sezon_yillari()
    yenilenecek = set(yillar[-yenile_son:]) if yenile_son > 0 else set()
    sonuclar: list[IndirmeSonucu] = []
    for yil in yillar:
        kod = sezon_kodu(yil)
        url = TABAN_URL.format(kod=kod, lig=lig)
        hedef = HAM_DIZINI / f"{lig}_{kod}.csv"
        if hedef.exists() and hedef.stat().st_size > 0 and yil not in yenilenecek:
            sonuclar.append(IndirmeSonucu(sezon_adi(yil), kod, url, "onbellekte", None, hedef.stat().st_size))
            continue
        try:
            http, govde = _getir(url)
        except RuntimeError as e:
            sonuclar.append(IndirmeSonucu(sezon_adi(yil), kod, url, "hata", None, 0, str(e)))
            continue
        if http == 404 or not govde.strip():
            sonuclar.append(IndirmeSonucu(sezon_adi(yil), kod, url, "bulunamadi", http, 0))
        else:
            hedef.write_bytes(govde)
            sonuclar.append(IndirmeSonucu(sezon_adi(yil), kod, url, "indirildi", http, len(govde)))
        time.sleep(bekleme)

    kayit = {
        "zaman": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "lig": lig,
        "sonuclar": [{**asdict(s), "not": s.not_} for s in sonuclar],
    }
    for s in kayit["sonuclar"]:
        s.pop("not_", None)
    (HAM_DIZINI / "indirme_kaydi.json").write_text(json.dumps(kayit, ensure_ascii=False, indent=2), encoding="utf-8")
    return sonuclar
