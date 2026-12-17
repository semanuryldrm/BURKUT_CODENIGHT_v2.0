"""Rota gerekçesi (ister 3.2, plan bölüm 3).  Sorumlu: İlayda (#49)

Rotanın neden böyle çıktığını yol yol açıklar. Kural:

ULAŞILDI
  - rotadaki her riskli yol (maliyeti x1,5 sayıldı)
  - rotadaki yerleşimlere bağlı olup aracın GEÇEMEDİĞİ yollar
    (kapalı -> hiçbir araç; riskli -> standart araç geçemez)
ULAŞILAMAZ
  - kaynaktan geçilebilir yollarla ulaşılan bölgenin SINIRINDAKİ geçilemeyen yollar,
    yani köyü hastaneden koparan yollar (bir ucu bölgede, diğer ucu dışarıda)

Her madde: {"yol_id", "durum", "skor", "etkenler", "manuel_durum", "hesaplanan_durum", "neden"}.
Sayıların hepsi risk motorundan (tum_yollar_risk) gelir; burada hiçbir sayı üretilmez.
"neden" şablon metindir, ör.:
  "Y12 kapalı: elle kapatılmış (hava skoru 4: kar +2, rüzgâr +1, stabilize +1), bu yüzden kullanılmadı"
  "Y29 riskli (skor 3: kar +1, toprak +2), standart araç geçemez"

gerekce_uret saf fonksiyondur (DB gerekmez); gerekce_hesapla veritabanından okur.
"""
import sqlite3
from collections import defaultdict, deque

from app.analiz.risk import tum_yollar_risk
from app.analiz.rota import GECEBILDIGI_DURUMLAR

DURUM_ADI = {"acik": "açık", "riskli": "riskli", "kapali": "kapalı"}
# Metindeki sıra: önce hava etkenleri, sonra yolun kendisi (plan örneğiyle aynı).
ETKEN_ADI = {"kar": "kar", "ruzgar": "rüzgâr", "buzlanma": "buzlanma", "rakim": "rakım"}


def etken_metni(etkenler: dict, tip: str | None = None) -> str:
    """Puan veren etkenler: "kar +2, rüzgâr +1, stabilize +1". Hiçbiri yoksa "puan veren etken yok"."""
    parcalar = [f"{ad} +{etkenler[k]}" for k, ad in ETKEN_ADI.items() if etkenler.get(k)]
    if etkenler.get("tip"):
        parcalar.append(f"{tip or 'yol tipi'} +{etkenler['tip']}")
    return ", ".join(parcalar) or "puan veren etken yok"


def neden_metni(yol_id: str, risk: dict, tip: str | None, ek: str = "") -> str:
    """Tek yolun durum açıklaması. risk: tum_yollar_risk'in bu yol için satırı."""
    durum, manuel = risk["durum"], risk["manuel_durum"]
    etken = etken_metni(risk["etkenler"], tip)
    skor = risk["skor"]

    if durum == "kapali" and manuel == "kapali":
        metin = f"{yol_id} kapalı: elle kapatılmış (hava skoru {skor}: {etken})"
    elif durum == "riskli" and manuel == "riskli" and risk["hesaplanan_durum"] == "acik":
        metin = f"{yol_id} riskli: elle riskli girilmiş (hava skoru {skor}: {etken})"
    else:
        metin = f"{yol_id} {DURUM_ADI[durum]} (skor {skor}: {etken})"
    return metin + ek


def _madde(yol: dict, risk: dict, ek: str) -> dict:
    return {
        "yol_id": yol["id"],
        "durum": risk["durum"],
        "skor": risk["skor"],
        "etkenler": risk["etkenler"],
        "manuel_durum": risk["manuel_durum"],
        "hesaplanan_durum": risk["hesaplanan_durum"],
        "neden": neden_metni(yol["id"], risk, yol.get("tip"), ek),
    }


def _gecilemez_eki(durum: str, kullanilmadi: bool) -> str:
    if durum == "kapali":
        return ", bu yüzden kullanılmadı" if kullanilmadi else ", hiçbir araç geçemez"
    return ", standart araç geçemez"


def gerekce_uret(rota: dict, yollar: list[dict], riskler: list[dict], arac: str, kaynak: str) -> list[dict]:
    """Rota sonucunun gerekçe maddeleri.

    rota:    rota_bul / en_yakin_hastane sonucu ("sonuc", "yollar", "guzergah")
    yollar:  {"id", "baslangic", "bitis", "tip"} sözlükleri (tüm yollar)
    riskler: tum_yollar_risk(db, saat) çıktısı (rotayla aynı saat)
    """
    risk = {r["yol_id"]: r for r in riskler}
    gecer = GECEBILDIGI_DURUMLAR[arac]
    yol_bilgisi = {y["id"]: y for y in yollar}
    bagli = defaultdict(list)  # yerleşim -> ona bağlı yollar
    for y in yollar:
        bagli[y["baslangic"]].append(y)
        bagli[y["bitis"]].append(y)

    maddeler = []

    if rota["sonuc"] == "ULAŞILDI":
        # 1) Rotadaki riskli yollar, rota sırasıyla.
        for yol_id in rota["yollar"]:
            r = risk[yol_id]
            if r["durum"] == "riskli":
                maddeler.append(_madde(yol_bilgisi[yol_id], r, ", rotada uzunluğu ×1,5 sayıldı"))

        # 2) Rotadaki yerleşimlere bağlı, aracın geçemediği yollar.
        rotadaki = set(rota["yollar"])
        gecilemeyen = {
            y["id"]: y
            for yer in rota["guzergah"]
            for y in bagli[yer]
            if y["id"] not in rotadaki and risk[y["id"]]["durum"] not in gecer
        }
        for yol_id in sorted(gecilemeyen):
            r = risk[yol_id]
            maddeler.append(_madde(gecilemeyen[yol_id], r, _gecilemez_eki(r["durum"], kullanilmadi=True)))
        return maddeler

    # ULAŞILAMAZ: kaynaktan geçilebilir yollarla varılan bölge (BFS)...
    bolge, kuyruk = {kaynak}, deque([kaynak])
    while kuyruk:
        yer = kuyruk.popleft()
        for y in bagli[yer]:
            if risk[y["id"]]["durum"] in gecer:
                diger = y["bitis"] if y["baslangic"] == yer else y["baslangic"]
                if diger not in bolge:
                    bolge.add(diger)
                    kuyruk.append(diger)

    # ...ve sınırındaki geçilemeyen yollar: bir ucu bölgede, diğer ucu dışarıda.
    sinir = sorted(
        (y for y in yollar if (y["baslangic"] in bolge) != (y["bitis"] in bolge)),
        key=lambda y: y["id"],
    )
    for y in sinir:
        r = risk[y["id"]]
        maddeler.append(_madde(y, r, _gecilemez_eki(r["durum"], kullanilmadi=False)))
    return maddeler


def gerekce_hesapla(db: sqlite3.Connection, rota: dict, kaynak: str, arac: str, saat: int) -> list[dict]:
    """Veritabanından yolları ve o saatin risklerini okuyup gerekce_uret'i çağırır."""
    yollar = [dict(r) for r in db.execute("SELECT id, baslangic, bitis, tip FROM yollar")]
    return gerekce_uret(rota, yollar, tum_yollar_risk(db, saat), arac, kaynak)
