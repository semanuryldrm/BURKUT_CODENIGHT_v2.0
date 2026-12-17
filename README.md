# Kış Kalkanı – Takım Bürküt

[![Testler](https://github.com/semanuryldrm/BURKUT_CODENIGHT_v2.0/actions/workflows/test.yml/badge.svg)](https://github.com/semanuryldrm/BURKUT_CODENIGHT_v2.0/actions/workflows/test.yml)

Bitlis'te kar, tipi ve buzlanma köy yollarını saatler içinde kapatabilir. **Kış Kalkanı**, Bitlis'in
köylerini ve yollarını tanıyan, yol durumlarını haritada renkli gösteren, yetkilinin yol durumunu
gerekçesiyle değiştirip geçmişini tutabildiği, saatlik hava verisinden her yolun riskini hesaplayan
ve bir köyden en yakın hastaneye araç tipine göre güvenli rota bulan bir karar destek sistemidir.
Operatörler sisteme doğal dilde soru da sorabilir: **karar ajanı** soruyu çözümler, risk ve rota
motorunu araç olarak çağırır ve gerekçeli bir cevap döner.

**Teknoloji:** Python · FastAPI · SQLite · Leaflet (düz HTML + JavaScript, build adımı yok) · Docker Compose

**Takım:** Semanur YILDIRIM (@semanuryldrm) · İlayda ÖZTÜRK (@ilydozttrk) · Ertuğrul EVLİYAOĞLU (@ErTev)

## Tek komutla (Docker, Modül 3)

```bash
cp .env.example .env        # isteğe bağlı: SERVIS_ANAHTARI'nı değiştir, ANTHROPIC_API_KEY ekle
docker compose up --build
```

| Servis | Adres | Ne yapar |
|---|---|---|
| Çekirdek | http://localhost:8000 (arayüz, `/docs`, `/health`) | Veri + risk + rota + gerekçe, harita arayüzü |
| Ajan | http://localhost:8001 (`POST /sor`, `/docs`, `/health`) | Doğal dil soruyu çözümler, çekirdeği araç olarak çağırır |
| Hava | http://localhost:8002 (`/hava`, `/health`) | Saatlik hava verisi (çekirdek buradan alır) |

```bash
curl -X POST localhost:8001/sor -H "Content-Type: application/json" \
     -d '{"soru": "Saat 10:00'"'"'da Taşlıyamaç'"'"'tan ambulans çıkarsa hangi hastaneye gider, hangi yoldan?"}'
```

## Kurulum ve çalıştırma (Docker'sız)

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

Modül 3 ile üç servis (`render.yaml` Blueprint, ücretsiz plan):

| Servis | Adres |
|---|---|
| Çekirdek + arayüz | https://kis-kalkani.onrender.com |
| Ajan | https://kis-kalkani-ajan.onrender.com (`POST /sor`, Swagger: `/docs`) |
| Hava | https://kis-kalkani-hava.onrender.com (`/health`; `/hava` anahtar ister) |

Servisler 15 dk boşta kalınca uyur; ilk istek ~1 dk sürebilir. Ajanı denemeden önce çekirdeği bir kez
açmak iyi olur (uyuyan çekirdeğe ulaşamazsa ajan 503 döner, çökmez). Servis anahtarını Render üretir ve
üç servise dağıtır. Yeniden başlatmada veritabanı sıfırlanır ve JSON'lardan otomatik yeniden yüklenir.

![Harita ekranı](docs/ekran-harita.jpg)

![Saat seçici: 21:00 hava riskine göre yollar](docs/ekran-saat-secici.jpg)

## Karar ajanı (Modül 3)

```
Operatör ── POST /sor ──▶ AJAN (8001) ── /arac/* + X-Servis-Anahtari ──▶ ÇEKİRDEK (8000) ── /hava + anahtar ──▶ HAVA (8002)
```

Örnek cevap (`POST /sor`, gerçek çıktıdan kısaltılmış):

```json
{
  "soru": "Saat 10:00'da Taşlıyamaç'tan ambulans çıkarsa hangi hastaneye gider, hangi yoldan?",
  "cevap": "Mutki (MUT) hastanesine 17 birim maliyetle ulaşılır.",
  "rota": ["Y18", "Y17"],
  "gerekce": ["Rotayı etkileyen kapalı ya da riskli yol yok."],
  "hava_verisi": "güncel",
  "guzergah": ["K06", "K07", "MUT"],
  "cozumleme": {"kaynak": "K06", "arac": "4x4", "saat": 10, "yontem": "kural"},
  "adimlar": ["soru alındı: ...", "çekirdek /arac/yerlesim-bul çağrıldı (… ms): Taşlıyamaç -> K06 Taşlıyamaç",
              "çözümlendi (kural): kaynak=K06, arac=4x4, saat=10", "çekirdek /arac/rota çağrıldı (… ms): ULAŞILDI",
              "cevap yazıldı (şablon)"]
}
```

Aynı soru **standart** araçla sorulursa gerekçe dolar: `"Y19 riskli (skor 4: kar +1, rakım +1, toprak +2), standart araç geçemez"`.
Hava servisi kapalıysa cevaba eklenir: `"Hava verisi alınamadı, son bilinen veri kullanıldı (son güncelleme: ...)"`, `"hava_verisi": "son bilinen"`.

- **Çözümleme:** `ANTHROPIC_API_KEY` varsa Claude soruyu yapılandırılmış çıktıya (`yerlesim, arac, saat`) çevirir; yoksa ya da hata verirse kural tabanlı çözümleyici çalışır (`"yontem": "llm" | "kural"`). Sistem anahtarsız tam çalışır.
- **Sayıları motor hesaplar:** maliyet, skor, durum ve yol listesi çekirdekten gelir. Claude cevap cümlesi yazarsa içindeki her sayı ve yol kodu motor verisiyle karşılaştırılır; tutmayan metin reddedilip şablona dönülür.
- Soruda saat yoksa Türkiye'deki şu anki saat kullanılır ve cevapta belirtilir. Ambulans / 4x4 / arazi → 4x4; araba / otomobil / belirtilmemiş → standart.
- Hatalar: çözümlenemeyen soru 400 (örnek soruyla), çekirdeğe ulaşılamazsa 503; ajan çökmez. Her adım istek kimliğiyle loglanır.

## Arayüz

| Sekme | Ne yapar |
|---|---|
| **Harita** | Yerleşimler (H = ilçe merkezi / hastane, nokta = köy) ve yollar. Yollar durumuna göre renkli: 🟢 açık, 🟠 riskli, 🔴 kapalı (kesikli). Yan listede durum filtresi ve arama. Yola tıklayınca durum paneli, yerleşime tıklayınca detay paneli açılır. |
| **Yerleşimler** | İlçe filtresi, rakım ve nüfusa göre artan/azalan sıralama. Satıra tıklayınca bağlı yollar ve komşu yerleşimler. |
| **Yollar** | Durum, tip ve hava bölgesi filtreleri, arama, sütuna göre sıralama, "Haritada göster". |
| **Saat seçici** (harita) | "Hava riskine göre göster" işaretlenip 00–23 kaydırıcısı oynatılınca yollar o saatteki **nihai duruma** göre yeniden renklenir (`GET /risk`). İşaret kaldırılınca elle girilen durum gösterilir. |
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
| `GET /hava?ilce=&saat=` | Saatlik hava (kar_cm, ruzgar_kmh, sicaklik_c); ikisi de isteğe bağlı | 400 geçersiz ilçe/saat |
| `GET /risk?saat=05` | Tüm yollar: risk skoru, etkenler, hesaplanan / elle girilen / nihai durum | 400 saat yok veya 0–23 dışı |
| `GET /risk/{id}?saat=05` | Tek yolun o saatteki riski | 404 · 400 |
| `GET /rota?kaynak=K06&arac=4x4&saat=07` | En yakın hastaneye en düşük maliyetli rota (Dijkstra). `arac`: standart \| 4x4; saat verilmezse elle girilen durum kullanılır | 404 olmayan yerleşim · 400 geçersiz araç/saat |
| `GET /health` | Sağlık kontrolü (Docker healthcheck) | |
| `GET /arac/yerlesim-bul?ad=` | Ajan aracı: adla yerleşim (Türkçe harf, ek ve yazım hatası toleranslı). **`X-Servis-Anahtari` ister** | 401 · 404 · 400 |
| `GET /arac/rota?kaynak=&arac=&saat=` | Ajan aracı: rota + gerekçe + `hava_verisi`. **`X-Servis-Anahtari` ister** | 401 · 404 · 400 |
| `POST /gorevler/s1/kapanislar` | S1: AKOM kapatma listesini uygular | 400 bilinmeyen yol |
| `GET /analiz/ulasimsiz-koyler` | Hiçbir hastaneye ulaşımı kalmayan köyler ve toplam nüfus | |

Örnekler:

```bash
curl "localhost:8000/yerlesimler?ilce=Hizan&sirala=nufus&yon=desc"
curl "localhost:8000/yollar?durum=riskli&tip=toprak"
curl -X PATCH localhost:8000/yollar/Y05/durum -H "Content-Type: application/json" \
     -d '{"yeni":"kapali","kim":"Semanur","gerekce":"Yoğun tipi"}'
curl "localhost:8000/hava?ilce=Hizan&saat=05"
curl "localhost:8000/risk/Y29?saat=03"                               # kapali
curl "localhost:8000/rota?kaynak=K06&arac=4x4&saat=07"               # MUT, maliyet 17
curl -i localhost:8000/yollar/Y99                                   # 404
curl -i -X PATCH localhost:8000/yollar/Y01/durum -H "Content-Type: application/json" \
     -d '{"yeni":"buzlu","kim":"x","gerekce":"y"}'                  # 400
```

## Veri modeli (SQLite)

- `yerlesimler(id, ad, ilce, tur[merkez|koy], rakim_m, lat, lon, hastane, nufus)`: 7 ilçe merkezi (hepsinde hastane) + 16 köy
- `yollar(id, baslangic, bitis, uzunluk_km, tip, en_yuksek_rakim_m, hava_bolgesi, durum)`: 30 çift yönlü yol
- `durum_gecmisi(id, yol_id, kim, zaman, eski, yeni, gerekce)`: her durum değişikliği
- `hava(ilce, saat, kar_cm, ruzgar_kmh, sicaklik_c)`: 7 ilçe × 24 saat (senaryo günü 15 Ocak 2027)

### Risk ve rota kuralları (Modül 2)

- **Risk skoru** = yol tipi (asfalt 0 / stabilize 1 / toprak 2) + kar (≥10 cm 1, ≥30 cm 2, ≥50 cm 3) + rüzgâr (≥40 km/s 1, ≥60 km/s 2) + rakım ≥ 1800 m (+1) + sıcaklık ≤ −10 °C (+1).
  Skor ≥ 5 → kapalı, ≥ 3 → riskli, aksi açık. **Nihai durum** = hesaplanan ile elle girilenin ağır olanı.
- **Rota:** standart araç yalnız açık yollardan, 4x4 açık + riskli yollardan geçer; kapalı yol kullanılmaz.
  Dijkstra ile en düşük maliyetli hastane bulunur; ulaşılamıyorsa `"sonuc": "ULAŞILAMAZ"`.

## Proje yapısı

```
app/
  main.py              FastAPI uygulaması, açılışta veri yükleme
  db.py                SQLite bağlantısı ve şema
  import_data.py       JSON → veritabanı
  common.py            sabitler, 404/400 yardımcıları, hata formatı
  routers/             yerlesimler.py · yollar.py (+ /rota) · durum.py · gorevler.py · hava.py · risk.py · arac.py
  analiz/              ulasim.py (BFS) · s1.py · risk.py (risk motoru) · rota.py (Dijkstra) · gerekce.py
  guvenlik.py          servisler arası anahtar (X-Servis-Anahtari → 401)
  hava_kaynagi.py      hava servisinden çek, alınamazsa son bilinen veri
ajan/                  karar ajanı: main.py (/sor) · cozumleyici.py · cekirdek.py · cevap.py
hava_servisi/          hava servisi: main.py (/hava, /health)
docker/                cekirdek / ajan / hava Dockerfile'ları; docker-compose.yml kökte
static/                index.html, harita.js, saat.js, yollar.js, yerlesimler.js, durum.js, vendor/leaflet
data/                  yerlesimler.json, yollar.json, hava.json, ornek_testler.json, S1_kapatma_listesi.json
tests/                 pytest: api, hava, risk, rota, guvenlik, arac, gerekce, ajan, hava_servisi
.github/               workflows/test.yml (CI), pull_request_template.md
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

### Modül 2 – Hava, risk ve rota

| # | İster | Durum | Nerede |
|---|---|---|---|
| 2.1 | Hava verisi içe aktarılır, `GET /hava` ilçe/saat filtresi | ✅ | `app/routers/hava.py`, `tests/test_hava.py` |
| 2.2 | Risk motoru: skor, hesaplanan ve nihai durum | ✅ | `app/analiz/risk.py`, `GET /risk` |
| 2.3 | Rota motoru: araç tipine göre en yakın hastane | ✅ | `app/analiz/rota.py`, `GET /rota` |
| 2.4 | Haritada saat seçici | ✅ | `static/saat.js` |
| 2.5 | Birim testleri (risk ≥ 3, rota ≥ 2) | ✅ | `tests/test_risk.py` (19), `tests/test_rota.py` (10) |
| 2.6 | Git akışı: `dev`, feature branch, PR | ✅ | aşağıda "Git akışı" |
| 2.7 | CI: her push ve PR'da testler | ✅ | `.github/workflows/test.yml` |

`data/ornek_testler.json` içindeki 7 örneğin hepsi (5 risk + 2 rota) testlerde doğrulanır.

### Modül 3 – Karar ajanı ve servisler

| # | İster | Durum | Nerede |
|---|---|---|---|
| 3.1 | En az iki servis (çekirdek + ajan, ayrıca hava) ve paylaşılan anahtarla kimlik doğrulama | ✅ | `app/guvenlik.py`, `hava_servisi/`, `tests/test_guvenlik.py` |
| 3.2 | Ajan soruyu çözümler, çekirdeği araç olarak çağırır, JSON döner (cevap, rota, gerekçe) | ✅ | `ajan/`, `app/routers/arac.py`, `app/analiz/gerekce.py` |
| 3.3 | Sayıları yapay zekâ uydurmaz: motor hesaplar, metindeki sayılar doğrulanır | ✅ | `ajan/cevap.py`, `tests/test_ajan.py` |
| 3.4 | `docker compose up` tek komut, her serviste `/health`, ajanın her adımı loglanır | ✅ | `docker-compose.yml`, `docker/`, CI `docker` işi |
| 3.5 | Hava alınamazsa çökmez, son bilinen veriyle cevaplar ve belirtir | ✅ | `app/hava_kaynagi.py`, `tests/test_hava_servisi.py` |

3.5 denemesi: `docker compose stop hava` → aynı soruyu sor → cevap gelir, `"hava_verisi": "son bilinen"` ve uyarı cümlesiyle.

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

- **Tek komut:** `docker compose up --build` → arayüz http://localhost:8000, ajan `POST http://localhost:8001/sor`. `.env` olmadan da çalışır (varsayılan yerel anahtar); Claude anahtarı isteğe bağlıdır.
- **Canlı demo:** https://kis-kalkani.onrender.com (ilk açılış ~1 dk sürebilir)
- **Kurulum:** `pip install -r requirements.txt` → `uvicorn app.main:app --reload` → http://localhost:8000 (Swagger: `/docs`). İlk açılışta SQLite veritabanı oluşur ve JSON'lar otomatik yüklenir.
- **Testler:** `pytest -v`, toplam 246 test (Modül 1–3 + S1). GitHub Actions her push ve PR'da testleri çalıştırır ve üç Docker imajını derler.
- **Hata kodları:** tüm hatalar `{"hata": ...}` biçiminde. Olmayan yol 404, geçersiz durum/filtre 400 (FastAPI'nin varsayılan 422'si 400'e çevrildi).
- **Durum değişikliği:** haritadaki yol panelinden veya `PATCH /yollar/{id}/durum` ile. Geçmiş kim, ne zaman, eski → yeni, gerekçe tutar.
- **Harita:** Leaflet repoda (`static/vendor/leaflet`), internetsiz de çizilir. Arka plan harita görüntüsü (OpenStreetMap) internet ister.
- **S1:** kapanışlar `POST /gorevler/s1/kapanislar` veya `python -m app.analiz.s1` ile sisteme aktarılır.
- **Risk/rota örnekleri:** `ornek_testler.json` yolların JSON'daki elle girilen durumunu varsayar. S1 kapanışları uygulandıktan sonra bazı sonuçlar değişir (ör. Y14 kapalı olur); bu beklenen davranıştır.
- `python -m app.import_data` yol durumlarını JSON'daki haline döndürür; durum geçmişi silinmez.

## Durum

- **Modül 1** tamamlandı: 1.1–1.8 ve S1 sürpriz görevi (milestone "Modül 1 – Temel sistem").
- **Modül 2** tamamlandı: 2.1–2.7. Her ister kendi feature branch'inde yapıldı, PR ile `dev`'e, sonra `dev → main` ile teslim edildi.
- **Modül 3** tamamlandı: 3.1–3.5 (çekirdek, ajan ve hava servisleri, Docker Compose).

Kartlar ve ilerleme GitHub Issues / Projects panosunda.
