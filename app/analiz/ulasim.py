"""Hastaneye ulaşım analizi (graf).

Yollar çift yönlü kenarlar, yerleşimler düğümler. Hastaneli yerleşimlerden
(tüm ilçe merkezleri) başlayan çok kaynaklı BFS ile, geçilebilir yollar
üzerinden hastaneye ulaşabilen yerleşimler bulunur.

Geçilebilir: acik ve riskli.  Geçilemez: kapali.
Modül 2-3'te (risk hesabı, güvenli rota) aynı graf yapısı kullanılabilir.
"""
import sqlite3
from collections import defaultdict, deque

GECILEMEZ = {"kapali"}


def komsuluk(db: sqlite3.Connection) -> dict[str, list[tuple[str, dict]]]:
    """Geçilebilir yollardan komşuluk listesi: {yerlesim: [(komsu, yol), ...]}"""
    graf = defaultdict(list)
    for r in db.execute("SELECT * FROM yollar"):
        yol = dict(r)
        if yol["durum"] in GECILEMEZ:
            continue
        graf[yol["baslangic"]].append((yol["bitis"], yol))
        graf[yol["bitis"]].append((yol["baslangic"], yol))
    return graf


def hastaneye_ulasanlar(db: sqlite3.Connection) -> set[str]:
    """Hastaneye en az bir geçilebilir yol zinciriyle bağlı yerleşimlerin id'leri."""
    graf = komsuluk(db)
    hastaneler = [r["id"] for r in db.execute("SELECT id FROM yerlesimler WHERE hastane = 1")]
    goruldu = set(hastaneler)
    kuyruk = deque(hastaneler)
    while kuyruk:
        u = kuyruk.popleft()
        for v, _ in graf[u]:
            if v not in goruldu:
                goruldu.add(v)
                kuyruk.append(v)
    return goruldu


def ulasimsiz_koyler(db: sqlite3.Connection) -> dict:
    """Hiçbir hastaneye ulaşımı kalmayan köyler ve toplam nüfusları."""
    ulasan = hastaneye_ulasanlar(db)
    koyler = [
        dict(r)
        for r in db.execute("SELECT id, ad, ilce, nufus FROM yerlesimler WHERE tur = 'koy' ORDER BY id")
        if r["id"] not in ulasan
    ]
    return {
        "koyler": koyler,
        "koy_sayisi": len(koyler),
        "toplam_nufus": sum(k["nufus"] or 0 for k in koyler),
    }
