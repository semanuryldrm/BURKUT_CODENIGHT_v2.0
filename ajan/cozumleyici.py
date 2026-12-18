"""Soru çözümleyici: doğal dil soru -> {kaynak, arac, saat}.  Sorumlu: Ertuğrul (#51)

İki yöntem:
  llm   : ANTHROPIC_API_KEY varsa Claude soruyu yapılandırılmış çıktıya çevirir.
  kural : anahtar yoksa ya da Claude hata verirse düzenli ifadelerle çözümlenir.

Her iki yöntemde de yerleşimin id'si çekirdekten (/arac/yerlesim-bul) alınır.
Yapay zekâ id, maliyet ya da durum üretmez; yalnızca "hangi yer, hangi araç, saat kaç"
sorusunu cevaplar (ister 3.3).
"""
import difflib
import os
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from typing import Literal

from pydantic import BaseModel

from ajan import cekirdek

ORNEK_SORU = "Saat 10:00'da Taşlıyamaç'tan ambulans çıkarsa hangi hastaneye gider, hangi yoldan?"
CLAUDE_MODELI = "claude-opus-5-5"

ARAC_4X4 = ("ambulans", "4x4", "arazi", "cip", "jip")
ARAC_STANDART = ("araba", "otomobil", "standart", "binek")

# Yerleşim adı ararken denenmeyecek kelimeler (sadeleştirilmiş hâlleriyle)
DURAK = {"saat", "sabah", "ogle", "oglen", "ogleden", "sonra", "aksam", "gece", "hangi", "hastane",
         "hastaneye", "yoldan", "gider", "gidilir", "cikarsa", "cikar", "olursa", "nasil", "nereye",
         "yakin", "rota", "icin", "eger", "erken", "zaman", "kacta", "cikabilir", "gidebilir",
         *ARAC_4X4, *ARAC_STANDART}
# Taşlıyamaç'tan, Gölkenarından... -> kök
HAL_EKLERI = ("ndan", "nden", "dan", "den", "tan", "ten", "daki", "deki", "da", "de", "ta", "te", "ya", "ye")


TURKIYE = timezone(timedelta(hours=3))  # Türkiye yıl boyu UTC+3 (konteynerde tzdata gerekmez)
KOD = re.compile(r"\b([A-Za-z]{1,3}\d{1,2})\b")  # K06, k6, Y18 gibi kodlar


def varsayilan_saat() -> int:
    """Soruda saat yoksa kullanılan saat: Türkiye'de şu anki saat (0-23)."""
    return datetime.now(TURKIYE).hour


class CozumlemeHatasi(Exception):
    """Sorudan yerleşim ya da saat çıkarılamadı (ajan 400 döner)."""


def sadelestir(metin: str) -> str:
    """Büyük/küçük harf ve Türkçe karakter farkını kaldırır: "Taşlıyamaç" -> "taslıyamac" -> "taslıyamac"."""
    metin = unicodedata.normalize("NFD", metin.lower())
    return "".join(h for h in metin if unicodedata.category(h) != "Mn").replace("ı", "i")


# ---------- Kural tabanlı ----------

def saat_bul(soru: str) -> int | None:
    """ "10:00", "saat 10", "sabah 7", "öğlen", "öğleden sonra 3", "akşam 8", "gece 23" -> 0-23.
    Saat geçmiyorsa None (çekirdek elle girilen yol durumlarını kullanır)."""
    metin = sadelestir(soru)
    zaman = re.search(r"\b(sabah|ogleden sonra|oglen|ogle|aksam|gece)\b(?:\s+saat)?(?:\s+(\d{1,2})\b)?", metin)
    sayi = re.search(r"\b(\d{1,2})[:.]\d{2}\b", metin) or re.search(r"\bsaat\s+(\d{1,2})\b", metin)

    if sayi:
        saat = int(sayi.group(1))
    elif zaman and zaman.group(2):
        saat = int(zaman.group(2))
    elif zaman and zaman.group(1) in ("oglen", "ogle"):
        return 12
    else:
        return None

    donem = zaman.group(1) if zaman else None
    if donem in ("aksam", "ogleden sonra") and saat < 12:
        saat += 12  # akşam 8 -> 20
    elif donem == "gece" and 6 <= saat <= 12:
        saat = (saat + 12) % 24  # gece 11 -> 23, gece 12 -> 0; gece 2 -> 2

    if not 0 <= saat <= 23:
        raise CozumlemeHatasi(f"Saat 0-23 arası olmalı, soruda {saat} geçiyor")
    return saat


def arac_bul(soru: str) -> str:
    """ambulans / 4x4 / arazi -> 4x4; araba / otomobil -> standart; belirtilmezse standart."""
    metin = sadelestir(soru)
    return "4x4" if any(re.search(rf"\b{k}", metin) for k in ARAC_4X4) else "standart"


