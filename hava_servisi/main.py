"""Hava servisi (Modül 3, ister 3.5).  Sorumlu: Semanur (#53)

Ayrı bir FastAPI uygulamasıdır (port 8002). data/hava.json'u sunar.
Çekirdek servis hava verisini buradan alır; bu servis kapanırsa çekirdek
son bilinen veriyle çalışmaya devam eder (app/hava_kaynagi.py).

GET /health                 -> {"durum": "ok", "servis": "hava"}         (anahtarsız)
GET /hava?ilce=&saat=       -> [{"ilce", "saat", "kar_cm", "ruzgar_kmh", "sicaklik_c"}, ...]
                               X-Servis-Anahtari başlığı ister; yanlış/eksik -> 401

Çalıştırma:  uvicorn hava_servisi.main:app --port 8002
"""
import json
import logging
import os
import secrets
from pathlib import Path

from fastapi import FastAPI, Header
from fastapi.responses import HTMLResponse, JSONResponse

log = logging.getLogger("hava_servisi")

HAVA_JSON = Path(
    os.environ.get("HAVA_JSON", Path(__file__).resolve().parent.parent / "data" / "hava.json")
)

app = FastAPI(title="Kış Kalkanı – Hava servisi", version="3.0")


def _kayitlar() -> list[dict]:
    """hava.json -> çekirdeğin /hava biçimi. "2027-01-15T07:00" -> saat 7."""
    with open(HAVA_JSON, encoding="utf-8") as f:
        ham = json.load(f)
    satirlar = [
        {
            "ilce": k["ilce"],
            "saat": int(k["zaman"][11:13]),
            "kar_cm": k["kar_cm"],
            "ruzgar_kmh": k["ruzgar_kmh"],
            "sicaklik_c": k["sicaklik_c"],
        }
        for k in ham
    ]
    return sorted(satirlar, key=lambda s: (s["ilce"], s["saat"]))


KAYITLAR = _kayitlar()
ILCELER = {k["ilce"] for k in KAYITLAR}


def _hata(kod: int, mesaj: str) -> JSONResponse:
    return JSONResponse(status_code=kod, content={"hata": mesaj})


def _anahtar_dogru(gelen: str | None) -> bool:
    beklenen = os.environ.get("SERVIS_ANAHTARI", "")
    return bool(beklenen) and gelen is not None and secrets.compare_digest(gelen, beklenen)


ANA_SAYFA = """<!doctype html>
<html lang="tr"><head><meta charset="utf-8"><title>Kış Kalkanı – Hava servisi</title>
<style>body{font-family:system-ui,sans-serif;max-width:760px;margin:40px auto;padding:0 16px;line-height:1.5;color:#1d2733}
code,pre{background:#f1f4f8;border-radius:6px}code{padding:1px 5px}pre{padding:12px;overflow-x:auto}a{color:#1a5fb4}</style></head>
<body>
<h1>Kış Kalkanı – Hava servisi</h1>
<p>Bu servis 7 ilçenin 24 saatlik hava verisini (kar, rüzgâr, sıcaklık) çekirdek servise sunar (Modül 3, ister 3.5).
Bu servis kapanırsa çekirdek çökmez; son bilinen veriyle cevap verir ve bunu <code>"hava_verisi": "son bilinen"</code> diye belirtir.</p>
<ul>
<li><a href="/health">/health</a>: servis durumu ve kayıt sayısı (anahtarsız).</li>
<li><code>GET /hava?ilce=Tatvan&amp;saat=05</code>: servisler arası uç, <code>X-Servis-Anahtari</code> başlığı ister (yoksa 401).</li>
<li><a href="/docs">/docs</a>: Swagger arayüzü.</li>
</ul>
<p>Harita ve API: <a href="https://kis-kalkani.onrender.com">kis-kalkani.onrender.com</a> · Ajan: <a href="https://kis-kalkani-ajan.onrender.com">kis-kalkani-ajan.onrender.com</a></p>
</body></html>"""


@app.get("/", include_in_schema=False, response_class=HTMLResponse)
def ana_sayfa():
    return ANA_SAYFA


@app.get("/health")
def saglik():
    return {"durum": "ok", "servis": "hava", "kayit": len(KAYITLAR)}


@app.get("/hava")
def hava(
    ilce: str | None = None,
    saat: str | None = None,
    x_servis_anahtari: str | None = Header(default=None),
):
    if not _anahtar_dogru(x_servis_anahtari):
        log.warning("hava isteği reddedildi: servis anahtarı eksik veya yanlış")
        return _hata(401, "Servis anahtarı eksik veya yanlış (X-Servis-Anahtari)")
    if ilce is not None and ilce not in ILCELER:
        return _hata(400, f"Geçersiz ilce: {ilce}. Geçerli: {', '.join(sorted(ILCELER))}")
    saat_no = None
    if saat is not None:
        s = saat.strip()
        s = s[:-3] if s.endswith(":00") else s
        if not s.isdigit() or not 0 <= int(s) <= 23:
            return _hata(400, f"Geçersiz saat: {saat}. 0-23 arası olmalı (ör. 05 veya 05:00)")
        saat_no = int(s)
    sonuc = [
        k for k in KAYITLAR
        if (ilce is None or k["ilce"] == ilce) and (saat_no is None or k["saat"] == saat_no)
    ]
    log.info("hava verildi: ilce=%s saat=%s kayit=%d", ilce, saat_no, len(sonuc))
    return sonuc
