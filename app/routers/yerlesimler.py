"""Yerleşim uçları.  Sorumlu: İlayda

GET /yerlesimler        -> #5 (ilce, tur, sirala=rakim|nufus, yon=asc|desc)
GET /yerlesimler/{id}   -> #7 (bağlı yollar + komşular, yoksa 404)
"""
import sqlite3

from fastapi import APIRouter, Depends

from app.common import TURLER, gecerli_mi, get_yerlesim_or_404
from app.db import get_db, satirlar

router = APIRouter(prefix="/yerlesimler", tags=["yerlesimler"])

# Dışarıdan gelen `sirala` değeri -> tablodaki gerçek sütun adı.
# Sütun adı SQL'e ? ile verilemez; bu sözlük sayesinde SQL'e sadece bizim
# yazdığımız adlar girer (SQL injection olmaz).
SIRALAMA = {"rakim": "rakim_m", "nufus": "nufus"}
YONLER = {"asc", "desc"}


@router.get("")
def yerlesimleri_listele(
    ilce: str | None = None,
    tur: str | None = None,
    sirala: str | None = None,
    yon: str = "asc",
    db: sqlite3.Connection = Depends(get_db),
):
    """Yerleşimleri listeler. İlçe/tür filtresi ve rakım/nüfus sıralaması isteğe bağlıdır."""
    gecerli_mi(tur, TURLER, "tur")
    gecerli_mi(sirala, set(SIRALAMA), "sirala")
    gecerli_mi(yon, YONLER, "yon")

    kosullar, degerler = [], []
    if ilce:
        kosullar.append("ilce = ?")
        degerler.append(ilce)
    if tur:
        kosullar.append("tur = ?")
        degerler.append(tur)

    sql = "SELECT * FROM yerlesimler"
    if kosullar:
        sql += " WHERE " + " AND ".join(kosullar)

    if sirala:
        sutun = SIRALAMA[sirala]
        # "sutun IS NULL" dolu satırda 0, boşta 1 verir: nüfusu olmayan merkezler
        # artan sıralamada da azalan sıralamada da sona kalır.
        sql += f" ORDER BY {sutun} IS NULL, {sutun} {yon}, id"
    else:
        sql += " ORDER BY tur DESC, id"  # önce merkezler, sonra köyler

    return satirlar(db.execute(sql, degerler))


@router.get("/{yerlesim_id}")
def yerlesim_detayi(yerlesim_id: str, db: sqlite3.Connection = Depends(get_db)):
    """Tek yerleşim + ona bağlı yollar + bu yollarla gidilen komşu yerleşimler."""
    yerlesim = get_yerlesim_or_404(db, yerlesim_id)

    # Yollar çift yönlü: yerleşim yolun başında da sonunda da olabilir.
    # yerlesimler tablosu iki kez bağlanır: b = başlangıç ucu, s = bitiş ucu.
    bagli_yollar = satirlar(
        db.execute(
            """
            SELECT y.*, b.ad AS baslangic_ad, s.ad AS bitis_ad
            FROM yollar y
            JOIN yerlesimler b ON b.id = y.baslangic
            JOIN yerlesimler s ON s.id = y.bitis
            WHERE y.baslangic = ? OR y.bitis = ?
            ORDER BY y.id
            """,
            (yerlesim_id, yerlesim_id),
        )
    )

    # Komşu = yolun diğer ucu.
    komsular = []
    for yol in bagli_yollar:
        diger_uc = "bitis" if yol["baslangic"] == yerlesim_id else "baslangic"
        komsular.append(
            {
                "id": yol[diger_uc],
                "ad": yol[diger_uc + "_ad"],
                "yol_id": yol["id"],
                "durum": yol["durum"],
            }
        )

    return {**yerlesim, "bagli_yollar": bagli_yollar, "komsular": komsular}
