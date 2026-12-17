"""En yakın hastaneye rota (Modül 2, ister 2.3).  Sorumlu: Ertuğrul (#31, #32)

Graf: yerleşimler düğüm, yollar çift yönlü kenar.
Araç: standart yalnız açık yoldan, 4x4 açık ve riskli yoldan geçer. Kapalı yoldan kimse geçemez.
Maliyet: uzunluk_km toplamı; riskli yolda uzunluk x 1,5.
Yöntem: kaynaktan Dijkstra. Kuyruktan hep en ucuz yerleşim çıkar, bu yüzden
çıkan ilk hastane en düşük maliyetli hastanedir ve arama orada biter.
"""
import heapq
import sqlite3
from collections import defaultdict

try:
    from app.analiz.risk import tum_yollar_risk
except ModuleNotFoundError:  # İlayda'nın risk motoru (#29) gelene kadar elle girilen durum kullanılır
    tum_yollar_risk = None

GECEBILDIGI_DURUMLAR = {
    "standart": {"acik"},
    "4x4": {"acik", "riskli"},
}
RISKLI_KATSAYI = 1.5


def yol_maliyeti(yol: dict) -> float:
    return yol["uzunluk_km"] * (RISKLI_KATSAYI if yol["durum"] == "riskli" else 1)


def en_yakin_hastane(graf_yollari: list[dict], hastaneler: set[str], kaynak: str, arac: str) -> dict:
    """Saf fonksiyon, veritabanı gerektirmez.

    graf_yollari: {"id", "baslangic", "bitis", "uzunluk_km", "durum"} sözlükleri.
    """
    # 1) Aracın geçebildiği yollardan komşuluk listesi: {yerleşim: [(komşu, yol), ...]}
    graf = defaultdict(list)
    for yol in graf_yollari:
        if yol["durum"] in GECEBILDIGI_DURUMLAR[arac]:
            graf[yol["baslangic"]].append((yol["bitis"], yol))
            graf[yol["bitis"]].append((yol["baslangic"], yol))

    # 2) Dijkstra
    en_iyi = {kaynak: 0}  # yerleşim -> şu ana kadar bulunan en düşük maliyet
    onceki = {}           # yerleşim -> (önceki yerleşim, gelinen yolun id'si)
    kuyruk = [(0, kaynak)]
    while kuyruk:
        maliyet, yer = heapq.heappop(kuyruk)
        if maliyet > en_iyi[yer]:
            continue  # bu yerleşime daha ucuz bir yol zaten bulundu
        if yer in hastaneler:
            yollar, guzergah = _geri_izle(onceki, kaynak, yer)
            return {"sonuc": "ULAŞILDI", "hedef": yer, "maliyet": maliyet,
                    "yollar": yollar, "guzergah": guzergah}
        for komsu, yol in graf[yer]:
            yeni = maliyet + yol_maliyeti(yol)
            if yeni < en_iyi.get(komsu, float("inf")):
                en_iyi[komsu] = yeni
                onceki[komsu] = (yer, yol["id"])
                heapq.heappush(kuyruk, (yeni, komsu))

    return {"sonuc": "ULAŞILAMAZ", "hedef": None, "maliyet": None, "yollar": [], "guzergah": []}


def _geri_izle(onceki: dict, kaynak: str, hedef: str) -> tuple[list[str], list[str]]:
    """Hedeften kaynağa geri yürür; yolları ve yerleşimleri kaynaktan hedefe doğru döner."""
    yollar, guzergah = [], [hedef]
    while guzergah[-1] != kaynak:
        onceki_yer, yol_id = onceki[guzergah[-1]]
        yollar.append(yol_id)
        guzergah.append(onceki_yer)
    return yollar[::-1], guzergah[::-1]


def rota_bul(db: sqlite3.Connection, kaynak: str, arac: str, saat: int | None) -> dict:
    """Veritabanındaki yollarla rotayı hesaplar.

    saat verilirse yolların o saatteki risk durumu, verilmezse elle girilen durumu kullanılır.
    """
    yollar = [dict(r) for r in db.execute("SELECT * FROM yollar")]
    if saat is not None and tum_yollar_risk is not None:
        durumlar = {r["yol_id"]: r["durum"] for r in tum_yollar_risk(db, saat)}
        for yol in yollar:
            yol["durum"] = durumlar[yol["id"]]

    adlar = {r["id"]: r["ad"] for r in db.execute("SELECT id, ad FROM yerlesimler")}
    hastaneler = {r["id"] for r in db.execute("SELECT id FROM yerlesimler WHERE hastane = 1")}
    rota = en_yakin_hastane(yollar, hastaneler, kaynak, arac)
    return {**rota, "hedef_ad": adlar.get(rota["hedef"])}
