"""Risk motoru (ister 2.2).  Sorumlu: İlayda (#28, #29)

Her yol için, yolun hava bölgesindeki (ilçe) o saatteki hava verisine göre bir
risk skoru hesaplanır:

    Etken      Koşul                          Puan
    Yol tipi   asfalt / stabilize / toprak    0 / 1 / 2
    Kar        10-29 / 30-49 / 50+ cm         +1 / +2 / +3
    Rüzgâr     40-59 / 60+ km/s               +1 / +2
    Rakım      en_yuksek_rakim_m >= 1800      +1
    Buzlanma   sıcaklık <= -10 °C             +1

Skor -> durum: 0-2 acik, 3-4 riskli, 5+ kapali.
Manuel kural (yollar.durum, Modül 1'de elle girilen):
    kapali -> her zaman kapali
    riskli -> en az riskli (hesap kapaliysa kapali kalır)
    acik   -> hesaplanan durum

risk_skoru, skor_durumu ve nihai_durum saf fonksiyonlardır (DB gerekmez).
tum_yollar_risk veritabanını yalnızca okur; yollar.durum'u değiştirmez.
"""
import sqlite3

TIP_PUANI = {"asfalt": 0, "stabilize": 1, "toprak": 2}

# Durumların ağırlık sırası: nihai_durum "daha kötü olanı" seçerken kullanılır.
SIRA = {"acik": 0, "riskli": 1, "kapali": 2}


def _kar_puani(kar_cm: float) -> int:
    if kar_cm >= 50:
        return 3
    if kar_cm >= 30:
        return 2
    if kar_cm >= 10:
        return 1
    return 0


def _ruzgar_puani(ruzgar_kmh: float) -> int:
    if ruzgar_kmh >= 60:
        return 2
    if ruzgar_kmh >= 40:
        return 1
    return 0


def risk_skoru(yol: dict, hava: dict) -> tuple[int, dict]:
    """Yolun o saatteki risk skoru ve etken etken puanları.

    yol:  en az {"tip", "en_yuksek_rakim_m"}
    hava: {"kar_cm", "ruzgar_kmh", "sicaklik_c"}
    Dönüş: (skor, {"tip": 2, "kar": 1, "ruzgar": 0, "rakim": 1, "buzlanma": 0})
    """
    etkenler = {
        "tip": TIP_PUANI[yol["tip"]],
        "kar": _kar_puani(hava["kar_cm"]),
        "ruzgar": _ruzgar_puani(hava["ruzgar_kmh"]),
        "rakim": 1 if yol["en_yuksek_rakim_m"] >= 1800 else 0,
        "buzlanma": 1 if hava["sicaklik_c"] <= -10 else 0,
    }
    return sum(etkenler.values()), etkenler


def skor_durumu(skor: int) -> str:
    """0-2 acik, 3-4 riskli, 5+ kapali."""
    if skor >= 5:
        return "kapali"
    if skor >= 3:
        return "riskli"
    return "acik"


def nihai_durum(hesaplanan: str, manuel: str) -> str:
    """Hesaplanan durum ile elle girilen durumu birleştirir.

    Elle kapali her zaman kapali; elle riskli en az riskli; elle acik hesaplananı
    değiştirmez. Üçü de "ikisinden daha kötü olanı" kuralına denk gelir.
    """
    return max(hesaplanan, manuel, key=SIRA.__getitem__)


def tum_yollar_risk(db: sqlite3.Connection, saat: int) -> list[dict]:
    """Tüm yolların verilen saatteki (0-23) riski. Ertuğrul'un rotası ve harita kullanır.

    [{"yol_id", "skor", "etkenler", "hesaplanan_durum", "manuel_durum", "durum"}, ...]
    """
    satirlar = db.execute(
        """
        SELECT y.id, y.tip, y.en_yuksek_rakim_m, y.hava_bolgesi, y.durum,
               h.kar_cm, h.ruzgar_kmh, h.sicaklik_c
        FROM yollar y
        LEFT JOIN hava h ON h.ilce = y.hava_bolgesi AND h.saat = ?
        ORDER BY y.id
        """,
        (saat,),
    ).fetchall()

    sonuc = []
    for s in satirlar:
        if s["kar_cm"] is None:
            # Bu bölge/saat için hava kaydı yok: yalnızca yolun kendi etkenleri sayılır.
            hava = {"kar_cm": 0, "ruzgar_kmh": 0, "sicaklik_c": 0}
        else:
            hava = {"kar_cm": s["kar_cm"], "ruzgar_kmh": s["ruzgar_kmh"], "sicaklik_c": s["sicaklik_c"]}
        skor, etkenler = risk_skoru(dict(s), hava)
        hesaplanan = skor_durumu(skor)
        sonuc.append(
            {
                "yol_id": s["id"],
                "skor": skor,
                "etkenler": etkenler,
                "hesaplanan_durum": hesaplanan,
                "manuel_durum": s["durum"],
                "durum": nihai_durum(hesaplanan, s["durum"]),
            }
        )
    return sonuc
