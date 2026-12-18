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

## Ekstra: Karar destek (kar küreme önceliği, en erken çıkış, 24 saatlik tablo)

Rota sorusunun ötesinde valiliğin vermesi gereken kararlar. Hepsi mevcut risk ve rota motoruyla
hesaplanır, yeni kural yoktur (`app/analiz/karar.py`, `app/routers/karar.py`, `static/karar.js`, `tests/test_karar.py`).

| Özellik | Soru | Uç nokta |
|---|---|---|
| **Kar küreme önceliği** | "Ekipleri önce hangi yola gönderelim?" Seçilen saatte kapalı her yol tek tek açılmış sayılır; kaç köy / kaç kişi yeniden hastaneye ulaşır, ulaşan köylerin rotası ne kadar kısalır. En faydalıdan sıralı. | `GET /karar/kureme-onceligi?saat=03&arac=4x4` |
| **En erken güvenli çıkış** | "Çatakbaşı'ndan ambulans en erken kaçta çıkabilir?" Verilen saatten 23:00'e kadar hastaneye ulaşılabilen ilk saat, o saatteki rota ve şu an neden çıkılamadığı. | `GET /karar/en-erken-cikis?kaynak=K03&arac=4x4&saat=03` |
| **24 saatlik ulaşılabilirlik** | 16 köy × 24 saat: normal araç / yalnız 4x4 / hiçbir araç; saat saat ulaşımsız nüfus. | `GET /karar/ulasilabilirlik` |

- Arayüzde **Karar destek** sekmesi: ısı haritası (hücreye tıklayınca o saatin küreme önceliği ve en erken çıkış hesaplanır), küreme tablosu, en erken çıkış paneli.
- **Ajan** bu iki soruyu da anlar (`"niyet": "rota" | "en_erken" | "kureme"`); çekirdeği `/arac/en-erken-cikis` ve `/arac/kureme-onceligi` (anahtarlı) ile çağırır. Örnekler:
  - "Saat 03:00'te Çatakbaşı'ndan ambulans en erken kaçta çıkabilir?" → en erken 08:00, Hizan, maliyet 25,5 (Y09 → Y08)
  - "Saat 3'te önce hangi yolu açalım?" → 6 köy / 975 kişi ulaşımsız; önce Y18 (Taşlıyamaç, 230 kişi)
### Ekstra: haritada

| Özellik | Ne yapar | Nerede |
|---|---|---|
| **Haritada rota** | Haritada bir köye tıklayınca en yakın hastaneye rota kalın çizilir; kartta hastane, maliyet ve yollar. Ambulans (4x4) / standart araç seçilebilir, saat değişince rota yenilenir. | `static/rota.js` · `GET /rota` |
| **Ulaşılamayan köyler** | Seçilen saatte ambulansla bile hastaneye yolu kalmayan köyler kırmızı halkayla işaretlenir, altta özet: "6 köy, 975 kişi: …" | `static/rota.js` · `GET /karar/kureme-onceligi` |
| **Alternatif rota** | En iyi rotadaki bir yol kapanırsa kullanılacak ikinci en iyi rota, haritada mor kesikli çizgi: "Y18 kapanırsa Y19 → Y20 üzerinden Mutki, 30 birim" | `app/analiz/karar.py` · `GET /karar/alternatif-rota?kaynak=K06&arac=4x4&saat=07` |
| **Tahmini varış süresi** | Rota kartında dakika: yol tipine göre kış hızları (asfalt 60, stabilize 35, toprak 20 km/s). Ör. Taşlıyamaç → Mutki ~24 dk. | `static/rota.js` |
| **Saat oynatıcı** | Saat kaydırıcısının yanındaki "▶ oynat" düğmesi 24 saati birkaç saniyede oynatır; yollar ve rota saat saat değişir. | `static/saat.js` |

