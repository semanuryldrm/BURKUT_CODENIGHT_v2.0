# Kış Kalkanı – Takım Bürküt

[![Testler](https://github.com/semanuryldrm/BURKUT_CODENIGHT_v2.0/actions/workflows/test.yml/badge.svg)](https://github.com/semanuryldrm/BURKUT_CODENIGHT_v2.0/actions/workflows/test.yml)

Bitlis'te kar, tipi ve buzlanma köy yollarını saatler içinde kapatabilir. **Kış Kalkanı**, Bitlis'in
köylerini ve yollarını tanıyan, yol durumlarını haritada renkli gösteren, yetkilinin yol durumunu
gerekçesiyle değiştirip geçmişini tutabildiği ve hastaneye ulaşımı kesilen köyleri bulan bir
karar destek sistemidir.

**Teknoloji:** Python · FastAPI · SQLite · Leaflet (düz HTML + JavaScript, build adımı yok)

**Takım:** Semanur YILDIRIM (@semanuryldrm) · İlayda ÖZTÜRK (@ilydozttrk) · Ertuğrul EVLİYAOĞLU (@ErTev)

## Kurulum ve çalıştırma

Gereksinim: Python 3.10+

```bash
git clone https://github.com/semanuryldrm/BURKUT_CODENIGHT_v2.0.git
cd BURKUT_CODENIGHT_v2.0
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

- Arayüz: http://localhost:8000
- API dokümantasyonu (Swagger): http://localhost:8000/docs
- Testler: `pytest -v`

İlk açılışta `kis_kalkani.db` oluşturulur ve `data/` altındaki JSON dosyaları otomatik yüklenir.
Veriyi elle yeniden yüklemek (yol durumlarını JSON'daki haline döndürmek) için:
`python -m app.import_data`

## Canlı demo

**https://kis-kalkani.onrender.com** · Swagger: https://kis-kalkani.onrender.com/docs

Render ücretsiz planında `render.yaml` ile çalışır. Servis 15 dk boşta kalınca uyur; ilk açılış
~1 dk sürebilir. Yeniden başlatmada veritabanı sıfırlanır ve JSON'lardan otomatik yeniden yüklenir.

![Harita ekranı](docs/ekran-harita.jpg)

## Arayüz

| Sekme | Ne yapar |
|---|---|
| **Harita** | Yerleşimler (H = ilçe merkezi / hastane, nokta = köy) ve yollar. Yollar durumuna göre renkli: 🟢 açık, 🟠 riskli, 🔴 kapalı (kesikli). Yan listede durum filtresi ve arama. Yola tıklayınca durum paneli, yerleşime tıklayınca detay paneli açılır. |
| **Yerleşimler** | İlçe filtresi, rakım ve nüfusa göre artan/azalan sıralama. Satıra tıklayınca bağlı yollar ve komşu yerleşimler. |
| **Yollar** | Durum, tip ve hava bölgesi filtreleri, arama, sütuna göre sıralama, "Haritada göster". |
| **Durum paneli** | Yeni durum, kim, gerekçe ile yol durumunu değiştirir; altında değişiklik geçmişi (kim, ne zaman, eski → yeni, gerekçe). Kaydedince harita ve tablo anında güncellenir. |

## API

Tüm hatalar `{"hata": "açıklama"}` biçiminde döner.

| Uç nokta | Açıklama | Hatalar |
|---|---|---|
| `GET /yerlesimler?ilce=&tur=&sirala=rakim\|nufus&yon=asc\|desc` | Yerleşim listesi | 400 geçersiz `tur`/`sirala`/`yon` |
| `GET /yerlesimler/{id}` | Yerleşim + `bagli_yollar` + `komsular` | 404 |
| `GET /yollar?durum=&tip=&hava_bolgesi=` | Yol listesi (filtreler birlikte kullanılabilir) | 400 geçersiz filtre değeri |
| `GET /yollar/{id}` | Tek yol (uç yerleşim adlarıyla) | 404 |
| `PATCH /yollar/{id}/durum` | Gövde `{"yeni": "kapali", "kim": "...", "gerekce": "..."}`. Durumu değiştirir ve geçmişe yazar | 404 olmayan yol · 400 geçersiz durum, boş alan, aynı durum |
| `GET /yollar/{id}/gecmis` | Yolun durum geçmişi (en yeni üstte) | 404 |
| `GET /gecmis` | Tüm durum değişiklikleri | |
| `GET /harita` | Harita için tüm yerleşimler + uç koordinatlarıyla yollar | |
| `POST /gorevler/s1/kapanislar` | S1: AKOM kapatma listesini uygular | 400 bilinmeyen yol |
| `GET /analiz/ulasimsiz-koyler` | Hiçbir hastaneye ulaşımı kalmayan köyler ve toplam nüfus | |

Örnekler:

```bash
curl "localhost:8000/yerlesimler?ilce=Hizan&sirala=nufus&yon=desc"
curl "localhost:8000/yollar?durum=riskli&tip=toprak"
curl -X PATCH localhost:8000/yollar/Y05/durum -H "Content-Type: application/json" \
     -d '{"yeni":"kapali","kim":"Semanur","gerekce":"Yoğun tipi"}'
curl -i localhost:8000/yollar/Y99                                   # 404
curl -i -X PATCH localhost:8000/yollar/Y01/durum -H "Content-Type: application/json" \
     -d '{"yeni":"buzlu","kim":"x","gerekce":"y"}'                  # 400
```

## Veri modeli (SQLite)

- `yerlesimler(id, ad, ilce, tur[merkez|koy], rakim_m, lat, lon, hastane, nufus)`: 7 ilçe merkezi (hepsinde hastane) + 16 köy
- `yollar(id, baslangic, bitis, uzunluk_km, tip, en_yuksek_rakim_m, hava_bolgesi, durum)`: 30 çift yönlü yol
- `durum_gecmisi(id, yol_id, kim, zaman, eski, yeni, gerekce)`: her durum değişikliği

## Proje yapısı

```
app/
  main.py              FastAPI uygulaması, açılışta veri yükleme
  db.py                SQLite bağlantısı ve şema
  import_data.py       JSON → veritabanı
  common.py            sabitler, 404/400 yardımcıları, hata formatı
  routers/             yerlesimler.py · yollar.py · durum.py · gorevler.py
  analiz/              ulasim.py (hastaneye ulaşım, BFS) · s1.py
static/                index.html, harita.js, yollar.js, yerlesimler.js, durum.js, vendor/leaflet
data/                  yerlesimler.json, yollar.json, S1_kapatma_listesi.json
tests/                 pytest testleri (her ister için)
```

## Tamamlanan isterler

### Modül 1 – Temel sistem

| # | İster | Durum | Nerede |
|---|---|---|---|
| 1.1 | JSON'lar içe aktarılır, veritabanına yazılır | ✅ | `app/import_data.py`, `app/db.py` |
| 1.2 | Yerleşim listesi: ilçe filtresi, rakım/nüfus sıralaması | ✅ | `GET /yerlesimler`, Yerleşimler sekmesi |
| 1.3 | Yol listesi: durum, tip, hava bölgesi filtresi | ✅ | `GET /yollar`, Yollar sekmesi |
| 1.4 | Harita: yerleşimler ve durumuna göre renkli yollar | ✅ | `GET /harita`, `static/harita.js` |
| 1.5 | Elle durum değiştirme + geçmiş (kim, ne zaman, eski → yeni, gerekçe) | ✅ | `PATCH /yollar/{id}/durum`, durum paneli |
| 1.6 | Yerleşim detayı: bağlı yollar ve komşular | ✅ | `GET /yerlesimler/{id}`, detay paneli |
| 1.7 | REST API, olmayan yol → 404, geçersiz durum → 400 | ✅ | `app/common.py`, `tests/test_api.py` |
| 1.8 | README | ✅ | bu dosya |

### Sürpriz görevler

| Görev | Sonuç |
|---|---|
| S1 – Fırtına uyarısı | Kapanışlar sisteme aktarıldı (durum geçmişinde "AKOM"). Hastaneye ulaşımı kalmayan köyler: K03, K04, K05, K08 · toplam nüfus **915**. `python -m app.analiz.s1` |

## Git akışı (Modül 2, ister 2.6)

- `main`: teslim edilen kararlı sürüm (Render buradan yayınlar). `dev`: ortak geliştirme dalı ve varsayılan branch.
- Her iş kendi `feature/<ister>-<kısa-ad>` branch'inde yapılır (ör. `feature/2.2-risk-motoru`) ve **dev'e Pull Request** ile birleştirilir; gece sonunda `dev → main` tek PR.
- Her PR'da CI (GitHub Actions) testleri çalıştırır; PR şablonu kart, test ve hedef branch kontrolü ister.
- Commit mesajları ister numarasıyla başlar (ör. `2.1 GET /hava: ilçe ve saat filtresi`).
- `main` için "PR zorunlu" kuralı tanımlı; ücretsiz planda private repoda GitHub bu kuralı zorlamadığı için takım kuralı olarak uygulanır.

## Değerlendiriciye not

- **Canlı demo:** https://kis-kalkani.onrender.com (ilk açılış ~1 dk sürebilir)
- **Kurulum:** `pip install -r requirements.txt` → `uvicorn app.main:app --reload` → http://localhost:8000 (Swagger: `/docs`). İlk açılışta SQLite veritabanı oluşur ve JSON'lar otomatik yüklenir.
- **Testler:** `pytest -v`, her ister için toplam 31 test.
- **Hata kodları:** tüm hatalar `{"hata": ...}` biçiminde. Olmayan yol 404, geçersiz durum/filtre 400 (FastAPI'nin varsayılan 422'si 400'e çevrildi).
- **Durum değişikliği:** haritadaki yol panelinden veya `PATCH /yollar/{id}/durum` ile. Geçmiş kim, ne zaman, eski → yeni, gerekçe tutar.
- **Harita:** Leaflet repoda (`static/vendor/leaflet`), internetsiz de çizilir. Arka plan harita görüntüsü (OpenStreetMap) internet ister.
- **S1:** kapanışlar `POST /gorevler/s1/kapanislar` veya `python -m app.analiz.s1` ile sisteme aktarılır.
- `python -m app.import_data` yol durumlarını JSON'daki haline döndürür; durum geçmişi silinmez.

## Durum

Modül 1 tamamlandı: 1.1–1.8 isterlerinin hepsi ve S1 sürpriz görevi. Kartlar ve ilerleme GitHub Issues / Projects panosunda (milestone: "Modül 1 – Temel sistem").
