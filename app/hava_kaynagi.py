"""Hava verisini hava servisinden alır; alınamazsa son bilinen veriyle devam eder.
Sorumlu: Semanur (#53, ister 3.5)

Kullanım (ör. /arac/rota içinde, risk hesabından ÖNCE):
    from app.hava_kaynagi import hava_hazirla
    hava_bilgisi = hava_hazirla(db, saat)
    # -> {"hava_verisi": "güncel" | "son bilinen", "hava_zamani": "2026-12-18T03:10:00" | None}
    # risk motoru (tum_yollar_risk) hava tablosunu okumaya devam eder.

Davranış:
- HAVA_SERVIS_URL tanımlı değilse (yerel geliştirme, testler) hava tablosundaki
  hava.json verisi kullanılır ve "güncel" sayılır.
- Tanımlıysa o saatin verisi 2 sn zaman aşımıyla istenir, hava tablosuna yazılır,
  son başarılı güncelleme zamanı saklanır -> "güncel".
- Servis kapalı, yavaş, 401/500 dönüyor ya da bozuk veri veriyorsa hata fırlatılmaz:
  tablodaki son bilinen veriyle devam edilir -> "son bilinen" + son güncelleme zamanı.
"""
import logging
import os
import sqlite3
from datetime import datetime

import httpx

log = logging.getLogger("cekirdek.hava")

ZAMAN_ASIMI_SN = 2.0
GUNCEL = "güncel"
SON_BILINEN = "son bilinen"


def _tablo(db: sqlite3.Connection) -> None:
    db.execute(
        "CREATE TABLE IF NOT EXISTS hava_guncelleme "
        "(saat INTEGER PRIMARY KEY, zaman TEXT NOT NULL)"
    )


def _son_guncelleme(db: sqlite3.Connection, saat: int) -> str | None:
    _tablo(db)
    satir = db.execute("SELECT zaman FROM hava_guncelleme WHERE saat = ?", (saat,)).fetchone()
    return satir["zaman"] if satir else None


def _gecerli(kayitlar) -> bool:
    alanlar = {"ilce", "saat", "kar_cm", "ruzgar_kmh", "sicaklik_c"}
    return isinstance(kayitlar, list) and len(kayitlar) > 0 and all(
        isinstance(k, dict) and alanlar <= k.keys() for k in kayitlar
    )


def hava_hazirla(db: sqlite3.Connection, saat: int, istemci: httpx.Client | None = None) -> dict:
    """Verilen saat için hava tablosunu hava servisinden tazeler. Asla hata fırlatmaz."""
    url = os.environ.get("HAVA_SERVIS_URL", "").rstrip("/")
    if not url:
        return {"hava_verisi": GUNCEL, "hava_zamani": None, "kaynak": "yerel hava.json"}

    try:
        istemci = istemci or httpx.Client(timeout=ZAMAN_ASIMI_SN)
        yanit = istemci.get(
            f"{url}/hava",
            params={"saat": f"{saat:02d}"},
            headers={"X-Servis-Anahtari": os.environ.get("SERVIS_ANAHTARI", "")},
        )
        yanit.raise_for_status()
        kayitlar = yanit.json()
        if not _gecerli(kayitlar):
            raise ValueError("hava servisi boş veya bozuk veri döndü")
    except (httpx.HTTPError, ValueError) as hata:
        zaman = _son_guncelleme(db, saat)
        log.warning("hava servisi alınamadı (%s); son bilinen veri kullanılıyor (son güncelleme: %s)",
                    hata, zaman or "hava.json")
        return {"hava_verisi": SON_BILINEN, "hava_zamani": zaman, "kaynak": "veritabanı"}

    zaman = datetime.now().isoformat(timespec="seconds")
    _tablo(db)
    db.executemany(
        "INSERT OR REPLACE INTO hava (ilce, saat, kar_cm, ruzgar_kmh, sicaklik_c) "
        "VALUES (?, ?, ?, ?, ?)",
        [(k["ilce"], k["saat"], k["kar_cm"], k["ruzgar_kmh"], k["sicaklik_c"]) for k in kayitlar],
    )
    db.execute("INSERT OR REPLACE INTO hava_guncelleme (saat, zaman) VALUES (?, ?)", (saat, zaman))
    db.commit()
    log.info("hava servisi: saat %02d için %d kayıt güncellendi", saat, len(kayitlar))
    return {"hava_verisi": GUNCEL, "hava_zamani": zaman, "kaynak": "hava servisi"}
