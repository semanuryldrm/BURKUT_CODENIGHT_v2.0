"""Karar destek (ekstra özellikler): kar küreme önceliği, en erken çıkış saati, 24 saatlik tablo.

Üç soru, hepsi mevcut motorlarla (tum_yollar_risk + en_yakin_hastane) cevaplanır; burada yeni
bir risk ya da maliyet kuralı yoktur:

1. Kar küreme önceliği: "Ekipleri önce hangi yola gönderelim?"
   Seçilen saatte kapalı olan her yol için: bu yol küreme ile açılırsa (durum -> acik)
   kaç köy ve kaç kişi yeniden bir hastaneye ulaşır, zaten ulaşan köylerin rota maliyeti
   toplamda ne kadar düşer? Yollar faydaya göre sıralanır.
2. En erken çıkış: şu an ulaşılamayan bir köyden, verilen saatten itibaren (senaryo günü
   içinde, 23:00'e kadar) hastaneye ulaşılabilen ilk saat.
3. Ulaşılabilirlik tablosu: 16 köy x 24 saat; her hücre "standart" (normal araç geçer),
   "4x4" (yalnız ambulans/4x4 geçer) ya da "yok" (hiçbir araç).

Saf fonksiyonlar (kureme_onceligi, en_erken_cikis, ulasilabilirlik) veritabanı istemez.
"""
import sqlite3

from app.analiz.risk import tum_yollar_risk
from app.analiz.rota import en_yakin_hastane

SAATLER = range(24)


# ---------- Veritabanından hazırlık ----------

def yollar_saatte(db: sqlite3.Connection, saat: int | None) -> list[dict]:
    """Tüm yollar; durum = o saatteki nihai durum (saat None ise elle girilen durum)."""
    yollar = [dict(r) for r in db.execute("SELECT * FROM yollar ORDER BY id")]
    if saat is not None:
        durumlar = {r["yol_id"]: r["durum"] for r in tum_yollar_risk(db, saat)}
        for yol in yollar:
            yol["durum"] = durumlar[yol["id"]]
    return yollar


def hastaneler(db: sqlite3.Connection) -> set[str]:
    return {r["id"] for r in db.execute("SELECT id FROM yerlesimler WHERE hastane = 1")}


def koyler(db: sqlite3.Connection) -> list[dict]:
    return [dict(r) for r in db.execute(
        "SELECT id, ad, ilce, nufus FROM yerlesimler WHERE tur = 'koy' ORDER BY id")]


def adlar(db: sqlite3.Connection) -> dict[str, str]:
    return {r["id"]: r["ad"] for r in db.execute("SELECT id, ad FROM yerlesimler")}


# ---------- 1. Kar küreme önceliği ----------

def _maliyetler(yollar, hastane, koy_listesi, arac) -> dict[str, float | None]:
    """Köy -> en yakın hastaneye maliyet (ulaşılamıyorsa None)."""
    return {k["id"]: en_yakin_hastane(yollar, hastane, k["id"], arac)["maliyet"] for k in koy_listesi}


def kureme_onceligi(yollar: list[dict], hastane: set[str], koy_listesi: list[dict], arac: str) -> dict:
    """Kapalı yolların her biri tek başına açılırsa kazanılan fayda, en faydalıdan başlayarak."""
    nufus = {k["id"]: k["nufus"] or 0 for k in koy_listesi}
    once = _maliyetler(yollar, hastane, koy_listesi, arac)
    ulasimsiz = sorted(k for k, m in once.items() if m is None)

    oneriler = []
    for yol in yollar:
        if yol["durum"] != "kapali":
            continue
        acilmis = [{**y, "durum": "acik"} if y["id"] == yol["id"] else y for y in yollar]
        sonra = _maliyetler(acilmis, hastane, koy_listesi, arac)
        kurtarilan = sorted(k for k in ulasimsiz if sonra[k] is not None)
        kazanc = sum(once[k] - sonra[k] for k in once if once[k] is not None and sonra[k] < once[k])
        oneriler.append({
            "yol_id": yol["id"],
            "baslangic": yol["baslangic"],
            "bitis": yol["bitis"],
            "uzunluk_km": yol["uzunluk_km"],
            "kurtarilan_koyler": kurtarilan,
            "kurtarilan_nufus": sum(nufus[k] for k in kurtarilan),
            "maliyet_kazanci": round(kazanc, 2),
        })

    # Önce kurtarılan nüfus, sonra rota kısalması; eşitlikte kısa yol (daha çabuk açılır).
    oneriler.sort(key=lambda o: (-o["kurtarilan_nufus"], -o["maliyet_kazanci"], o["uzunluk_km"], o["yol_id"]))
    for sira, o in enumerate(oneriler, 1):
        o["sira"] = sira
        o["fayda"] = bool(o["kurtarilan_nufus"] or o["maliyet_kazanci"])
    return {
        "arac": arac,
        "ulasimsiz_koyler": ulasimsiz,
        "ulasimsiz_nufus": sum(nufus[k] for k in ulasimsiz),
        "kapali_yol_sayisi": len(oneriler),
        "oneriler": oneriler,
    }


