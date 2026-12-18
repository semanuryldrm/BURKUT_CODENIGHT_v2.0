"""Karar destek uçları (ekstra özellikler). Hesap: app/analiz/karar.py

GET /karar/kureme-onceligi?saat=03&arac=4x4   kapalı yollar, açılırsa kurtarılan köy/nüfus sırasıyla
GET /karar/en-erken-cikis?kaynak=K03&arac=4x4&saat=03   hastaneye ulaşılabilen ilk saat
GET /karar/ulasilabilirlik                    16 köy x 24 saat tablo (standart / 4x4 / yok)

Arayüz bu uçları anahtarsız kullanır. Ajan aynı hesapları /arac/* altında anahtarla çağırır
(app/routers/arac.py).
"""
import sqlite3

from fastapi import APIRouter, Depends

from app.analiz import karar
from app.analiz.gerekce import gerekce_hesapla
from app.analiz.rota import GECEBILDIGI_DURUMLAR, rota_bul
from app.common import gecerli_mi, get_yerlesim_or_404, hata_400, saat_coz
from app.db import get_db

router = APIRouter(prefix="/karar", tags=["karar destek"])


def _arac(arac: str | None, varsayilan: str = "4x4") -> str:
    arac = arac or varsayilan
    gecerli_mi(arac, set(GECEBILDIGI_DURUMLAR), "arac")
    return arac


def kureme_hesapla(db: sqlite3.Connection, saat: int | None, arac: str) -> dict:
    ad = karar.adlar(db)
    sonuc = karar.kureme_onceligi(karar.yollar_saatte(db, saat), karar.hastaneler(db), karar.koyler(db), arac)
    for o in sonuc["oneriler"]:
        o["baslangic_ad"], o["bitis_ad"] = ad[o["baslangic"]], ad[o["bitis"]]
        o["kurtarilan_koy_adlari"] = [ad[k] for k in o["kurtarilan_koyler"]]
    sonuc["ulasimsiz_koy_adlari"] = [ad[k] for k in sonuc["ulasimsiz_koyler"]]
    sonuc["saat"] = saat
    return sonuc


def en_erken_hesapla(db: sqlite3.Connection, kaynak: str, arac: str, saat: int) -> dict:
    yer = get_yerlesim_or_404(db, kaynak)
    sonuc = karar.en_erken_cikis(karar.saatlik_yollar(db), karar.hastaneler(db), kaynak, arac, saat)
    sonuc["hedef_ad"] = karar.adlar(db).get(sonuc["hedef"])
    # Başlangıç saatinde neden çıkılamıyor: rota motorunun gerekçesi (aynı kurallar).
    simdi = rota_bul(db, kaynak, arac, saat)
    sonuc["simdi_gerekce"] = gerekce_hesapla(db, simdi, kaynak, arac, saat) if simdi["sonuc"] != "ULAŞILDI" else []
    return {**sonuc, "kaynak": kaynak, "kaynak_ad": yer["ad"], "arac": arac, "baslangic_saat": saat}


@router.get("/kureme-onceligi")
def kureme_onceligi(saat: str | None = None, arac: str | None = None, db: sqlite3.Connection = Depends(get_db)):
    """Saat verilmezse yolların elle girilen durumu kullanılır. Araç varsayılanı 4x4 (ambulans)."""
    return kureme_hesapla(db, saat_coz(saat), _arac(arac))


@router.get("/en-erken-cikis")
def en_erken_cikis(kaynak: str | None = None, arac: str | None = None, saat: str | None = None,
                   db: sqlite3.Connection = Depends(get_db)):
    if not kaynak:
        hata_400("kaynak gerekli (yerleşim id'si, ör. K03)")
    baslangic = saat_coz(saat)
    return en_erken_hesapla(db, kaynak, _arac(arac), 0 if baslangic is None else baslangic)


@router.get("/ulasilabilirlik")
def ulasilabilirlik(db: sqlite3.Connection = Depends(get_db)):
    satirlar = karar.ulasilabilirlik(karar.saatlik_yollar(db), karar.hastaneler(db), karar.koyler(db))
    return {
        "koyler": satirlar,
        "saatlik_ulasimsiz_nufus": [
            sum(k["nufus"] or 0 for k in satirlar if k["saatler"][s]["seviye"] == "yok") for s in karar.SAATLER
        ],
    }


@router.get("/alternatif-rota")
def alternatif_rota(kaynak: str | None = None, arac: str | None = None, saat: str | None = None,
                    db: sqlite3.Connection = Depends(get_db)):
    """En iyi rotadaki bir yol kapanırsa kullanılacak ikinci en iyi rota (yoksa null)."""
    if not kaynak:
        hata_400("kaynak gerekli (yerleşim id'si, ör. K06)")
    get_yerlesim_or_404(db, kaynak)
    alt = karar.alternatif_rota(karar.yollar_saatte(db, saat_coz(saat)), karar.hastaneler(db), kaynak, _arac(arac))
    if alt:
        alt["hedef_ad"] = karar.adlar(db).get(alt["hedef"])
    return {"kaynak": kaynak, "alternatif": alt}
