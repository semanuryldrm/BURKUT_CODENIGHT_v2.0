"""Yol ve harita uçları.  Sorumlu: Ertuğrul

GET /yollar        -> #11 (durum, tip, hava_bolgesi; geçersiz değer 400)
GET /yollar/{id}   -> #11 (yoksa 404)
GET /harita        -> #13 (tüm yerleşimler + yollar, uç koordinatlarıyla)
GET /rota          -> #32 (kaynak, arac, saat; en yakın hastaneye rota)
"""
from fastapi import APIRouter, Depends

from app.analiz.rota import GECEBILDIGI_DURUMLAR, rota_bul
from app.common import (
    DURUMLAR, HAVA_BOLGELERI, TIPLER, gecerli_mi, get_yerlesim_or_404, get_yol_or_404, saat_coz,
)
from app.db import get_db, satirlar

router = APIRouter(tags=["yollar"])

# yollar tablosunda uçların yalnızca id'si var. Adlarını almak için yerlesimler
# tablosuna iki kez bağlanırız: b = başlangıç yerleşimi, s = bitiş (son) yerleşimi.
YOL_SORGUSU = """
SELECT y.*, b.ad AS baslangic_ad, s.ad AS bitis_ad
FROM yollar y
JOIN yerlesimler b ON b.id = y.baslangic
JOIN yerlesimler s ON s.id = y.bitis
"""


@router.get("/yollar")
def yollari_listele(
    durum: str | None = None,
    tip: str | None = None,
    hava_bolgesi: str | None = None,
    db=Depends(get_db),
):
    """Yolları listeler. Filtreler isteğe bağlıdır ve birlikte kullanılabilir (VE)."""
    gecerli_mi(durum, DURUMLAR, "durum")
    gecerli_mi(tip, TIPLER, "tip")
    gecerli_mi(hava_bolgesi, HAVA_BOLGELERI, "hava_bolgesi")

    kosullar, degerler = [], []
    if durum is not None:
        kosullar.append("y.durum = ?")
        degerler.append(durum)
    if tip is not None:
        kosullar.append("y.tip = ?")
        degerler.append(tip)
    if hava_bolgesi is not None:
        kosullar.append("y.hava_bolgesi = ?")
        degerler.append(hava_bolgesi)

    sql = YOL_SORGUSU
    if kosullar:
        sql += " WHERE " + " AND ".join(kosullar)
    sql += " ORDER BY y.id"
    return satirlar(db.execute(sql, degerler).fetchall())


@router.get("/yollar/{yol_id}")
def yol_getir(yol_id: str, db=Depends(get_db)):
    """Tek yolu uç yerleşim adlarıyla döner; yoksa 404."""
    get_yol_or_404(db, yol_id)
    return dict(db.execute(YOL_SORGUSU + " WHERE y.id = ?", (yol_id,)).fetchone())


@router.get("/harita")
def harita_verisi(db=Depends(get_db)):
    """Haritayı tek istekle çizmek için tüm yerleşimler ve uç koordinatlarıyla tüm yollar."""
    yerlesimler = db.execute("SELECT * FROM yerlesimler ORDER BY id").fetchall()
    yollar = db.execute(
        """
        SELECT y.*, b.ad AS baslangic_ad, b.lat AS baslangic_lat, b.lon AS baslangic_lon,
                    s.ad AS bitis_ad,     s.lat AS bitis_lat,     s.lon AS bitis_lon
        FROM yollar y
        JOIN yerlesimler b ON b.id = y.baslangic
        JOIN yerlesimler s ON s.id = y.bitis
        ORDER BY y.id
        """
    ).fetchall()
    return {"yerlesimler": satirlar(yerlesimler), "yollar": satirlar(yollar)}


@router.get("/rota")
def en_yakin_hastaneye_rota(kaynak: str, arac: str, saat: str | None = None, db=Depends(get_db)):
    """Kaynaktan en düşük maliyetli hastaneye rota. arac: standart | 4x4, saat: 0-23.

    Saat verilmezse yolların elle girilen durumu kullanılır.
    """
    gecerli_mi(arac, set(GECEBILDIGI_DURUMLAR), "arac")
    saat_no = saat_coz(saat)
    get_yerlesim_or_404(db, kaynak)
    return rota_bul(db, kaynak, arac, saat_no)
