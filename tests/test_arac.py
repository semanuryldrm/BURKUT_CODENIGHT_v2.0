"""3.2 Ajan araçları testleri: /arac/yerlesim-bul ve /arac/rota.  Sorumlu: İlayda (#48)

Taze veritabanıyla (conftest), S1 uygulanmadan. Kabul örneği plan bölüm 2:
K06 Taşlıyamaç, 4x4, saat 10 -> Mutki, maliyet 17, Y18 -> Y17.
"""
import pytest

from app.routers.arac import normalize, yerlesim_bul

ANAHTAR = "test-anahtari"
BASLIK = {"X-Servis-Anahtari": ANAHTAR}


@pytest.fixture
def cekirdek(client, monkeypatch):
    monkeypatch.setenv("SERVIS_ANAHTARI", ANAHTAR)
    monkeypatch.delenv("HAVA_SERVIS_URL", raising=False)  # yerel hava.json
    return client


def rota(c, **params):
    return c.get("/arac/rota", params=params, headers=BASLIK)


# ---------- anahtar (3.1) ----------

@pytest.mark.parametrize("yol", ["/arac/yerlesim-bul?ad=Mutki", "/arac/rota?kaynak=K06&arac=4x4&saat=10"])
@pytest.mark.parametrize("baslik", [{}, {"X-Servis-Anahtari": "yanlis"}])
def test_arac_uclari_anahtarsiz_401(cekirdek, yol, baslik):
    r = cekirdek.get(yol, headers=baslik)
    assert r.status_code == 401 and "hata" in r.json()


def test_arac_uclari_dogru_anahtarla_200(cekirdek):
    assert cekirdek.get("/arac/yerlesim-bul?ad=Mutki", headers=BASLIK).status_code == 200


# ---------- yerleşim bulma ----------

def test_normalize():
    assert normalize("TAŞLIYAMAÇ") == normalize("taslıyamac") == normalize("Tasliyamac") == "tasliyamac"
    assert normalize("Güroymak'a") == "guroymaka"
    assert normalize("İLICAK") == normalize("Ilıcak") == "ilicak"


@pytest.mark.parametrize("ad, beklenen_id, eslesme", [
    ("taslıyamac", "K06", "tam"),      # plan örneği
    ("Taşlıyamaç", "K06", "tam"),
    ("TAŞLIYAMAÇ", "K06", "tam"),
    ("K06", "K06", "tam"),             # id ile
    ("Taşlıyamaç'tan", "K06", "yakın"),  # ekli yazım
    ("Mutki'ye", "MUT", "yakın"),
    ("taslyamac", "K06", "yakın"),     # yazım hatası
    ("guroymak", "GUR", "tam"),
    ("ılıcak", "K02", "tam"),
    ("sariciçek", "K08", "tam"),
    ("Bitlis", "M", "yakın"),          # "Bitlis Merkez"
])
def test_yerlesim_bul(cekirdek, ad, beklenen_id, eslesme):
    r = cekirdek.get("/arac/yerlesim-bul", params={"ad": ad}, headers=BASLIK)
    assert r.status_code == 200
    veri = r.json()
    assert veri["id"] == beklenen_id and veri["eslesme"] == eslesme
    assert {"id", "ad", "tur", "ilce", "lat", "lon"} <= veri.keys()


def test_yerlesim_bul_plan_bicimi(cekirdek):
    veri = cekirdek.get("/arac/yerlesim-bul?ad=taslıyamac", headers=BASLIK).json()
    assert (veri["id"], veri["ad"], veri["tur"]) == ("K06", "Taşlıyamaç", "koy")


@pytest.mark.parametrize("ad", ["Ankara", "xyz", "Van"])
def test_yerlesim_bulunamaz_404(cekirdek, ad):
    r = cekirdek.get("/arac/yerlesim-bul", params={"ad": ad}, headers=BASLIK)
    assert r.status_code == 404 and "bulunamadı" in r.json()["hata"]


@pytest.mark.parametrize("params", [{}, {"ad": ""}, {"ad": "  '' "}])
def test_yerlesim_bul_bos_ad_400(cekirdek, params):
    assert cekirdek.get("/arac/yerlesim-bul", params=params, headers=BASLIK).status_code == 400


