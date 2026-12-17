"""Sürpriz görevler ve analiz uçları.

POST /gorevler/s1/kapanislar     gövde yoksa data/S1_kapatma_listesi.json kullanılır
GET  /analiz/ulasimsiz-koyler    hiçbir hastaneye ulaşımı kalmayan köyler + toplam nüfus
"""
import json
import sqlite3

from fastapi import APIRouter, Body, Depends

from app.analiz.s1 import VARSAYILAN_DOSYA, kapanislari_uygula
from app.analiz.ulasim import ulasimsiz_koyler
from app.db import get_db

router = APIRouter(tags=["gorevler"])


@router.post("/gorevler/s1/kapanislar")
def s1_kapanislar(duyuru: dict | None = Body(default=None), db: sqlite3.Connection = Depends(get_db)):
    """AKOM kapatma listesini uygular, ardından ulaşımı kesilen köyleri döner."""
    if duyuru is None:
        with open(VARSAYILAN_DOSYA, encoding="utf-8") as f:
            duyuru = json.load(f)
    sonuc = kapanislari_uygula(db, duyuru)
    return {**sonuc, "analiz": ulasimsiz_koyler(db)}


@router.get("/analiz/ulasimsiz-koyler")
def ulasimsiz(db: sqlite3.Connection = Depends(get_db)):
    return ulasimsiz_koyler(db)
