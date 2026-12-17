"""Ortak sabitler ve hata yardımcıları.  Sorumlu: Semanur (#4)

Hata cevapları her yerde aynı formattadır:  {"hata": "açıklama"}

Router'larda kullanım:
    from app.common import DURUMLAR, hata_400, get_yol_or_404

    yol = get_yol_or_404(db, yol_id)          # yoksa otomatik 404
    if yeni not in DURUMLAR:
        hata_400(f"Geçersiz durum: {yeni}. Geçerli: {', '.join(sorted(DURUMLAR))}")
"""
import sqlite3

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

DURUMLAR = {"acik", "riskli", "kapali"}
TIPLER = {"asfalt", "stabilize", "toprak"}
HAVA_BOLGELERI = {"Merkez", "Tatvan", "Ahlat", "Adilcevaz", "Hizan", "Mutki", "Güroymak"}
TURLER = {"merkez", "koy"}


def saat_coz(deger) -> int | None:
    """Saat girişini 0-23 tamsayıya çevirir: 5, "5", "05", "05:00", "23:00" kabul.
    None/boş -> None. Geçersizse 400.  (Modül 2: /hava, /risk, /rota)"""
    if deger is None or str(deger).strip() == "":
        return None
    metin = str(deger).strip()
    if ":" in metin:
        saat_kismi, _, dakika = metin.partition(":")
        if dakika not in ("00", "0"):
            hata_400(f"Geçersiz saat: {deger}. Yalnızca tam saatler (ör. 05 veya 05:00)")
        metin = saat_kismi
    if not metin.isdigit() or not 0 <= int(metin) <= 23:
        hata_400(f"Geçersiz saat: {deger}. 0-23 arası olmalı (ör. 05 veya 05:00)")
    return int(metin)


def hata_400(mesaj: str):
    raise HTTPException(status_code=400, detail=mesaj)


def hata_404(mesaj: str):
    raise HTTPException(status_code=404, detail=mesaj)


def gecerli_mi(deger, kume: set, alan: str):
    """deger None değilse ve kümede yoksa 400 fırlatır. Filtre kontrolü için."""
    if deger is not None and deger not in kume:
        hata_400(f"Geçersiz {alan}: {deger}. Geçerli değerler: {', '.join(sorted(kume))}")


def get_yol_or_404(db: sqlite3.Connection, yol_id: str) -> dict:
    satir = db.execute("SELECT * FROM yollar WHERE id = ?", (yol_id,)).fetchone()
    if satir is None:
        hata_404(f"Yol bulunamadı: {yol_id}")
    return dict(satir)


def get_yerlesim_or_404(db: sqlite3.Connection, yerlesim_id: str) -> dict:
    satir = db.execute("SELECT * FROM yerlesimler WHERE id = ?", (yerlesim_id,)).fetchone()
    if satir is None:
        hata_404(f"Yerleşim bulunamadı: {yerlesim_id}")
    return dict(satir)


def hata_yoneticilerini_kaydet(app: FastAPI) -> None:
    """Tüm hataları {"hata": ...} formatına çevirir; doğrulama hatası 422 yerine 400 döner."""

    @app.exception_handler(StarletteHTTPException)
    async def http_hatasi(request: Request, exc: StarletteHTTPException):
        return JSONResponse(status_code=exc.status_code, content={"hata": str(exc.detail)})

    @app.exception_handler(RequestValidationError)
    async def dogrulama_hatasi(request: Request, exc: RequestValidationError):
        detaylar = []
        for e in exc.errors():
            alan = ".".join(str(p) for p in e.get("loc", []) if p not in ("body", "query", "path"))
            detaylar.append(f"{alan}: {e.get('msg')}" if alan else e.get("msg"))
        return JSONResponse(
            status_code=400,
            content={"hata": "Geçersiz istek", "detaylar": detaylar},
        )
