"""Risk uçları (ister 2.2).  Sorumlu: İlayda (#29)

GET /risk?saat=05             -> tüm yolların o saatteki riski
GET /risk/{yol_id}?saat=05    -> tek yol (yoksa 404)
Saat: 5, 05, 05:00 kabul; eksik veya 0-23 dışı -> 400.
"""
import sqlite3

from fastapi import APIRouter, Depends

from app.analiz.risk import tum_yollar_risk
from app.common import get_yol_or_404, hata_400, saat_coz
from app.db import get_db

router = APIRouter(tags=["risk"])


def _saat(saat: str | None) -> int:
    s = saat_coz(saat)  # geçersizse 400
    if s is None:
        hata_400("saat gerekli (ör. ?saat=05)")
    return s


@router.get("/risk")
def risk_listele(saat: str | None = None, db: sqlite3.Connection = Depends(get_db)):
    """Tüm yollar: skor, etkenler, hesaplanan / elle girilen / nihai durum."""
    return tum_yollar_risk(db, _saat(saat))


@router.get("/risk/{yol_id}")
def risk_tek_yol(yol_id: str, saat: str | None = None, db: sqlite3.Connection = Depends(get_db)):
    """Tek yolun o saatteki riski."""
    get_yol_or_404(db, yol_id)
    s = _saat(saat)
    return next(r for r in tum_yollar_risk(db, s) if r["yol_id"] == yol_id)