# ---------- 2. En erken çıkış saati ----------

def en_erken_cikis(saatlik_yollar: dict[int, list[dict]], hastane: set[str], kaynak: str,
                   arac: str, baslangic: int) -> dict:
    """baslangic saatinden 23:00'e kadar hastaneye ulaşılabilen ilk saat ve o saatteki rota."""
    for saat in range(baslangic, 24):
        rota = en_yakin_hastane(saatlik_yollar[saat], hastane, kaynak, arac)
        if rota["sonuc"] == "ULAŞILDI":
            return {**rota, "saat": saat, "bekleme_saat": saat - baslangic}
    return {"sonuc": "ULAŞILAMAZ", "saat": None, "bekleme_saat": None, "hedef": None,
            "maliyet": None, "yollar": [], "guzergah": []}


# ---------- 3. 24 saatlik ulaşılabilirlik tablosu ----------

def hucre(yollar: list[dict], hastane: set[str], kaynak: str) -> dict:
    """Tek köy, tek saat: hangi araç ulaşabiliyor ve maliyet."""
    for arac in ("standart", "4x4"):
        rota = en_yakin_hastane(yollar, hastane, kaynak, arac)
        if rota["sonuc"] == "ULAŞILDI":
            return {"seviye": arac, "hedef": rota["hedef"], "maliyet": rota["maliyet"]}
    return {"seviye": "yok", "hedef": None, "maliyet": None}


def ulasilabilirlik(saatlik_yollar: dict[int, list[dict]], hastane: set[str], koy_listesi: list[dict]) -> list[dict]:
    satirlar = []
    for koy in koy_listesi:
        saatler = [{"saat": s, **hucre(saatlik_yollar[s], hastane, koy["id"])} for s in SAATLER]
        satirlar.append({
            **koy,
            "saatler": saatler,
            "yok_saat": sum(h["seviye"] == "yok" for h in saatler),
            "yalniz_4x4_saat": sum(h["seviye"] == "4x4" for h in saatler),
        })
    return satirlar


def saatlik_yollar(db: sqlite3.Connection) -> dict[int, list[dict]]:
    return {s: yollar_saatte(db, s) for s in SAATLER}


def alternatif_rota(yollar: list[dict], hastane: set[str], kaynak: str, arac: str) -> dict | None:
    """İkinci en iyi rota: en iyi rotadaki yollardan biri kapanırsa gidilecek en ucuz rota.
    Her yol tek tek kapalı sayılıp rota yeniden hesaplanır; en iyisinden farklı olan en ucuzu döner."""
    from app.analiz.rota import en_yakin_hastane
    en_iyi = en_yakin_hastane(yollar, hastane, kaynak, arac)
    if en_iyi["sonuc"] != "ULAŞILDI" or not en_iyi["yollar"]:
        return None
    adaylar = []
    for kapanan in en_iyi["yollar"]:
        deneme = [{**y, "durum": "kapali"} if y["id"] == kapanan else y for y in yollar]
        r = en_yakin_hastane(deneme, hastane, kaynak, arac)
        if r["sonuc"] == "ULAŞILDI" and r["yollar"] != en_iyi["yollar"]:
            adaylar.append({**r, "kapanan_yol": kapanan})
    return min(adaylar, key=lambda r: r["maliyet"]) if adaylar else None
