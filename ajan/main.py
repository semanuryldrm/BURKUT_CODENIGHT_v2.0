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
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

from ajan import cekirdek, cevap, cozumleyici, karar_cevap

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("ajan")

app = FastAPI(title="Kış Kalkanı – Ajan", version="3.0")


@app.exception_handler(RequestValidationError)
async def dogrulama_hatasi(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=400, content={"hata": 'Gövde {"soru": "..."} biçiminde olmalı'})


class Soru(BaseModel):
    soru: str


ORNEK_SORU = "Saat 10:00 Taşlıyamaç ambulans hangi hastaneye gider?"

ANA_SAYFA = f"""<!doctype html>
<html lang="tr"><head><meta charset="utf-8"><title>Kış Kalkanı – Ajan servisi</title>
<style>body{{font-family:system-ui,sans-serif;max-width:760px;margin:40px auto;padding:0 16px;line-height:1.5;color:#1d2733}}
code,pre{{background:#f1f4f8;border-radius:6px}}code{{padding:1px 5px}}pre{{padding:12px;overflow-x:auto}}a{{color:#1a5fb4}}</style></head>
<body>
<h1>Kış Kalkanı – Karar ajanı</h1>
<p>Bu servis operatörün doğal dil sorusunu alır, çekirdek servisi araç olarak çağırır ve gerekçeli JSON cevap döner (Modül 3).</p>
<ul>
<li><a href="/docs">/docs</a>: Swagger arayüzü. <code>POST /sor</code> → "Try it out" ile soru sorulabilir.</li>
<li><a href="/health">/health</a>: servis ve çekirdek bağlantısı durumu.</li>
<li><code>POST /sor</code>: gövde <code>{{"soru": "..."}}</code></li>
</ul>
<h2>Örnek</h2>
<pre>curl -X POST {{ADRES}}/sor -H "Content-Type: application/json" \\
  -d '{{"soru": "{ORNEK_SORU}"}}'</pre>
<p>Beklenen cevap: Mutki (MUT) hastanesine 17 birim maliyetle ulaşılır, rota Y18 → Y17.</p>
<p>Diğer soru biçimleri: "Saat 10:00'da Taşlıyamaç'tan ambulans çıkarsa hangi hastaneye gider, hangi yoldan?", "Saat 23'te Süphanaltı'ndan araba ile hastaneye gidilebilir mi?", "K15'ten 4x4 ile saat 6'da en yakın hastane?". Araç yazılmazsa standart araç, saat yazılmazsa şu anki Türkiye saati kullanılır.</p>
<p>Harita ve API: <a href="https://kis-kalkani.onrender.com">kis-kalkani.onrender.com</a></p>
</body></html>"""


@app.get("/", include_in_schema=False, response_class=HTMLResponse)
def ana_sayfa(request: Request):
    proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    adres = f"{proto}://{request.headers.get('host', request.url.netloc)}"
    return ANA_SAYFA.replace("{ADRES}", adres)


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

    niyet = karar_cevap.niyet_bul(soru)
    adim(f"niyet: {niyet}")
    try:
        if niyet == "kureme":
            # Ekstra: "önce hangi yolu açalım?" Yerleşim gerekmez; saat ve araç sorudan.
            saat = cozumleyici.saat_bul(soru)
            if saat is None:
                saat = cozumleyici.varsayilan_saat()
                adim(f"soruda saat yok, şu anki saat kullanıldı: {saat:02d}:00")
            arac = karar_cevap.arac_kureme(soru)
            veri, sure_ms = cekirdek.kureme_onceligi(arac, saat)
            adim(f"çekirdek /arac/kureme-onceligi çağrıldı ({sure_ms} ms): {veri['ulasimsiz_nufus']} kişi ulaşımsız")
            return {**karar_cevap.kureme_cevabi(soru, saat, veri, adim), "istek_id": istek_id, "adimlar": adimlar}

        coz = cozumleyici.coz(soru, adim)
        adim(f"çözümlendi ({coz['yontem']}): kaynak={coz['kaynak']}, arac={coz['arac']}, saat={coz['saat']}")
        if coz["saat"] is None:
            # Çekirdek /arac/rota saati zorunlu tutar: soruda saat yoksa şu anki saat kullanılır
            # ve bu cevapta açıkça belirtilir.
            coz["saat"], coz["saat_varsayilan"] = cozumleyici.varsayilan_saat(), True
            adim(f"soruda saat yok, şu anki saat kullanıldı: {coz['saat']:02d}:00")
        if niyet == "en_erken":
            veri, sure_ms = cekirdek.en_erken_cikis(coz["kaynak"], coz["arac"], coz["saat"])
            adim(f"çekirdek /arac/en-erken-cikis çağrıldı ({sure_ms} ms): {veri['sonuc']}, saat {veri['saat']}")
            return {**karar_cevap.en_erken_cevabi(soru, coz, veri, adim), "istek_id": istek_id, "adimlar": adimlar}
        rota, sure_ms = cekirdek.rota(coz["kaynak"], coz["arac"], coz["saat"])
        adim(f"çekirdek /arac/rota çağrıldı ({sure_ms} ms): {rota['sonuc']}")
        sonuc = cevap.olustur(soru, coz, rota, adim)
    except cozumleyici.CozumlemeHatasi as e:
        return hata(400, str(e))
    except (cekirdek.GecersizIstekHatasi, cekirdek.BulunamadiHatasi) as e:
        return hata(400, str(e))
    except cekirdek.CekirdekHatasi as e:
        return hata(503, str(e))

    return {**sonuc, "niyet": niyet, "istek_id": istek_id, "adimlar": adimlar}
