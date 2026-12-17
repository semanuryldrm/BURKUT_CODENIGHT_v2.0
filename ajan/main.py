"""Ajan servisi (Modül 3, ister 3.2/3.4).  Sorumlu: Ertuğrul (#50, #51, #52)

Ayrı bir FastAPI uygulaması (port 8001). Operatörün doğal dil sorusunu alır,
çekirdek servisi araç olarak çağırır ve gerekçeli JSON döner.

POST /sor     {"soru": "Saat 10:00'da Taşlıyamaç'tan ambulans çıkarsa hangi hastaneye gider?"}
GET  /health  {"durum": "ok", "servis": "ajan", "cekirdek": "ulaşılıyor" | "ulaşılamıyor"}

Adımlar: soru alındı -> çözümlendi -> çekirdek çağrıldı (süre) -> cevap yazıldı.
Her adım istek kimliğiyle loglanır ve cevapta "adimlar" listesinde de döner.
Hatalar: çözümlenemeyen soru 400, çekirdek kapalı 503 (ajan çökmez).

Çalıştırma:  CEKIRDEK_URL=http://localhost:8000 SERVIS_ANAHTARI=... uvicorn ajan.main:app --port 8001
"""
import logging
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from ajan import cekirdek, cevap, cozumleyici

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("ajan")

app = FastAPI(title="Kış Kalkanı – Ajan", version="3.0")


@app.exception_handler(RequestValidationError)
async def dogrulama_hatasi(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=400, content={"hata": 'Gövde {"soru": "..."} biçiminde olmalı'})


class Soru(BaseModel):
    soru: str


@app.get("/health")
def health():
    return {
        "durum": "ok",
        "servis": "ajan",
        "cekirdek": "ulaşılıyor" if cekirdek.ulasiliyor_mu() else "ulaşılamıyor",
    }


@app.post("/sor")
def sor(govde: Soru):
    istek_id = uuid.uuid4().hex[:8]
    adimlar = []

    def adim(metin: str) -> None:
        adimlar.append(metin)
        log.info("[%s] %s", istek_id, metin)

    def hata(kod: int, mesaj: str) -> JSONResponse:
        adim(f"hata ({kod}): {mesaj}")
        return JSONResponse(status_code=kod, content={"hata": mesaj, "istek_id": istek_id, "adimlar": adimlar})

    soru = govde.soru.strip()
    adim(f"soru alındı: {soru}")
    if not soru:
        return hata(400, f'Soru boş. Örnek: "{cozumleyici.ORNEK_SORU}"')

    try:
        coz = cozumleyici.coz(soru, adim)
        adim(f"çözümlendi ({coz['yontem']}): kaynak={coz['kaynak']}, arac={coz['arac']}, saat={coz['saat']}")
        if coz["saat"] is None:
            # Çekirdek /arac/rota saati zorunlu tutar: soruda saat yoksa şu anki saat kullanılır
            # ve bu cevapta açıkça belirtilir.
            coz["saat"], coz["saat_varsayilan"] = cozumleyici.varsayilan_saat(), True
            adim(f"soruda saat yok, şu anki saat kullanıldı: {coz['saat']:02d}:00")
        rota, sure_ms = cekirdek.rota(coz["kaynak"], coz["arac"], coz["saat"])
        adim(f"çekirdek /arac/rota çağrıldı ({sure_ms} ms): {rota['sonuc']}")
        sonuc = cevap.olustur(soru, coz, rota, adim)
    except cozumleyici.CozumlemeHatasi as e:
        return hata(400, str(e))
    except (cekirdek.GecersizIstekHatasi, cekirdek.BulunamadiHatasi) as e:
        return hata(400, str(e))
    except cekirdek.CekirdekHatasi as e:
        return hata(503, str(e))

    return {**sonuc, "istek_id": istek_id, "adimlar": adimlar}
