"""Yol ve harita uçları.  Sorumlu: Ertuğrul

GET /yollar        -> #11 (durum, tip, hava_bolgesi; geçersiz değer 400)
GET /yollar/{id}   -> #11 (yoksa 404)
GET /harita        -> #13 (tüm yerleşimler + yollar, uç koordinatlarıyla)
"""
from fastapi import APIRouter

router = APIRouter(tags=["yollar"])
