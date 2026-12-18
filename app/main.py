"""Kış Kalkanı – FastAPI uygulaması (giriş noktası).

Çalıştırma: uvicorn app.main:app --reload
Arayüz: http://localhost:8000   Swagger: http://localhost:8000/docs
"""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.common import hata_yoneticilerini_kaydet
from app.import_data import gerekirse_ice_aktar
from app.routers import arac, durum, gorevler, hava, karar, risk, yerlesimler, yollar

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    gerekirse_ice_aktar()  # tablolar yoksa oluştur, DB boşsa JSON'ları yükle (#2, #3)
    yield


app = FastAPI(title="Kış Kalkanı API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)

hata_yoneticilerini_kaydet(app)  # {"hata": ...} formatı, 422 → 400 (#4)

app.include_router(yerlesimler.router)  # İlayda (#5, #7)
app.include_router(durum.router)        # İlayda (#9)
app.include_router(yollar.router)       # Ertuğrul (#11, #13)
app.include_router(gorevler.router)     # Sürpriz görevler (S1, ...)
app.include_router(hava.router)         # Modül 2: hava verisi (#26)
app.include_router(risk.router)         # Modül 2: risk motoru, İlayda (#29)
app.include_router(karar.router)         # Ekstra: karar destek (küreme önceliği, en erken çıkış, 24 saat tablo)
app.include_router(arac.router)         # Modül 3: ajan araçları, anahtar ister, İlayda (#47, #48)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/saglik", tags=["sistem"])
def saglik():
    """Sunucu ayakta mı kontrolü."""
    return {"durum": "ok"}


@app.get("/health", tags=["sistem"])
def health():
    """Modül 3 (3.1): servis sağlık kontrolü, anahtar istemez. Docker healthcheck bunu çağırır."""
    return {"durum": "ok", "servis": "cekirdek"}
