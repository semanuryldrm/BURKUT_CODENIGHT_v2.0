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
    hava_sayisi = hava_ice_aktar()
    return {"yerlesim": len(yerlesim_satirlari), "yol": len(yol_satirlari), "hava": hava_sayisi}


def hava_ice_aktar() -> int:
    """hava.json -> hava tablosu (Modül 2, #26). Saat, "zaman" alanından okunur:
    "2027-01-15T07:00" -> 7. Dosya yoksa 0 döner."""
    dosya = DATA_DIR / "hava.json"
    if not dosya.exists():
        return 0
    kayitlar = _oku("hava.json")
    satirlar = [
        (k["ilce"], int(k["zaman"][11:13]), k["kar_cm"], k["ruzgar_kmh"], k["sicaklik_c"])
        for k in kayitlar
    ]
    with baglan() as conn:
        conn.executemany(
            "INSERT OR REPLACE INTO hava (ilce, saat, kar_cm, ruzgar_kmh, sicaklik_c) "
            "VALUES (?, ?, ?, ?, ?)",
            satirlar,
        )
    return len(satirlar)


def bos_mu() -> bool:
    """Yerleşim tablosu boşsa True."""
    init_db()
    with baglan() as conn:
        return conn.execute("SELECT COUNT(*) FROM yerlesimler").fetchone()[0] == 0


def gerekirse_ice_aktar() -> None:
    """Açılışta çağrılır: DB boşsa veriyi yükler. Eski bir DB'de hava tablosu
    boşsa yalnızca hava verisi eklenir (yol durumlarına dokunulmaz)."""
    if bos_mu():
        sonuc = ice_aktar()
        print(f"[ice_aktar] {sonuc['yerlesim']} yerleşim, {sonuc['yol']} yol, "
              f"{sonuc['hava']} hava kaydı yüklendi.")
        return
    with baglan() as conn:
        hava_bos = conn.execute("SELECT COUNT(*) FROM hava").fetchone()[0] == 0
    if hava_bos:
        print(f"[ice_aktar] {hava_ice_aktar()} hava kaydı yüklendi.")


if __name__ == "__main__":
    sonuc = ice_aktar()
    print(f"{sonuc['yerlesim']} yerleşim, {sonuc['yol']} yol ve {sonuc['hava']} hava kaydı "
          "veritabanına yazıldı.")