def test_yerlesim_bul_saf_fonksiyon():
    yerler = [{"id": "A1", "ad": "Çatakbaşı"}, {"id": "A2", "ad": "Çatak"}]
    assert yerlesim_bul(yerler, "catakbasina")[0]["id"] == "A1"  # en uzun eşleşen ad
    assert yerlesim_bul(yerler, "catak") == (yerler[1], "tam")
    assert yerlesim_bul(yerler, "") == (None, None)


# ---------- rota aracı ----------

def test_taslıyamac_kabul_ornegi(cekirdek):
    r = rota(cekirdek, kaynak="K06", arac="4x4", saat="10")
    assert r.status_code == 200
    veri = r.json()
    assert veri["sonuc"] == "ULAŞILDI"
    assert (veri["hedef"], veri["hedef_ad"], veri["maliyet"]) == ("MUT", "Mutki", 17.0)
    assert veri["yollar"] == ["Y18", "Y17"]
    assert veri["guzergah"] == ["K06", "K07", "MUT"]
    assert isinstance(veri["gerekce"], list)
    assert veri["hava_verisi"] == "güncel" and "hava_zamani" in veri
    assert (veri["kaynak"], veri["kaynak_ad"], veri["arac"], veri["saat"]) == ("K06", "Taşlıyamaç", "4x4", 10)


@pytest.mark.parametrize("saat", ["10", "10:00", "010"])
def test_rota_saat_bicimleri(cekirdek, saat):
    assert rota(cekirdek, kaynak="K06", arac="4x4", saat=saat).json()["maliyet"] == 17.0


def test_rota_standart_riskli_yollar_gerekcede(cekirdek):
    veri = rota(cekirdek, kaynak="K06", arac="standart", saat="10").json()
    assert veri["hedef"] == "MUT"
    assert [g["yol_id"] for g in veri["gerekce"]] == ["Y19", "Y20"]
    assert set(veri["gerekce"][0]) >= {"yol_id", "durum", "skor", "etkenler", "manuel_durum", "neden"}


def test_rota_ulasilamaz_gerekceyle(cekirdek):
    veri = rota(cekirdek, kaynak="K03", arac="standart", saat="10").json()
    assert veri["sonuc"] == "ULAŞILAMAZ"
    assert veri["hedef"] is None and veri["maliyet"] is None and veri["yollar"] == []
    assert {g["yol_id"] for g in veri["gerekce"]} == {"Y09", "Y10", "Y12"}


def test_rota_motorla_ayni(cekirdek):
    """3.3: sayılar yalnız çekirdekten. /arac/rota, tarayıcının /rota ucuyla aynı sonucu verir."""
    for kaynak, arac in [("K06", "4x4"), ("K09", "standart"), ("K03", "standart")]:
        a = rota(cekirdek, kaynak=kaynak, arac=arac, saat="07").json()
        b = cekirdek.get("/rota", params={"kaynak": kaynak, "arac": arac, "saat": "07"}).json()
        assert {k: a[k] for k in b} == b


def test_rota_hava_servisi_kapaliysa_son_bilinen(cekirdek, monkeypatch):
    # 3.5: hava servisine ulaşılamıyor (kapalı port). Çekirdek çökmez, son bilinen veriyle hesaplar.
    monkeypatch.setenv("HAVA_SERVIS_URL", "http://127.0.0.1:9")
    r = rota(cekirdek, kaynak="K06", arac="4x4", saat="10")
    assert r.status_code == 200
    veri = r.json()
    assert veri["hava_verisi"] == "son bilinen"
    assert (veri["hedef"], veri["maliyet"], veri["yollar"]) == ("MUT", 17.0, ["Y18", "Y17"])


@pytest.mark.parametrize("params", [
    {"arac": "4x4", "saat": "10"},                       # kaynak yok
    {"kaynak": "K06", "saat": "10"},                     # araç yok
    {"kaynak": "K06", "arac": "4x4"},                    # saat yok
    {"kaynak": "K06", "arac": "bisiklet", "saat": "10"},
    {"kaynak": "K06", "arac": "4x4", "saat": "24"},
    {"kaynak": "K06", "arac": "4x4", "saat": "10:30"},
])
def test_rota_gecersiz_400(cekirdek, params):
    r = rota(cekirdek, **params)
    assert r.status_code == 400 and "hata" in r.json()


def test_rota_olmayan_kaynak_404(cekirdek):
    r = rota(cekirdek, kaynak="K99", arac="4x4", saat="10")
    assert r.status_code == 404 and "hata" in r.json()
