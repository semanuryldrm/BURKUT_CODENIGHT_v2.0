"""Soru çözümleyici: doğal dil soru -> {kaynak, arac, saat}.  Sorumlu: Ertuğrul (#51)

Yerleşimin id'si her zaman çekirdekten (/arac/yerlesim-bul) alınır, ajan id uydurmaz.
"""
import re

from ajan import cekirdek

ORNEK_SORU = "Saat 10:00'da Taşlıyamaç'tan ambulans çıkarsa hangi hastaneye gider, hangi yoldan?"


class CozumlemeHatasi(Exception):
    """Sorudan yerleşim, araç ya da saat çıkarılamadı (ajan 400 döner)."""


def saat_bul(soru: str) -> int | None:
    """ "10:00" -> 10. Saat yoksa None."""
    m = re.search(r"\b(\d{1,2})[:.](\d{2})\b", soru)
    if not m:
        return None
    saat = int(m.group(1))
    if not 0 <= saat <= 23:
        raise CozumlemeHatasi(f"Saat 0-23 arası olmalı: {m.group(0)}")
    return saat


def arac_bul(soru: str) -> str:
    """ambulans / 4x4 / arazi -> 4x4, diğer her şey standart."""
    metin = soru.lower()
    return "4x4" if any(k in metin for k in ("ambulans", "4x4", "arazi")) else "standart"


def yerlesim_bul(soru: str, adim) -> dict:
    """Kesme işaretli kelimeyi (Taşlıyamaç'tan) çekirdekte arar."""
    for kelime in re.findall(r"(\w+)['’]\w+", soru):
        try:
            yer, sure = cekirdek.yerlesim_bul(kelime)
        except cekirdek.BulunamadiHatasi:
            continue
        adim(f"çekirdek /arac/yerlesim-bul çağrıldı ({sure} ms): {kelime} -> {yer['id']}")
        return yer
    raise CozumlemeHatasi(f'Yerleşim bulunamadı. Örnek: "{ORNEK_SORU}"')


def coz(soru: str, adim) -> dict:
    yer = yerlesim_bul(soru, adim)
    return {"kaynak": yer["id"], "kaynak_ad": yer["ad"], "arac": arac_bul(soru),
            "saat": saat_bul(soru), "yontem": "kural"}
