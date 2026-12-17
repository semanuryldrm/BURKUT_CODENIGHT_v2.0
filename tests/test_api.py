"""API testleri (Modül 1 isterleri).  Sorumlu: Semanur (#16)

Çalıştırma: pytest -v
"""
import pytest

DURUM = "/yollar/{}/durum"


def degistir(client, yol, yeni, kim="Test", gerekce="Deneme"):
    return client.patch(DURUM.format(yol), json={"yeni": yeni, "kim": kim, "gerekce": gerekce})


# ---------- Genel ----------

def test_saglik_ve_arayuz(client):
    assert client.get("/saglik").json() == {"durum": "ok"}
    assert client.get("/").status_code == 200


# ---------- 1.1 İçe aktarma ----------

def test_11_veri_ice_aktarildi(client):
    yerler = client.get("/yerlesimler").json()
    assert len(yerler) == 23
    assert sum(y["tur"] == "merkez" for y in yerler) == 7
    assert all(y["hastane"] == 1 for y in yerler if y["tur"] == "merkez")
    assert len(client.get("/yollar").json()) == 30


def test_11_tekrar_aktarimda_kopya_yok(client):
    from app.import_data import ice_aktar
    ice_aktar()
    assert len(client.get("/yerlesimler").json()) == 23
    assert len(client.get("/yollar").json()) == 30


# ---------- 1.2 Yerleşim listesi ----------

def test_12_ilce_filtresi(client):
    yerler = client.get("/yerlesimler", params={"ilce": "Hizan"}).json()
    assert yerler and all(y["ilce"] == "Hizan" for y in yerler)


@pytest.mark.parametrize("alan,sutun", [("rakim", "rakim_m"), ("nufus", "nufus")])
@pytest.mark.parametrize("yon", ["asc", "desc"])
def test_12_siralama(client, alan, sutun, yon):
    yerler = client.get("/yerlesimler", params={"sirala": alan, "yon": yon}).json()
    degerler = [y[sutun] for y in yerler if y[sutun] is not None]
    assert degerler == sorted(degerler, reverse=(yon == "desc"))
    if alan == "nufus":  # nüfusu olmayan merkezler sonda
        assert all(y["nufus"] is None for y in yerler[-7:])


def test_12_gecersiz_siralama_400(client):
    assert client.get("/yerlesimler", params={"sirala": "ad"}).status_code == 400
    assert client.get("/yerlesimler", params={"sirala": "rakim", "yon": "yukari"}).status_code == 400


# ---------- 1.3 Yol listesi ----------

@pytest.mark.parametrize("alan,deger", [("durum", "acik"), ("tip", "toprak"), ("hava_bolgesi", "Güroymak")])
def test_13_tekli_filtreler(client, alan, deger):
    yollar = client.get("/yollar", params={alan: deger}).json()
    assert yollar and all(y[alan] == deger for y in yollar)


def test_13_birlikte_filtre(client):
    yollar = client.get("/yollar", params={"durum": "acik", "tip": "asfalt", "hava_bolgesi": "Merkez"}).json()
    assert all(y["durum"] == "acik" and y["tip"] == "asfalt" and y["hava_bolgesi"] == "Merkez" for y in yollar)


@pytest.mark.parametrize("alan", ["durum", "tip", "hava_bolgesi"])
def test_13_gecersiz_filtre_400(client, alan):
    r = client.get("/yollar", params={alan: "yok_boyle"})
    assert r.status_code == 400 and "hata" in r.json()


# ---------- 1.4 Harita verisi ----------

def test_14_harita_verisi(client):
    h = client.get("/harita").json()
    assert len(h["yerlesimler"]) == 23 and len(h["yollar"]) == 30
    yol = h["yollar"][0]
    for alan in ("baslangic_lat", "baslangic_lon", "bitis_lat", "bitis_lon", "durum"):
        assert yol[alan] is not None


# ---------- 1.5 Durum değiştirme + geçmiş ----------

def test_15_durum_degisir_ve_gecmise_yazilir(client):
    eski = client.get("/yollar/Y01").json()["durum"]
    r = degistir(client, "Y01", "kapali", kim="Semanur", gerekce="Yoğun tipi")
    assert r.status_code == 200
    assert client.get("/yollar/Y01").json()["durum"] == "kapali"

    kayit = client.get("/yollar/Y01/gecmis").json()[0]
    assert (kayit["kim"], kayit["eski"], kayit["yeni"], kayit["gerekce"]) == ("Semanur", eski, "kapali", "Yoğun tipi")
    assert kayit["zaman"]  # ne zaman


def test_15_gecmis_en_yeni_ustte(client):
    degistir(client, "Y01", "riskli")
    degistir(client, "Y01", "kapali")
    gecmis = client.get("/yollar/Y01/gecmis").json()
    assert [g["yeni"] for g in gecmis] == ["kapali", "riskli"]


@pytest.mark.parametrize("govde", [
    {"yeni": "cok_kotu", "kim": "x", "gerekce": "y"},   # geçersiz durum
    {"yeni": "kapali", "kim": "  ", "gerekce": "y"},    # boş kim
    {"yeni": "kapali", "kim": "x", "gerekce": ""},      # boş gerekçe
    {"yeni": "kapali"},                                 # eksik alan
    {"yeni": "acik", "kim": "x", "gerekce": "y"},       # zaten açık
])
def test_15_gecersiz_degisiklik_400_ve_gecmise_yazilmaz(client, govde):
    r = client.patch(DURUM.format("Y01"), json=govde)
    assert r.status_code == 400 and "hata" in r.json()
    assert client.get("/yollar/Y01/gecmis").json() == []
    assert client.get("/yollar/Y01").json()["durum"] == "acik"


# ---------- 1.6 Yerleşim detayı ----------

def test_16_bagli_yollar_ve_komsular(client):
    d = client.get("/yerlesimler/M").json()
    assert d["bagli_yollar"]
    assert all("M" in (y["baslangic"], y["bitis"]) for y in d["bagli_yollar"])
    # yollar çift yönlü: her komşunun detayında M de komşu olarak görünür
    for k in d["komsular"]:
        assert "M" in [x["id"] for x in client.get(f"/yerlesimler/{k['id']}").json()["komsular"]]


# ---------- 1.7 Hata kodları ----------

@pytest.mark.parametrize("istek", [
    ("get", "/yollar/Y99"),
    ("get", "/yollar/Y99/gecmis"),
    ("get", "/yerlesimler/YOK"),
])
def test_17_olmayan_kayit_404(client, istek):
    r = getattr(client, istek[0])(istek[1])
    assert r.status_code == 404 and "hata" in r.json()


def test_17_olmayan_yol_degistirme_404(client):
    assert degistir(client, "Y99", "kapali").status_code == 404


def test_17_gecersiz_durum_400(client):
    r = degistir(client, "Y01", "buzlu")
    assert r.status_code == 400
    assert "Geçersiz durum" in r.json()["hata"]


# ---------- Sürpriz görev S1 ----------

def test_s1_ulasimsiz_koyler(client):
    r = client.post("/gorevler/s1/kapanislar")
    assert r.status_code == 200
    analiz = r.json()["analiz"]
    assert [k["id"] for k in analiz["koyler"]] == ["K03", "K04", "K05", "K08"]
    assert analiz["toplam_nufus"] == 915
    assert client.post("/gorevler/s1/kapanislar").json()["kapatilan"] == []  # tekrar aktarımda kopya yok
    akom = [g for g in client.get("/gecmis").json() if g["kim"] == "AKOM"]
    assert len(akom) == 7