def yerlesim_adaylari(soru: str) -> list[str]:
    """Sorudaki olası yerleşim adları, en olasıdan başlayarak.
    1) kesme işaretli kelimeler (Taşlıyamaç'tan), 2) büyük harfli kelime çiftleri ve kelimeler,
    3) diğer uzun kelimeler. Her birinin hal eki atılmış hâli de denenir."""
    soru = soru.replace("’", "'")
    kodlar = [k.upper() for k in KOD.findall(soru) if k.lower() != "4x4"]  # "K09" gibi yerleşim kodu
    kelimeler = re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)?", soru)
    kesmeli = [k.split("'")[0] for k in kelimeler if "'" in k]
    duz = [k.split("'")[0] for k in kelimeler]
    buyuk = [k for k in duz if k[0].isupper()]
    ciftler = [f"{a} {b}" for a, b in zip(duz, duz[1:]) if a[0].isupper() and b[0].isupper()]
    digerleri = [k for k in duz if len(k) >= 4]

    adaylar = list(kodlar)
    for kelime in kesmeli + ciftler + buyuk + digerleri:
        if sadelestir(kelime) in DURAK:
            continue
        adaylar.append(kelime)
        sade = sadelestir(kelime)
        for ek in HAL_EKLERI:
            if sade.endswith(ek) and len(kelime) - len(ek) >= 3:
                adaylar.append(kelime[: -len(ek)])
                break
    return list(dict.fromkeys(adaylar))  # sırayı koruyarak tekrarları at


def benziyor_mu(aday: str, ad: str, kod: str | None = None) -> bool:
    """Çekirdeğin "en yakın ad" eşleşmesi alakasız bir kelimeye yer döndürmesin diye kontrol.
    Yerleşim koduyla sorulduysa ("K09") kod eşleşmesi yeterlidir."""
    if kod is not None and aday.upper() == kod.upper():
        return True
    a, b = sadelestir(aday), sadelestir(ad)
    return a == b or a in b.split() or difflib.SequenceMatcher(None, a, b).ratio() >= 0.8


def yerlesim_bul(adaylar: list[str], adim) -> dict:
    for aday in adaylar[:8]:  # çekirdeğe en fazla 8 istek
        try:
            yer, sure = cekirdek.yerlesim_bul(aday)
        except cekirdek.BulunamadiHatasi:
            continue
        if benziyor_mu(aday, yer["ad"], yer.get("id")):
            adim(f"çekirdek /arac/yerlesim-bul çağrıldı ({sure} ms): {aday} -> {yer['id']} {yer['ad']}")
            return yer
    raise CozumlemeHatasi(f'Yerleşim bulunamadı. Soruda bir köy ya da ilçe adı geçmeli. Örnek: "{ORNEK_SORU}"')


def kural_coz(soru: str, adim) -> dict:
    yer = yerlesim_bul(yerlesim_adaylari(soru), adim)
    return {"kaynak": yer["id"], "kaynak_ad": yer["ad"], "arac": arac_bul(soru),
            "saat": saat_bul(soru), "yontem": "kural"}


# ---------- Claude (isteğe bağlı) ----------

class ClaudeCozumu(BaseModel):
    yerlesim: str | None
    arac: Literal["standart", "4x4"]
    saat: int | None


CLAUDE_TALIMATI = (
    "Bitlis'teki kış yolu sorularını çözümle. Sorudaki çıkış yerleşiminin adını yazıldığı gibi, "
    "ekleri atarak ver (Taşlıyamaç'tan -> Taşlıyamaç). Araç: ambulans, 4x4, arazi aracı -> 4x4; "
    "araba, otomobil ya da belirtilmemişse -> standart. Saat 0-23 tamsayı (akşam 8 -> 20, gece 11 -> 23); "
    "soruda saat yoksa null. Emin olmadığın alanı uydurma, null bırak."
)


def claude_coz(soru: str, adim) -> dict:
    import anthropic  # yalnızca anahtar varsa gerekir

    istemci = anthropic.Anthropic(timeout=20, max_retries=1)
    yanit = istemci.messages.parse(
        model=CLAUDE_MODELI,
        max_tokens=300,
        system=CLAUDE_TALIMATI,
        messages=[{"role": "user", "content": soru}],
        output_format=ClaudeCozumu,
        output_config={"effort": "low"},
    )
    c = yanit.parsed_output
    if c is None or not c.yerlesim:
        raise ValueError("yerleşim çıkarılamadı")
    if c.saat is not None and not 0 <= c.saat <= 23:
        raise ValueError(f"geçersiz saat {c.saat}")
    yer = yerlesim_bul([c.yerlesim], adim)
    return {"kaynak": yer["id"], "kaynak_ad": yer["ad"], "arac": c.arac, "saat": c.saat, "yontem": "llm"}


def coz(soru: str, adim) -> dict:
    """Anahtar varsa Claude, yoksa ya da hata verirse kural tabanlı çözümleyici.
    Çekirdeğe ulaşılamazsa CekirdekHatasi yukarı geçer (503)."""
    if os.environ.get("ANTHROPIC_API_KEY"):
        try:
            return claude_coz(soru, adim)
        except cekirdek.CekirdekHatasi:
            raise
        except Exception as e:  # ağ hatası, kota, beklenmeyen çıktı... ajan çökmez
            adim(f"Claude çözümleyemedi ({type(e).__name__}: {str(e)[:80]}), kural tabanlıya geçildi")
    return kural_coz(soru, adim)
