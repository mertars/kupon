"""Güncel oran çekimlerinin SQLite kaydı.

Her çekim (API çağrısı ya da fixtures.csv indirmesi) tarih damgasıyla
`oran_cekimleri` tablosuna, içindeki her oran `oran_kayitlari` tablosuna
yazılır. Hiçbir şey üzerine yazılmaz: aynı maçın farklı zamanlardaki oranları
yan yana durur (ileride kapanış oranıyla kıyas için).

`oran_cekimleri` aynı zamanda The Odds API kredi defteridir.
"""

from __future__ import annotations

import datetime as dt
import sqlite3
from pathlib import Path

import pandas as pd

from kupon.ayarlar import DB_YOLU

SEMA = """
CREATE TABLE IF NOT EXISTS oran_cekimleri (
    cekim_id     TEXT PRIMARY KEY,
    zaman_utc    TEXT NOT NULL,
    kaynak       TEXT NOT NULL,      -- 'oddsapi' | 'fd_fixtures'
    lig          TEXT,               -- 'super_lig' | 'sampiyonlar_ligi' | NULL
    uc_nokta     TEXT NOT NULL,
    parametreler TEXT,
    http         INTEGER,
    maliyet      INTEGER,            -- x-requests-last (kredi)
    kalan        INTEGER,            -- x-requests-remaining
    kullanilan   INTEGER,            -- x-requests-used (ay başından beri)
    olay_sayisi  INTEGER,
    hata         TEXT,
    ham          TEXT                -- yanıtın ham hali (JSON ya da CSV satırları)
);
CREATE TABLE IF NOT EXISTS oran_kayitlari (
    cekim_id            TEXT NOT NULL,
    cekim_zamani_utc    TEXT NOT NULL,
    kaynak              TEXT NOT NULL,
    lig                 TEXT NOT NULL,
    olay_id             TEXT NOT NULL,
    baslangic_utc       TEXT NOT NULL,
    ev_ad               TEXT NOT NULL,
    dep_ad              TEXT NOT NULL,
    ev_id               TEXT,
    dep_id              TEXT,
    bahisci             TEXT NOT NULL,
    bahisci_adi         TEXT,
    bahisci_guncelleme  TEXT,
    pazar               TEXT NOT NULL,  -- '1x2' | 'au'
    secim               TEXT NOT NULL,  -- '1' | 'X' | '2' | 'UST' | 'ALT'
    cizgi               REAL,           -- alt/üst için 2.5
    oran                REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_oran_olay ON oran_kayitlari(olay_id, cekim_zamani_utc);
CREATE INDEX IF NOT EXISTS ix_cekim_zaman ON oran_cekimleri(kaynak, zaman_utc);
"""


def baglan(db_yolu: Path = DB_YOLU) -> sqlite3.Connection:
    db_yolu.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_yolu)
    con.executescript(SEMA)
    return con


def simdi_utc() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0)


def cekim_kaydet(con: sqlite3.Connection, cekim: dict, oranlar: list[dict]) -> None:
    """Bir çekimi ve oranlarını tek işlemde yazar."""
    with con:
        con.execute(
            "INSERT INTO oran_cekimleri VALUES (:cekim_id, :zaman_utc, :kaynak, :lig, :uc_nokta, :parametreler, "
            ":http, :maliyet, :kalan, :kullanilan, :olay_sayisi, :hata, :ham)",
            {k: cekim.get(k) for k in ("cekim_id", "zaman_utc", "kaynak", "lig", "uc_nokta", "parametreler", "http",
                                       "maliyet", "kalan", "kullanilan", "olay_sayisi", "hata", "ham")},
        )
        if oranlar:
            con.executemany(
                "INSERT INTO oran_kayitlari VALUES (:cekim_id, :cekim_zamani_utc, :kaynak, :lig, :olay_id, "
                ":baslangic_utc, :ev_ad, :dep_ad, :ev_id, :dep_id, :bahisci, :bahisci_adi, :bahisci_guncelleme, "
                ":pazar, :secim, :cizgi, :oran)",
                oranlar,
            )


def bu_ay_kullanilan(con: sqlite3.Connection, simdi: dt.datetime | None = None) -> int:
    """The Odds API'de bu ay harcanan kredi. Krediler her ayın 1'inde sıfırlanır.
    API'nin bildirdiği son `kullanilan` değeri ile defterdeki maliyet toplamının büyüğü."""
    simdi = simdi or simdi_utc()
    ay_basi = simdi.replace(day=1, hour=0, minute=0, second=0).isoformat()
    toplam, son = con.execute(
        "SELECT COALESCE(SUM(maliyet), 0), "
        "(SELECT kullanilan FROM oran_cekimleri WHERE kaynak='oddsapi' AND zaman_utc >= ? AND kullanilan IS NOT NULL "
        " ORDER BY zaman_utc DESC LIMIT 1) "
        "FROM oran_cekimleri WHERE kaynak='oddsapi' AND zaman_utc >= ?",
        (ay_basi, ay_basi),
    ).fetchone()
    return int(max(toplam or 0, son or 0))


def son_oranlar(con: sqlite3.Connection, simdiden_sonra: bool = True) -> pd.DataFrame:
    """Her (kaynak, olay, bahisçi, pazar) için EN SON çekimdeki oranlar."""
    q = """
    WITH son AS (
        SELECT kaynak, olay_id, bahisci, pazar, MAX(cekim_zamani_utc) AS z
        FROM oran_kayitlari GROUP BY kaynak, olay_id, bahisci, pazar
    )
    SELECT o.* FROM oran_kayitlari o
    JOIN son ON o.kaynak = son.kaynak AND o.olay_id = son.olay_id AND o.bahisci = son.bahisci
            AND o.pazar = son.pazar AND o.cekim_zamani_utc = son.z
    """
    df = pd.read_sql(q, con)
    if simdiden_sonra and len(df):
        df = df[pd.to_datetime(df["baslangic_utc"], utc=True) > pd.Timestamp(simdi_utc())]
    return df.reset_index(drop=True)
