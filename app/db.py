"""SQLite bağlantısı ve tablo oluşturma.  Sorumlu: Semanur (#2)

Şema: Kis_Kalkani_Modul1_Plan.pdf bölüm 3
  yerlesimler(id, ad, ilce, tur, rakim_m, lat, lon, hastane, nufus)
  yollar(id, baslangic, bitis, uzunluk_km, tip, en_yuksek_rakim_m, hava_bolgesi, durum)
  durum_gecmisi(id, yol_id, kim, zaman, eski, yeni, gerekce)
"""
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "kis_kalkani.db"

# TODO (#2): get_db() bağımlılığı (row_factory = sqlite3.Row) ve init_db()
