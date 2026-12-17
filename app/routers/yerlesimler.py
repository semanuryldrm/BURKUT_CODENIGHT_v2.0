"""Yerleşim uçları.  Sorumlu: İlayda

GET /yerlesimler        -> #5 (ilce, tur, sirala=rakim|nufus, yon=asc|desc)
GET /yerlesimler/{id}   -> #7 (bağlı yollar + komşular, yoksa 404)
"""
from fastapi import APIRouter

router = APIRouter(prefix="/yerlesimler", tags=["yerlesimler"])
