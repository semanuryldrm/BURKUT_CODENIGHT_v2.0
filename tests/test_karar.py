"""Karar destek (ekstra) testleri: kar küreme önceliği, en erken çıkış, 24 saatlik tablo, ajan niyeti."""
from ajan.karar_cevap import arac_kureme, niyet_bul
from app.analiz.karar import en_erken_cikis, hucre, kureme_onceligi


def yol(id, a, b, km, durum="acik"):
    return {"id": id, "baslangic": a, "bitis": b, "uzunluk_km": km, "durum": durum}


KOYLER = [{"id": "A", "nufus": 500}, {"id": "B", "nufus": 100}]


# ---------- Saf fonksiyonlar ----------

def test_kureme_en_cok_nufusu_kurtaran_yol_once():
    # A ve B kapalı yollarla kopuk; Y1 açılırsa A (500), Y2 açılırsa B (100) kurtulur.
    yollar = [yol("Y1", "A", "H", 10, "kapali"), yol("Y2", "B", "H", 5, "kapali")]
    s = kureme_onceligi(yollar, {"H"}, KOYLER, "4x4")
    assert s["ulasimsiz_koyler"] == ["A", "B"] and s["ulasimsiz_nufus"] == 600
    assert [o["yol_id"] for o in s["oneriler"]] == ["Y1", "Y2"]
    assert s["oneriler"][0]["kurtarilan_nufus"] == 500 and s["oneriler"][0]["sira"] == 1


def test_kureme_ulasilan_koyde_rota_kisalmasini_sayar():
    # A zaten 20 km'lik açık yolla ulaşıyor; kapalı 5 km'lik Y2 açılırsa 15 birim kısalır.
    yollar = [yol("Y1", "A", "H", 20), yol("Y2", "A", "H", 5, "kapali")]
    o = kureme_onceligi(yollar, {"H"}, [{"id": "A", "nufus": 10}], "standart")["oneriler"][0]
    assert (o["kurtarilan_nufus"], o["maliyet_kazanci"], o["fayda"]) == (0, 15, True)


def test_kureme_riskli_yol_standart_icin_acilmaz_sayilmaz():
    # Kapalı olmayan (riskli) yollar küreme listesine girmez.
    s = kureme_onceligi([yol("Y1", "A", "H", 10, "riskli")], {"H"}, [{"id": "A", "nufus": 1}], "standart")
    assert s["oneriler"] == [] and s["ulasimsiz_koyler"] == ["A"]


def test_en_erken_ilk_acik_saati_bulur():
    saatlik = {s: [yol("Y1", "A", "H", 10, "kapali" if s < 8 else "acik")] for s in range(24)}
    r = en_erken_cikis(saatlik, {"H"}, "A", "standart", 3)
    assert (r["saat"], r["bekleme_saat"], r["maliyet"]) == (8, 5, 10)


def test_en_erken_gun_icinde_acilmazsa_ulasilamaz():
    saatlik = {s: [yol("Y1", "A", "H", 10, "kapali")] for s in range(24)}
    assert en_erken_cikis(saatlik, {"H"}, "A", "4x4", 0)["sonuc"] == "ULAŞILAMAZ"


def test_hucre_seviyeleri():
    assert hucre([yol("Y1", "A", "H", 10)], {"H"}, "A")["seviye"] == "standart"
    assert hucre([yol("Y1", "A", "H", 10, "riskli")], {"H"}, "A")["seviye"] == "4x4"
    assert hucre([yol("Y1", "A", "H", 10, "kapali")], {"H"}, "A")["seviye"] == "yok"


# ---------- API (gerçek veri) ----------

def test_api_kureme_saat_03(client):
    v = client.get("/karar/kureme-onceligi?saat=03&arac=4x4").json()
    assert v["ulasimsiz_nufus"] == 975
    assert v["oneriler"][0]["yol_id"] == "Y18" and v["oneriler"][0]["kurtarilan_koyler"] == ["K06"]


def test_api_en_erken_catakbasi(client):
    v = client.get("/karar/en-erken-cikis?kaynak=K03&arac=4x4&saat=03").json()
    assert (v["saat"], v["hedef"], v["maliyet"], v["yollar"]) == (8, "HIZ", 25.5, ["Y09", "Y08"])
    assert {g["yol_id"] for g in v["simdi_gerekce"]} == {"Y09", "Y10", "Y12"}


def test_api_ulasilabilirlik_tablosu(client):
    v = client.get("/karar/ulasilabilirlik").json()
    assert len(v["koyler"]) == 16 and all(len(k["saatler"]) == 24 for k in v["koyler"])
    assert v["saatlik_ulasimsiz_nufus"][3] == 975 and v["saatlik_ulasimsiz_nufus"][12] == 0


def test_api_hatalar(client):
    assert client.get("/karar/kureme-onceligi?arac=bisiklet").status_code == 400
    assert client.get("/karar/en-erken-cikis?kaynak=K99").status_code == 404
    assert client.get("/karar/en-erken-cikis").status_code == 400
    assert client.get("/karar/ulasilabilirlik?").status_code == 200


def test_arac_uclari_anahtar_ister(client, monkeypatch):
    monkeypatch.setenv("SERVIS_ANAHTARI", "k")
    assert client.get("/arac/kureme-onceligi?saat=03").status_code == 401
    r = client.get("/arac/kureme-onceligi?saat=03", headers={"X-Servis-Anahtari": "k"})
    assert r.status_code == 200 and r.json()["hava_verisi"] == "güncel"


# ---------- Ajan niyeti ----------

def test_niyet_bul():
    assert niyet_bul("Saat 10:00'da Taşlıyamaç'tan ambulans çıkarsa hangi hastaneye gider, hangi yoldan?") == "rota"
    assert niyet_bul("Çatakbaşı'ndan ambulans en erken kaçta çıkabilir?") == "en_erken"
    assert niyet_bul("Saat 3'te önce hangi yolu açalım?") == "kureme"
    assert niyet_bul("Kar küreme önceliği nedir?") == "kureme"


def test_kureme_araci_varsayilan_4x4():
    assert arac_kureme("önce hangi yol?") == "4x4" and arac_kureme("araba için öncelik") == "standart"


def test_alternatif_rota_ikinci_en_iyi():
    from app.analiz.karar import alternatif_rota
    yollar = [
        {"id": "A", "baslangic": "K", "bitis": "H", "uzunluk_km": 5, "durum": "acik"},
        {"id": "B", "baslangic": "K", "bitis": "X", "uzunluk_km": 4, "durum": "acik"},
        {"id": "C", "baslangic": "X", "bitis": "H", "uzunluk_km": 4, "durum": "riskli"},
    ]
    alt = alternatif_rota(yollar, {"H"}, "K", "4x4")
    assert alt["yollar"] == ["B", "C"] and alt["maliyet"] == 10 and alt["kapanan_yol"] == "A"
    assert alternatif_rota(yollar, {"H"}, "K", "standart") is None


def test_alternatif_rota_ucu(client):
    r = client.get("/karar/alternatif-rota", params={"kaynak": "K06", "arac": "4x4", "saat": "07"})
    assert r.status_code == 200 and "alternatif" in r.json()
    assert client.get("/karar/alternatif-rota", params={"kaynak": "K99"}).status_code == 404
