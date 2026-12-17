"""SQLite bağlantısı ve tablo oluşturma.  Sorumlu: Semanur (#2)

Kullanım (router içinde):
    from fastapi import Depends
    from app.db import get_db

    @router.get("/ornek")
    def ornek(db = Depends(get_db)):
        satirlar = db.execute("SELECT * FROM yollar").fetchall()
        return [dict(s) for s in satirlar]
"""
import os
import sqlite3
from pathlib import Path

# Testlerde ayrı bir DB kullanmak için KIS_KALKANI_DB ortam değişkeni verilebilir.
DB_PATH = Path(
    os.environ.get("KIS_KALKANI_DB", Path(__file__).resolve().parent.parent / "kis_kalkani.db")
)

SEMA = """
CREATE TABLE IF NOT EXISTS yerlesimler (
    id       TEXT PRIMARY KEY,
    ad       TEXT NOT NULL,
    ilce     TEXT NOT NULL,
    tur      TEXT NOT NULL CHECK (tur IN ('merkez', 'koy')),
    rakim_m  INTEGER NOT NULL,
    lat      REAL NOT NULL,
    lon      REAL NOT NULL,
    hastane  INTEGER,            -- merkezlerde 1, köylerde NULL
    nufus    INTEGER             -- köylerde dolu, merkezlerde NULL
);

CREATE TABLE IF NOT EXISTS yollar (
    id                 TEXT PRIMARY KEY,
    baslangic          TEXT NOT NULL REFERENCES yerlesimler(id),
    bitis              TEXT NOT NULL REFERENCES yerlesimler(id),
    uzunluk_km         REAL NOT NULL,
    tip                TEXT NOT NULL CHECK (tip IN ('asfalt', 'stabilize', 'toprak')),
    en_yuksek_rakim_m  INTEGER NOT NULL,
    hava_bolgesi       TEXT NOT NULL,
    durum              TEXT NOT NULL CHECK (durum IN ('acik', 'riskli', 'kapali'))
);

CREATE TABLE IF NOT EXISTS durum_gecmisi (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    yol_id   TEXT NOT NULL REFERENCES yollar(id),
    kim      TEXT NOT NULL,
    zaman    TEXT NOT NULL,      -- ISO-8601
    eski     TEXT NOT NULL,
    yeni     TEXT NOT NULL,
    gerekce  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS hava (
    ilce        TEXT NOT NULL,
    saat        INTEGER NOT NULL CHECK (saat BETWEEN 0 AND 23),  -- 15 Ocak 2027
    kar_cm      REAL NOT NULL,
    ruzgar_kmh  REAL NOT NULL,
    sicaklik_c  REAL NOT NULL,
    PRIMARY KEY (ilce, saat)
);

CREATE INDEX IF NOT EXISTS ix_yollar_baslangic ON yollar(baslangic);
CREATE INDEX IF NOT EXISTS ix_yollar_bitis ON yollar(bitis);
CREATE INDEX IF NOT EXISTS ix_gecmis_yol ON durum_gecmisi(yol_id);
"""


def baglan() -> sqlite3.Connection:
    """Yeni bir bağlantı açar. Satırlar sözlük gibi okunur: satir["ad"]."""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db():
    """FastAPI bağımlılığı: her istek için bağlantı açar, istek bitince kapatır."""
    conn = baglan()
    try:
        yield conn
    finally:
        conn.close()


def init_db() -> None:
    """Tablolar yoksa oluşturur."""
    with baglan() as conn:
        conn.executescript(SEMA)


def satirlar(rows) -> list[dict]:
    """sqlite3.Row listesini JSON'a uygun sözlük listesine çevirir."""
    return [dict(r) for r in rows]
