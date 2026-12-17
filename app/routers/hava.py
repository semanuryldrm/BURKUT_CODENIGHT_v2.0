"""Hava verisi uçları.  Sorumlu: Semanur (#26, ister 2.1)

GET /hava                      -> tüm kayıtlar (7 ilçe x 24 saat)
GET /hava?ilce=Hizan           -> bir ilçenin 24 saati
GET /hava?saat=05              -> tüm ilçelerin 05:00 verisi
GET /hava?ilce=Hizan&saat=05   -> tek kayıt (liste içinde)
Geçersiz ilçe / saat -> 400.  Senaryo günü: 15 Ocak 2027.
"""
import sqlite3

from fastapi import APIRouter, Depends

from app.common import HAVA_BOLGELERI, gecerli_mi, saat_coz
from app.db import get_db, satirlar

router = APIRouter(tags=["hava"])


@router.get("/hava")
def hava_listele(
    ilce: str | None = None, saat: str | None = None, db: sqlite3.Connection = Depends(get_db)
):
    """İlçe ve/veya saate göre hava verisi (kar_cm, ruzgar_kmh, sicaklik_c)."""
    gecerli_mi(ilce, HAVA_BOLGELERI, "ilce")
    s = saat_coz(saat)

    kosullar, degerler = [], []
    if ilce is not None:
        kosullar.append("ilce = ?")
        degerler.append(ilce)
    if s is not None:
        kosullar.append("saat = ?")
        degerler.append(s)
    sql = "SELECT * FROM hava"
    if kosullar:
        sql += " WHERE " + " AND ".join(kosullar)
    sql += " ORDER BY ilce, saat"
    return satirlar(db.execute(sql, degerler))
