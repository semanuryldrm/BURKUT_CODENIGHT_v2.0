"""2.1 Hava verisi testleri.  Sorumlu: Semanur (#26)"""
import pytest


def test_hava_168_kayit(client):
    assert len(client.get("/hava").json()) == 7 * 24


def test_hava_ilce_ve_saat(client):
    kayitlar = client.get("/hava", params={"ilce": "Hizan", "saat": "05"}).json()
    assert len(kayitlar) == 1
    k = kayitlar[0]
    assert k["ilce"] == "Hizan" and k["saat"] == 5
    assert {"kar_cm", "ruzgar_kmh", "sicaklik_c"} <= k.keys()


@pytest.mark.parametrize("saat", ["5", "05", "05:00"])
def test_hava_saat_bicimleri(client, saat):
    assert len(client.get("/hava", params={"saat": saat}).json()) == 7


@pytest.mark.parametrize("params", [{"ilce": "Bitlis"}, {"saat": "24"}, {"saat": "aa"}, {"saat": "05:30"}])
def test_hava_gecersiz_400(client, params):
    r = client.get("/hava", params=params)
    assert r.status_code == 400 and "hata" in r.json()
