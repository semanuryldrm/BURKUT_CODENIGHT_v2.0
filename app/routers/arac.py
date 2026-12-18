"""Ajan araçları (ister 3.2).  Sorumlu: İlayda (#48)

Ajan servisi (Ertuğrul) çekirdeği bu uçlarla "araç" olarak çağırır. Hepsi
X-Servis-Anahtari ister (app/guvenlik.py, ister 3.1); anahtar yoksa/yanlışsa 401.

GET /arac/yerlesim-bul?ad=taslıyamac
    -> {"id": "K06", "ad": "Taşlıyamaç", "tur": "koy", ..., "eslesme": "tam" | "yakın"}  ya da 404
GET /arac/rota?kaynak=K06&arac=4x4&saat=10
    -> {"sonuc", "hedef", "hedef_ad", "maliyet", "yollar", "guzergah",
        "gerekce": [{"yol_id", "durum", "skor", "etkenler", "manuel_durum", "neden", ...}],
        "hava_verisi": "güncel" | "son bilinen", "hava_zamani", ...}

Sayıların hepsi motorlardan gelir (rota_bul, tum_yollar_risk); bu dosya hesap yapmaz.
"""
import difflib
import re
import sqlite3

from fastapi import APIRouter, Depends

from app.analiz.gerekce import gerekce_hesapla
from app.analiz.rota import GECEBILDIGI_DURUMLAR, rota_bul
from app.common import gecerli_mi, get_yerlesim_or_404, hata_400, hata_404, saat_coz
from app.db import get_db
from app.guvenlik import servis_anahtari_dogrula
from app.hava_kaynagi import hava_hazirla
from app.routers.karar import en_erken_hesapla, kureme_hesapla

router = APIRouter(
    prefix="/arac", tags=["ajan araçları"], dependencies=[Depends(servis_anahtari_dogrula)]
)

# Türkçe harfleri ASCII karşılığına çevirir; I ve İ ikisi de "i" olur (ı -> i ile tutarlı).
TURKCE = str.maketrans("şŞıIİçÇğĞöÖüÜâÂîÎûÛ", "ssiiiccggoouuaaiiuu")
YAKINLIK_ESIGI = 0.75  # difflib benzerliği; altı "bulunamadı" sayılır


def normalize(metin: str) -> str:
    """Türkçe harfleri sadeleştirir, küçültür, harf/rakam/boşluk dışını atar.
    "TAŞLIYAMAÇ" -> "tasliyamac",  "Taşlıyamaç'tan" -> "tasliyamactan"."""
    sade = metin.translate(TURKCE).lower()
    return re.sub(r"[^a-z0-9 ]", "", sade).strip()


def yerlesim_bul(yerlesimler: list[dict], ad: str) -> tuple[dict | None, str | None]:
    """Saf fonksiyon. Dönüş: (yerleşim, "tam" | "yakın") ya da (None, None).

    Sıra: id ("K06") -> tam ad -> ekli yazım ("Taşlıyamaç'tan", "Mutki'ye")
    ya da adın bir kelimesi ("Bitlis" -> "Bitlis Merkez") -> en yakın ad (yazım hatası).
    """
    aranan = normalize(ad)
    if not aranan:
        return None, None
    adlar = {normalize(y["ad"]): y for y in yerlesimler}

    for y in yerlesimler:
        if y["id"].lower() == aranan.replace(" ", ""):
            return y, "tam"
    if aranan in adlar:
        return adlar[aranan], "tam"

    # Türkçe ekler: aranan metin bir adla başlıyorsa en uzun eşleşen ad seçilir.
    ekli = [a for a in adlar if aranan.startswith(a)]
    if ekli:
        return adlar[max(ekli, key=len)], "yakın"
    # Çok kelimeli adlar: "bitlis" -> "bitlis merkez"
    kelime = [a for a in adlar if aranan in a.split()]
    if len(kelime) == 1:
        return adlar[kelime[0]], "yakın"

    yakin = difflib.get_close_matches(aranan, list(adlar), n=1, cutoff=YAKINLIK_ESIGI)
    if yakin:
        return adlar[yakin[0]], "yakın"
    return None, None


