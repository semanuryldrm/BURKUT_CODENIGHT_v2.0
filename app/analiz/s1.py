"""S1 – Fırtına uyarısı: AKOM kapatma listesini sisteme aktarır.

Elle çalıştırma:  python -m app.analiz.s1 [data/S1_kapatma_listesi.json]
API:              POST /gorevler/s1/kapanislar   ve   GET /analiz/ulasimsiz-koyler

Her kapanış yollar tablosuna yazılır ve durum_gecmisi'ne kaydedilir
(kim = AKOM, gerekçe = duyuru adı). Zaten kapalı olan yol tekrar yazılmaz,
yani dosya iki kez aktarılırsa geçmişte kopya oluşmaz.
"""
import json
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.analiz.ulasim import ulasimsiz_koyler
from app.common import hata_400

VARSAYILAN_DOSYA = Path(__file__).resolve().parent.parent.parent / "data" / "S1_kapatma_listesi.json"
TURKIYE = timezone(timedelta(hours=3))


def _zaman(yayin: str | None) -> str:
    """Duyurunun yayın zamanı (yerel saat) ISO-8601'e çevrilir; yoksa şimdi."""
    if yayin:
        try:
            z = datetime.fromisoformat(yayin)
            return (z if z.tzinfo else z.replace(tzinfo=TURKIYE)).isoformat(timespec="seconds")
        except ValueError:
            pass
    return datetime.now(TURKIYE).isoformat(timespec="seconds")


def kapanislari_uygula(db: sqlite3.Connection, duyuru: dict) -> dict:
    yol_idleri = duyuru.get("kapatilan_yollar")
    if not isinstance(yol_idleri, list) or not yol_idleri:
        hata_400("kapatilan_yollar listesi boş ya da hatalı")

    kaynak = duyuru.get("kaynak") or "Kapatma listesi"
    zaman = _zaman(duyuru.get("yayin_zamani"))

    mevcut = {r["id"]: r["durum"] for r in db.execute("SELECT id, durum FROM yollar")}
    bilinmeyen = [y for y in yol_idleri if y not in mevcut]
    if bilinmeyen:
        hata_400(f"Bilinmeyen yol id'leri: {', '.join(bilinmeyen)}")

    kapatilan, zaten_kapali = [], []
    with db:  # tek transaction
        for yol_id in yol_idleri:
            eski = mevcut[yol_id]
            if eski == "kapali":
                zaten_kapali.append(yol_id)
                continue
            db.execute("UPDATE yollar SET durum = 'kapali' WHERE id = ?", (yol_id,))
            db.execute(
                "INSERT INTO durum_gecmisi (yol_id, kim, zaman, eski, yeni, gerekce) "
                "VALUES (?, 'AKOM', ?, ?, 'kapali', ?)",
                (yol_id, zaman, eski, kaynak),
            )
            kapatilan.append(yol_id)
            mevcut[yol_id] = "kapali"

    return {"kaynak": kaynak, "kapatilan": kapatilan, "zaten_kapali": zaten_kapali}


if __name__ == "__main__":
    from app.db import baglan
    from app.import_data import gerekirse_ice_aktar

    dosya = Path(sys.argv[1]) if len(sys.argv) > 1 else VARSAYILAN_DOSYA
    gerekirse_ice_aktar()
    with open(dosya, encoding="utf-8") as f:
        duyuru = json.load(f)
    db = baglan()
    sonuc = kapanislari_uygula(db, duyuru)
    print(f"Kapatılan: {', '.join(sonuc['kapatilan']) or '-'}  "
          f"(zaten kapalı: {', '.join(sonuc['zaten_kapali']) or '-'})")
    analiz = ulasimsiz_koyler(db)
    print(f"Hastaneye ulaşımı kalmayan {analiz['koy_sayisi']} köy:")
    for k in analiz["koyler"]:
        print(f"  {k['id']} {k['ad']} ({k['ilce']}) – {k['nufus']}")
    print(f"Toplam nüfus: {analiz['toplam_nufus']}")
