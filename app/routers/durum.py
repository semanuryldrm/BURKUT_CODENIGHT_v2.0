"""Yol durumu değiştirme ve geçmiş.  Sorumlu: İlayda (#9)

PATCH /yollar/{id}/durum   gövde {"yeni", "kim", "gerekce"}  (404 / 400)
GET   /yollar/{id}/gecmis
GET   /gecmis
"""
from fastapi import APIRouter

router = APIRouter(tags=["durum"])