@router.get("/yerlesim-bul")
def yerlesim_bul_ucu(ad: str | None = None, db: sqlite3.Connection = Depends(get_db)):
    """Yerleşimi adından bulur: Türkçe harf ve büyük/küçük harf farkı önemsiz, yazım hatası tolere edilir."""
    if ad is None or not normalize(ad):
        hata_400("ad gerekli (ör. ?ad=Taşlıyamaç)")
    yerlesimler = [dict(r) for r in db.execute("SELECT * FROM yerlesimler ORDER BY id")]
    bulunan, eslesme = yerlesim_bul(yerlesimler, ad)
    if bulunan is None:
        hata_404(f"Yerleşim bulunamadı: {ad}")
    return {**bulunan, "eslesme": eslesme}


@router.get("/rota")
def rota_araci(
    kaynak: str | None = None,
    arac: str | None = None,
    saat: str | None = None,
    db: sqlite3.Connection = Depends(get_db),
):
    """Kaynaktan en yakın hastaneye rota + gerekçe + hava verisinin tazeliği."""
    if not kaynak:
        hata_400("kaynak gerekli (yerleşim id'si, ör. K06)")
    if not arac:
        hata_400("arac gerekli: standart veya 4x4")
    gecerli_mi(arac, set(GECEBILDIGI_DURUMLAR), "arac")
    saat_no = saat_coz(saat)  # 5, 05, 05:00; geçersizse 400
    if saat_no is None:
        hata_400("saat gerekli (ör. 10 veya 10:00)")
    yer = get_yerlesim_or_404(db, kaynak)

    # 3.5: önce hava servisinden o saatin verisi (olmazsa son bilinen veri), sonra risk ve rota.
    hava = hava_hazirla(db, saat_no)
    rota = rota_bul(db, kaynak, arac, saat_no)
    return {
        **rota,
        "gerekce": gerekce_hesapla(db, rota, kaynak, arac, saat_no),
        "hava_verisi": hava["hava_verisi"],
        "hava_zamani": hava["hava_zamani"],
        "kaynak": kaynak,
        "kaynak_ad": yer["ad"],
        "arac": arac,
        "saat": saat_no,
    }


# ---------- Karar destek araçları (ekstra): ajan "ne zaman" ve "önce hangi yol" sorularında çağırır ----------

@router.get("/en-erken-cikis")
def en_erken_araci(kaynak: str | None = None, arac: str | None = None, saat: str | None = None,
                   db: sqlite3.Connection = Depends(get_db)):
    """Verilen saatten itibaren hastaneye ulaşılabilen ilk saat + o saatteki rota + şu anki gerekçe."""
    if not kaynak:
        hata_400("kaynak gerekli (yerleşim id'si, ör. K03)")
    if not arac:
        hata_400("arac gerekli: standart veya 4x4")
    gecerli_mi(arac, set(GECEBILDIGI_DURUMLAR), "arac")
    saat_no = saat_coz(saat)
    if saat_no is None:
        hata_400("saat gerekli (ör. 03 veya 03:00)")
    hava = hava_hazirla(db, saat_no)
    return {**en_erken_hesapla(db, kaynak, arac, saat_no),
            "hava_verisi": hava["hava_verisi"], "hava_zamani": hava["hava_zamani"]}


@router.get("/kureme-onceligi")
def kureme_araci(arac: str | None = None, saat: str | None = None, db: sqlite3.Connection = Depends(get_db)):
    """Kapalı yollar, açılırsa kurtarılan köy ve nüfusa göre sıralı."""
    arac = arac or "4x4"
    gecerli_mi(arac, set(GECEBILDIGI_DURUMLAR), "arac")
    saat_no = saat_coz(saat)
    if saat_no is None:
        hata_400("saat gerekli (ör. 03 veya 03:00)")
    hava = hava_hazirla(db, saat_no)
    return {**kureme_hesapla(db, saat_no, arac),
            "hava_verisi": hava["hava_verisi"], "hava_zamani": hava["hava_zamani"]}
