"""2.2 Risk motoru testleri (ister 2.5, risk kısmı).  Sorumlu: İlayda (#30)

1) Sınır değerleri: saf fonksiyonlar, DB gerekmez.
2) Manuel kural: elle kapali / elle riskli / elle acik.
3) Kabul testi: data/ornek_testler.json'daki 5 yol, taze veritabanıyla (conftest).
"""
import json
from pathlib import Path

import pytest

from app.analiz.risk import nihai_durum, risk_skoru, skor_durumu

ORNEKLER = json.loads(
    (Path(__file__).resolve().parent.parent / "data" / "ornek_testler.json").read_text(encoding="utf-8")
)
YOL_ORNEKLERI = [o for o in ORNEKLER if "yol" in o]

# Hiçbir etkenin puan vermediği taban değerler; her test yalnızca bir alanı değiştirir.
YOL = {"tip": "asfalt", "en_yuksek_rakim_m": 1000}
HAVA = {"kar_cm": 0, "ruzgar_kmh": 0, "sicaklik_c": 0}


def etkenler(yol=None, hava=None):
    return risk_skoru({**YOL, **(yol or {})}, {**HAVA, **(hava or {})})[1]


# ---------- 1) Sınır değerleri ----------

def test_taban_skor_sifir():
    assert risk_skoru(YOL, HAVA) == (0, {"tip": 0, "kar": 0, "ruzgar": 0, "rakim": 0, "buzlanma": 0})


@pytest.mark.parametrize("tip, puan", [("asfalt", 0), ("stabilize", 1), ("toprak", 2)])
def test_yol_tipi(tip, puan):
    assert etkenler(yol={"tip": tip})["tip"] == puan


@pytest.mark.parametrize(
    "kar, puan", [(0, 0), (9, 0), (9.9, 0), (10, 1), (29.9, 1), (30, 2), (49.9, 2), (50, 3), (80, 3)]
)
def test_kar_sinirlari(kar, puan):
    assert etkenler(hava={"kar_cm": kar})["kar"] == puan


@pytest.mark.parametrize("ruzgar, puan", [(39, 0), (39.9, 0), (40, 1), (59.9, 1), (60, 2), (90, 2)])
def test_ruzgar_sinirlari(ruzgar, puan):
    assert etkenler(hava={"ruzgar_kmh": ruzgar})["ruzgar"] == puan


@pytest.mark.parametrize("sicaklik, puan", [(-9, 0), (-9.9, 0), (-10, 1), (-15, 1)])
def test_buzlanma_siniri(sicaklik, puan):
    assert etkenler(hava={"sicaklik_c": sicaklik})["buzlanma"] == puan


@pytest.mark.parametrize("rakim, puan", [(1799, 0), (1800, 1), (2100, 1)])
def test_rakim_siniri(rakim, puan):
    assert etkenler(yol={"en_yuksek_rakim_m": rakim})["rakim"] == puan


def test_skor_etkenlerin_toplami():
    skor, e = risk_skoru(
        {"tip": "toprak", "en_yuksek_rakim_m": 1900},
        {"kar_cm": 55, "ruzgar_kmh": 65, "sicaklik_c": -12},
    )
    assert e == {"tip": 2, "kar": 3, "ruzgar": 2, "rakim": 1, "buzlanma": 1}
    assert skor == 9


@pytest.mark.parametrize(
    "skor, durum", [(0, "acik"), (2, "acik"), (3, "riskli"), (4, "riskli"), (5, "kapali"), (9, "kapali")]
)
def test_skor_durumu(skor, durum):
    assert skor_durumu(skor) == durum


# ---------- 2) Manuel kural ----------

@pytest.mark.parametrize("hesaplanan", ["acik", "riskli", "kapali"])
def test_elle_kapali_her_zaman_kapali(hesaplanan):
    assert nihai_durum(hesaplanan, "kapali") == "kapali"


@pytest.mark.parametrize("hesaplanan, beklenen", [("acik", "riskli"), ("riskli", "riskli"), ("kapali", "kapali")])
def test_elle_riskli_en_az_riskli(hesaplanan, beklenen):
    assert nihai_durum(hesaplanan, "riskli") == beklenen


@pytest.mark.parametrize("hesaplanan", ["acik", "riskli", "kapali"])
def test_elle_acik_hesaplanani_kullanir(hesaplanan):
    assert nihai_durum(hesaplanan, "acik") == hesaplanan


# ---------- 3) Kabul testi ve uç noktalar ----------

@pytest.mark.parametrize("ornek", YOL_ORNEKLERI, ids=[o["yol"] for o in YOL_ORNEKLERI])
def test_ornek_testler_yollar(client, ornek):
    r = client.get(f"/risk/{ornek['yol']}", params={"saat": ornek["saat"]})
    assert r.status_code == 200
    veri = r.json()
    assert veri["skor"] == ornek["beklenen_skor"]
    assert veri["durum"] == ornek["beklenen_durum"]


def test_ornek_testler_bes_yol_var():
    assert len(YOL_ORNEKLERI) == 5


def test_risk_tum_yollar(client):
    liste = client.get("/risk", params={"saat": "05"}).json()
    assert len(liste) == 30
    assert set(liste[0]) == {"yol_id", "skor", "etkenler", "hesaplanan_durum", "manuel_durum", "durum"}


@pytest.mark.parametrize("saat", ["7", "07", "07:00"])
def test_risk_saat_bicimleri(client, saat):
    assert client.get("/risk/Y01", params={"saat": saat}).json()["skor"] == 2


def test_risk_elle_kapali_yol_kapali_kalir(client):
    # Y12 yollar.json'da elle kapali; hava en sakin saatte de olsa kapalı kalmalı.
    veri = client.get("/risk/Y12", params={"saat": "14"}).json()
    assert veri["manuel_durum"] == "kapali" and veri["durum"] == "kapali"


def test_risk_manuel_durumu_degistirmez(client):
    client.get("/risk", params={"saat": "03"})
    assert client.get("/yollar/Y29").json()["durum"] == "acik"


def test_risk_olmayan_yol_404(client):
    r = client.get("/risk/Y99", params={"saat": "05"})
    assert r.status_code == 404 and "hata" in r.json()


@pytest.mark.parametrize("params", [{}, {"saat": "24"}, {"saat": "-1"}, {"saat": "aa"}, {"saat": "05:30"}])
def test_risk_gecersiz_saat_400(client, params):
    for yol in ("/risk", "/risk/Y01"):
        r = client.get(yol, params=params)
        assert r.status_code == 400 and "hata" in r.json()
