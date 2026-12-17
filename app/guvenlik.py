"""Servisler arası anahtar doğrulama (ister 3.1).  Sorumlu: İlayda (#47)

Ajan ve hava servisi gibi servisler çekirdeğin /arac/* uçlarını çağırırken
X-Servis-Anahtari başlığını gönderir. Değer, SERVIS_ANAHTARI ortam değişkeniyle
karşılaştırılır; eksik veya yanlışsa 401 {"hata": ...} döner.

Tarayıcının kullandığı Modül 1-2 uçları (harita, yerleşimler, yollar, risk, rota)
anahtar istemez; yalnızca bu dependency'ye bağlanan router'lar korunur:

    router = APIRouter(prefix="/arac", dependencies=[Depends(servis_anahtari_dogrula)])

SERVIS_ANAHTARI tanımlı değilse hiçbir istek kabul edilmez (boş anahtarla
açık kapı bırakılmaz). docker-compose ortak anahtarı üç servise de verir.
"""
import logging
import os
import secrets

from fastapi import Header, HTTPException

log = logging.getLogger("cekirdek.guvenlik")

BASLIK = "X-Servis-Anahtari"


def servis_anahtari_dogrula(x_servis_anahtari: str | None = Header(default=None)) -> None:
    """FastAPI dependency'si: anahtar eksik veya yanlışsa 401 fırlatır."""
    beklenen = os.environ.get("SERVIS_ANAHTARI", "")
    if not beklenen:
        log.warning("SERVIS_ANAHTARI tanımlı değil; servis isteği reddedildi")
        raise HTTPException(status_code=401, detail="Servis anahtarı sunucuda tanımlı değil (SERVIS_ANAHTARI)")
    if x_servis_anahtari is None:
        log.warning("servis isteği reddedildi: %s başlığı yok", BASLIK)
        raise HTTPException(status_code=401, detail=f"Servis anahtarı eksik ({BASLIK} başlığı)")
    # compare_digest: karşılaştırma süresi anahtarın ne kadarının doğru olduğunu ele vermez.
    if not secrets.compare_digest(x_servis_anahtari.encode(), beklenen.encode()):
        log.warning("servis isteği reddedildi: anahtar yanlış")
        raise HTTPException(status_code=401, detail=f"Servis anahtarı yanlış ({BASLIK})")
