"""yerlesimler.json ve yollar.json'u veritabanına aktarır.  Sorumlu: Semanur (#3)

Elle çalıştırma: python -m app.import_data
"""
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# TODO (#3): merkezler -> tur='merkez', koyler -> tur='koy'; yollar.
#            INSERT OR REPLACE ile tekrar çalışınca kopya oluşmasın.

if __name__ == "__main__":
    pass
