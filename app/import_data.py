"""yerlesimler.json ve yollar.json'u veritabanına aktarır.  Sorumlu: Semanur (#3)

Elle çalıştırma:  python -m app.import_data
Uygulama açılışında DB boşsa main.py otomatik çağırır.

Tekrar çalıştırmak güvenlidir: INSERT OR REPLACE kullanılır, kopya oluşmaz.
Not: yolların `durum` alanı JSON'daki değere döner (elle yapılan değişiklikler
sıfırlanır), durum_gecmisi tablosuna dokunulmaz.
"""
import json
from pathlib import Path

from app.db import baglan, init_db

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _oku(dosya: str):
    with open(DATA_DIR / dosya, encoding="utf-8") as f:
        return json.load(f)


def ice_aktar() -> dict:
    """İki JSON'u okuyup DB'ye yazar. Eklenen kayıt sayılarını döner."""
    init_db()
    yer = _oku("yerlesimler.json")
    yollar = _oku("yollar.json")

    yerlesim_satirlari = []
    for m in yer["merkezler"]:
        yerlesim_satirlari.append(
            (m["id"], m["ad"], m["ilce"], "merkez", m["rakim_m"], m["lat"], m["lon"],
             1 if m.get("hastane") else 0, None)
        )
    for k in yer["koyler"]:
        yerlesim_satirlari.append(
            (k["id"], k["ad"], k["ilce"], "koy", k["rakim_m"], k["lat"], k["lon"],
             None, k.get("nufus"))
        )

    yol_satirlari = [
        (y["id"], y["baslangic"], y["bitis"], y["uzunluk_km"], y["tip"],
         y["en_yuksek_rakim_m"], y["hava_bolgesi"], y["durum"])
        for y in yollar
    ]

    with baglan() as conn:  # tek transaction
        conn.executemany(
            "INSERT OR REPLACE INTO yerlesimler "
            "(id, ad, ilce, tur, rakim_m, lat, lon, hastane, nufus) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            yerlesim_satirlari,
        )
        conn.executemany(
            "INSERT OR REPLACE INTO yollar "
            "(id, baslangic, bitis, uzunluk_km, tip, en_yuksek_rakim_m, hava_bolgesi, durum) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            yol_satirlari,
        )
    return {"yerlesim": len(yerlesim_satirlari), "yol": len(yol_satirlari)}


def bos_mu() -> bool:
    """Yerleşim tablosu boşsa True."""
    init_db()
    with baglan() as conn:
        return conn.execute("SELECT COUNT(*) FROM yerlesimler").fetchone()[0] == 0


def gerekirse_ice_aktar() -> None:
    """Açılışta çağrılır: DB boşsa veriyi yükler."""
    if bos_mu():
        sonuc = ice_aktar()
        print(f"[ice_aktar] {sonuc['yerlesim']} yerleşim, {sonuc['yol']} yol yüklendi.")


if __name__ == "__main__":
    sonuc = ice_aktar()
    print(f"{sonuc['yerlesim']} yerleşim ve {sonuc['yol']} yol veritabanına yazıldı.")
