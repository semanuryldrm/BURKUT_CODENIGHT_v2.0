"""Kış Kalkanı – FastAPI uygulaması (giriş noktası).

Çalıştırma: uvicorn app.main:app --reload
Arayüz: http://localhost:8000   Swagger: http://localhost:8000/docs
"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.routers import durum, yerlesimler, yollar

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

app = FastAPI(title="Kış Kalkanı API", version="0.1.0")

app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)

# TODO (#2, #3 Semanur): açılışta tabloları oluştur, DB boşsa JSON'ları içe aktar.
# TODO (#4 Semanur): 422 → 400 exception handler'ını burada kaydet.

app.include_router(yerlesimler.router)  # İlayda (#5, #7)
app.include_router(durum.router)        # İlayda (#9)
app.include_router(yollar.router)       # Ertuğrul (#11, #13)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/saglik", tags=["sistem"])
def saglik():
    """Sunucu ayakta mı kontrolü."""
    return {"durum": "ok"}
