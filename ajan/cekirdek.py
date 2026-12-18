"""Çekirdek servis istemcisi (Modül 3, ister 3.1/3.2).  Sorumlu: Ertuğrul (#50)

Ajan sayı hesaplamaz: yerleşimi ve rotayı çekirdeğe sorar ("araç" olarak kullanır).
Her istek X-Servis-Anahtari başlığını taşır; değer SERVIS_ANAHTARI ortam değişkeninden gelir.

Hata eşlemesi:
    çekirdek 404 -> BulunamadiHatasi      (ör. böyle bir yerleşim yok)
    çekirdek 400 -> GecersizIstekHatasi   (ör. geçersiz saat)
    ulaşılamıyor, 401, 5xx, bozuk cevap -> CekirdekHatasi  (ajan 503 döner, çökmez)
"""
import os
import time

import httpx

ZAMAN_ASIMI_SN = 5.0
TRANSPORT = None  # testlerde sahte çekirdek buraya takılır (httpx.MockTransport)


class CekirdekHatasi(Exception):
    """Çekirdeğe ulaşılamadı ya da beklenmeyen cevap verdi."""


class BulunamadiHatasi(Exception):
    pass


class GecersizIstekHatasi(Exception):
    pass


def _istemci(zaman_asimi: float = ZAMAN_ASIMI_SN) -> httpx.Client:
    return httpx.Client(
        base_url=os.environ.get("CEKIRDEK_URL", "http://localhost:8000"),
        headers={"X-Servis-Anahtari": os.environ.get("SERVIS_ANAHTARI", "")},
        timeout=zaman_asimi,
        transport=TRANSPORT,
    )


def _hata_metni(yanit: httpx.Response) -> str:
    try:
        return yanit.json().get("hata") or yanit.text
    except ValueError:
        return yanit.text


def cagir(yol: str, params: dict) -> tuple[dict, int]:
    """Çekirdeğe GET isteği atar. (cevap, süre_ms) döner."""
    baslangic = time.perf_counter()
    try:
        with _istemci() as istemci:
            yanit = istemci.get(yol, params=params)
    except httpx.HTTPError as e:
        raise CekirdekHatasi(f"Çekirdek servise ulaşılamıyor ({type(e).__name__})") from e
    sure_ms = round((time.perf_counter() - baslangic) * 1000)

    if yanit.status_code == 404:
        raise BulunamadiHatasi(_hata_metni(yanit))
    if yanit.status_code == 400:
        raise GecersizIstekHatasi(_hata_metni(yanit))
    if yanit.status_code == 401:
        raise CekirdekHatasi("Çekirdek servis anahtarı reddetti (SERVIS_ANAHTARI iki serviste aynı olmalı)")
    if yanit.status_code != 200:
        raise CekirdekHatasi(f"Çekirdek servis {yanit.status_code} döndü")
    try:
        return yanit.json(), sure_ms
    except ValueError as e:
        raise CekirdekHatasi("Çekirdek servis bozuk cevap verdi") from e


def yerlesim_bul(ad: str) -> tuple[dict, int]:
    return cagir("/arac/yerlesim-bul", {"ad": ad})


def rota(kaynak: str, arac: str, saat: int | None) -> tuple[dict, int]:
    params = {"kaynak": kaynak, "arac": arac}
    if saat is not None:
        params["saat"] = f"{saat:02d}"
    return cagir("/arac/rota", params)


def ulasiliyor_mu() -> bool:
    """/health için: çekirdeğin /health ucu 2 sn içinde cevap veriyor mu?"""
    try:
        with _istemci(zaman_asimi=2.0) as istemci:
            return istemci.get("/health").status_code == 200
    except httpx.HTTPError:
        return False


def en_erken_cikis(kaynak: str, arac: str, saat: int) -> tuple[dict, int]:
    """Ekstra: verilen saatten itibaren hastaneye ulaşılabilen ilk saat (çekirdek hesaplar)."""
    return cagir("/arac/en-erken-cikis", {"kaynak": kaynak, "arac": arac, "saat": f"{saat:02d}"})


def kureme_onceligi(arac: str, saat: int) -> tuple[dict, int]:
    """Ekstra: kapalı yollar, açılırsa kurtarılan köy ve nüfusa göre sıralı (çekirdek hesaplar)."""
    return cagir("/arac/kureme-onceligi", {"arac": arac, "saat": f"{saat:02d}"})