- Varsayım: küreme bir yolu tamamen açar (durum → açık). Tek yolla kurtarılamayan köyler (ör. birden çok yolu birden kapalı olan) listede kurtarılan olarak görünmez.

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
  routers/             yerlesimler.py · yollar.py (+ /rota) · durum.py · gorevler.py · hava.py · risk.py · arac.py · karar.py (ekstra)
  analiz/              ulasim.py (BFS) · s1.py · risk.py (risk motoru) · rota.py (Dijkstra) · gerekce.py · karar.py (ekstra)
  guvenlik.py          servisler arası anahtar (X-Servis-Anahtari → 401)
  hava_kaynagi.py      hava servisinden çek, alınamazsa son bilinen veri
ajan/                  karar ajanı: main.py (/sor) · cozumleyici.py · cekirdek.py · cevap.py · karar_cevap.py
hava_servisi/          hava servisi: main.py (/hava, /health)
docker/                cekirdek / ajan / hava Dockerfile'ları; docker-compose.yml kökte
static/                index.html, harita.js, saat.js, rota.js, karar.js, yollar.js, yerlesimler.js, durum.js, vendor/leaflet
data/                  yerlesimler.json, yollar.json, hava.json, ornek_testler.json, S1_kapatma_listesi.json
tests/                 pytest: api, hava, risk, rota, guvenlik, arac, gerekce, ajan, hava_servisi
.github/               workflows/test.yml (CI), pull_request_template.md
```

## Sürpriz görevler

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
- **Testler:** `pytest -v`, toplam 263 test (Modül 1–3, S1 ve ekstralar). GitHub Actions her push ve PR'da testleri çalıştırır, `docker compose up` ile üç servisi ayağa kaldırıp örnek soruyu ve hava kapalıyken "son bilinen" cevabını dener.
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
- **Ekstralar:** karar destek (küreme önceliği, en erken çıkış, 24 saatlik tablo), haritada rota, ulaşılamayan köyler, alternatif rota, saat oynatıcı. İster tablosunun altında listelenir.

Kartlar ve ilerleme GitHub Issues / Projects panosunda. Hangi isterin nerede olduğu en alttaki tabloda.

## İsterler: dosya ve uç nokta tablosu

Üç modül tek bir projedir: hepsi `app/` (çekirdek), `static/` (arayüz) ve `tests/` içinde birlikte durur. Ayrı klasör yalnızca Modül 3 servisleri içindir: `ajan/` (karar ajanı) ve `hava_servisi/` (hava servisi). Çekirdek servis `app/` klasörüdür.

| İster | Ne yapıyor | Dosya | Uç nokta | Durum |
|---|---|---|---|---|
| 1.1 | JSON'ları içe aktarıp SQLite'a yazar | `app/import_data.py`, `app/db.py`, `app/main.py` (açılışta yükleme) | açılışta otomatik · `python -m app.import_data` | Yapıldı |
| 1.2 | Yerleşim listesi: ilçe filtresi, rakım/nüfus sıralaması | `app/routers/yerlesimler.py`, `static/yerlesimler.js` | `GET /yerlesimler` | Yapıldı |
| 1.3 | Yol listesi: durum, tip, hava bölgesi filtresi | `app/routers/yollar.py`, `static/yollar.js` | `GET /yollar`, `GET /yollar/{id}` | Yapıldı |
| 1.4 | Leaflet haritası, yollar durumuna göre renkli | `static/harita.js`, `static/index.html`, `static/vendor/leaflet/` | `GET /harita`, `GET /` | Yapıldı |
| 1.5 | Elle durum değiştirme ve geçmiş (kim, zaman, eski, yeni, gerekçe) | `app/routers/durum.py`, `static/durum.js` | `PATCH /yollar/{id}/durum`, `GET /yollar/{id}/gecmis`, `GET /gecmis` | Yapıldı |
| 1.6 | Yerleşim detayı: bağlı yollar ve komşular | `app/routers/yerlesimler.py`, `static/yerlesimler.js` | `GET /yerlesimler/{id}` | Yapıldı |
| 1.7 | REST API, olmayan kayıt 404, geçersiz değer 400 | `app/common.py`, `app/main.py`, `tests/test_api.py` | tüm uçlar · Swagger `GET /docs` | Yapıldı |
| 1.8 | README | `README.md` | – | Yapıldı |
| 2.1 | Saatlik hava verisi, ilçe ve saat filtresi | `app/routers/hava.py`, `app/import_data.py`, `data/hava.json`, `tests/test_hava.py` | `GET /hava?ilce=&saat=` | Yapıldı |
| 2.2 | Risk motoru: skor, hesaplanan ve nihai durum | `app/analiz/risk.py`, `app/routers/risk.py`, `tests/test_risk.py` | `GET /risk?saat=`, `GET /risk/{id}?saat=` | Yapıldı |
| 2.3 | Rota motoru (Dijkstra): araç tipine göre en yakın hastane | `app/analiz/rota.py`, `app/routers/yollar.py`, `tests/test_rota.py` | `GET /rota?kaynak=&arac=&saat=` | Yapıldı |
| 2.4 | Haritada saat seçici, yollar o saatteki nihai duruma göre renklenir | `static/saat.js`, `static/harita.js` | `GET /risk?saat=` | Yapıldı |
| 2.5 | Birim testleri (risk en az 3, rota en az 2) ve `ornek_testler.json` | `tests/test_risk.py` (19), `tests/test_rota.py` (10), `data/ornek_testler.json` | `pytest -v` | Yapıldı |
| 2.6 | Git akışı: `dev`, feature branch, PR | `.github/pull_request_template.md`, bu README "Git akışı" | GitHub PR'lar | Yapıldı |
| 2.7 | CI: her push ve PR'da testler | `.github/workflows/test.yml` | GitHub Actions | Yapıldı |
| 3.1 | Çekirdek ve ajan ayrı servis, aralarında `X-Servis-Anahtari` ile doğrulama (yanlış/eksik → 401) | `app/guvenlik.py`, `app/routers/arac.py`, `ajan/cekirdek.py`, `tests/test_guvenlik.py` | `GET /arac/yerlesim-bul`, `GET /arac/rota` (çekirdek, anahtar ister) | Yapıldı |
| 3.2 | Ajan doğal dil soruyu çözümler, çekirdeği araç olarak çağırır, gerekçeli JSON döner | `ajan/main.py`, `ajan/cozumleyici.py`, `ajan/cekirdek.py`, `app/analiz/gerekce.py`, `tests/test_ajan.py`, `tests/test_arac.py`, `tests/test_gerekce.py` | `POST /sor` (ajan, 8001) | Yapıldı |
| 3.3 | Sayıları yalnız motor hesaplar, metindeki sayılar doğrulanır | `ajan/cevap.py`, `tests/test_ajan.py` | `POST /sor` (`yontem`: llm / kural) | Yapıldı |
| 3.4 | Tek komutla çalışma, her serviste `/health`, ajan adımları loglanır | `docker-compose.yml`, `docker/cekirdek.Dockerfile`, `docker/ajan.Dockerfile`, `docker/hava.Dockerfile`, `.env.example`, `render.yaml` | `docker compose up --build` · `GET /health` (8000, 8001, 8002) | Yapıldı |
| 3.5 | Hava servisi yokken çökmez, son bilinen veriyle cevaplar ve belirtir | `hava_servisi/main.py`, `app/hava_kaynagi.py`, `tests/test_hava_servisi.py` | `GET /hava` (hava servisi, 8002) · cevapta `"hava_verisi": "son bilinen"` | Yapıldı |

Yapılmayan ister yok; tüm isterler testlerle ve canlı demoda denendi. `data/ornek_testler.json` içindeki 7 örneğin hepsi testlerde doğrulanır. 3.5 denemesi: `docker compose stop hava`, aynı soruyu sor, cevap `"hava_verisi": "son bilinen"` ve uyarı cümlesiyle gelir.

Ekstralar (isterlerin dışında, bonus): karar destek sekmesi ve `GET /karar/*` uçları (`app/analiz/karar.py`, `app/routers/karar.py`, `static/karar.js`), haritada rota, alternatif rota ve tahmini varış süresi (`static/rota.js`, `GET /karar/alternatif-rota`), ulaşılamayan köyler uyarısı (`static/rota.js`), saat oynatıcı (`static/saat.js`). Ajan da küreme ve en erken çıkış sorularını anlar (`ajan/karar_cevap.py`).
