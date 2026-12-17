"""Yol durumu değiştirme ve geçmiş.  Sorumlu: İlayda (#9)

PATCH /yollar/{id}/durum   gövde {"yeni", "kim", "gerekce"}  (404 / 400)
GET   /yollar/{id}/gecmis
GET   /gecmis
"""
import sqlite3
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.common import DURUMLAR, gecerli_mi, get_yol_or_404, hata_400
from app.db import get_db, satirlar

router = APIRouter(tags=["durum"])

TURKIYE = timezone(timedelta(hours=3))  # Türkiye yıl boyu UTC+3


class DurumDegisikligi(BaseModel):
    """PATCH gövdesi. Eksik alan gelirse common.py'deki handler 400 döner."""

    yeni: str
    kim: str
    gerekce: str


@router.patch("/yollar/{yol_id}/durum")
def durum_degistir(
    yol_id: str, istek: DurumDegisikligi, db: sqlite3.Connection = Depends(get_db)
):
    """Yolun durumunu değiştirir ve değişikliği geçmişe yazar."""
    kim, gerekce = istek.kim.strip(), istek.gerekce.strip()

    # with db: blok hatasız biterse COMMIT, hata çıkarsa ROLLBACK yapar.
    # Böylece durum değişip geçmişin yazılmaması (ya da tersi) mümkün olmaz.
    with db:
        # Yazma kilidini okumadan önce al: iki kişi aynı anda değiştirirse
        # ikincisi bekler ve "eski" durumu doğru okur.
        db.execute("BEGIN IMMEDIATE")

        eski = get_yol_or_404(db, yol_id)["durum"]
        gecerli_mi(istek.yeni, DURUMLAR, "durum")
        if not kim:
            hata_400("kim alanı boş olamaz")
        if not gerekce:
            hata_400("gerekce alanı boş olamaz")
        if istek.yeni == eski:
            hata_400(f"Yol zaten bu durumda: {eski}")

        db.execute("UPDATE yollar SET durum = ? WHERE id = ?", (istek.yeni, yol_id))
        zaman = datetime.now(TURKIYE).isoformat(timespec="seconds")
        kayit_id = db.execute(
            "INSERT INTO durum_gecmisi (yol_id, kim, zaman, eski, yeni, gerekce) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (yol_id, kim, zaman, eski, istek.yeni, gerekce),
        ).lastrowid

    kayit = db.execute("SELECT * FROM durum_gecmisi WHERE id = ?", (kayit_id,)).fetchone()
    return {"yol": get_yol_or_404(db, yol_id), "kayit": dict(kayit)}


@router.get("/yollar/{yol_id}/gecmis")
def yol_gecmisi(yol_id: str, db: sqlite3.Connection = Depends(get_db)):
    """Bir yolun durum değişiklikleri, en yeni üstte."""
    get_yol_or_404(db, yol_id)
    return satirlar(
        db.execute("SELECT * FROM durum_gecmisi WHERE yol_id = ? ORDER BY id DESC", (yol_id,))
    )


@router.get("/gecmis")
def tum_gecmis(db: sqlite3.Connection = Depends(get_db)):
    """Tüm yolların durum değişiklikleri, en yeni üstte."""
    return satirlar(db.execute("SELECT * FROM durum_gecmisi ORDER BY id DESC"))
