# Kış Kalkanı – Takım Bürküt

Bitlis'in köylerini ve yollarını tanıyan, yol durumlarını haritada gösteren ve ileride
köyden en yakın hastaneye güvenli rotayı bulacak karar destek sistemi.

Stack: FastAPI + SQLite + Leaflet

## Kurulum ve çalıştırma

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

- Arayüz: http://localhost:8000
- API dokümantasyonu (Swagger): http://localhost:8000/docs
- Testler: `pytest`

> Ayrıntılı README (endpoint listesi, ekran görüntüsü, tamamlanan isterler) #17'de tamamlanacak.
