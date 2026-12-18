"""Hava servisi ve çekirdeğin son bilinen veri yedeği (Modül 3, ister 3.5).  Sorumlu: Semanur (#53)"""
import httpx
import pytest
from fastapi.testclient import TestClient

import app.db as dbmod
from app.hava_kaynagi import SON_BILINEN, GUNCEL, hava_hazirla
from hava_servisi.main import app as hava_app

ANAHTAR = "test-anahtari"
BASLIK = {"X-Servis-Anahtari": ANAHTAR}


@pytest.fixture
def hava(monkeypatch):
    monkeypatch.setenv("SERVIS_ANAHTARI", ANAHTAR)
    return TestClient(hava_app)


# --- hava servisi -----------------------------------------------------------

def test_health_anahtarsiz(hava):
    r = hava.get("/health")
    assert r.status_code == 200
    assert r.json()["servis"] == "hava" and r.json()["kayit"] == 168


@pytest.mark.parametrize("baslik", [{}, {"X-Servis-Anahtari": "yanlis"}])
def test_anahtar_eksik_veya_yanlis_401(hava, baslik):
    r = hava.get("/hava", headers=baslik)
    assert r.status_code == 401 and "hata" in r.json()


def test_anahtar_tanimsizsa_kimse_giremez(monkeypatch):
    monkeypatch.delenv("SERVIS_ANAHTARI", raising=False)
    assert TestClient(hava_app).get("/hava", headers={"X-Servis-Anahtari": ""}).status_code == 401


def test_hava_filtre_ve_bicim(hava):
    r = hava.get("/hava", params={"ilce": "Hizan", "saat": "05:00"}, headers=BASLIK)
    assert r.status_code == 200
    assert r.json() == [{"ilce": "Hizan", "saat": 5, "kar_cm": 42, "ruzgar_kmh": 50, "sicaklik_c": -12}]
    assert len(hava.get("/hava", params={"saat": "10"}, headers=BASLIK).json()) == 7


@pytest.mark.parametrize("params", [{"ilce": "Van"}, {"saat": "24"}, {"saat": "x"}])
def test_hava_gecersiz_400(hava, params):
    assert hava.get("/hava", params=params, headers=BASLIK).status_code == 400


# --- çekirdek: hava_hazirla --------------------------------------------------

@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(dbmod, "DB_PATH", tmp_path / "test.db")
    from app.import_data import ice_aktar
    ice_aktar()
    conn = dbmod.baglan()
    yield conn
    conn.close()


def test_url_yoksa_yerel_veri_guncel(db, monkeypatch):
    monkeypatch.delenv("HAVA_SERVIS_URL", raising=False)
    assert hava_hazirla(db, 10)["hava_verisi"] == GUNCEL


def test_servis_calisiyorsa_tablo_guncellenir(db, hava, monkeypatch):
    monkeypatch.setenv("HAVA_SERVIS_URL", "http://testserver")
    db.execute("UPDATE hava SET kar_cm = 0 WHERE saat = 10")  # eski veri gibi
    db.commit()
    sonuc = hava_hazirla(db, 10, istemci=hava)
    assert sonuc["hava_verisi"] == GUNCEL and sonuc["hava_zamani"]
    assert db.execute("SELECT COUNT(*) FROM hava WHERE saat = 10 AND kar_cm > 0").fetchone()[0] > 0


def _kapali_servis(request):
    raise httpx.ConnectError("bağlantı reddedildi", request=request)


@pytest.mark.parametrize("handler", [
    _kapali_servis,
    lambda r: httpx.Response(500, json={"hata": "çöktü"}),
    lambda r: httpx.Response(401, json={"hata": "anahtar"}),
    lambda r: httpx.Response(200, json=[]),
    lambda r: httpx.Response(200, text="bozuk"),
])
def test_servis_alinamazsa_son_bilinen_veri(db, monkeypatch, handler):
    monkeypatch.setenv("HAVA_SERVIS_URL", "http://hava:8002")
    once = db.execute("SELECT * FROM hava WHERE saat = 10 ORDER BY ilce").fetchall()
    sonuc = hava_hazirla(db, 10, istemci=httpx.Client(transport=httpx.MockTransport(handler)))
    assert sonuc["hava_verisi"] == SON_BILINEN  # çökmez, bayrak koyar
    sonra = db.execute("SELECT * FROM hava WHERE saat = 10 ORDER BY ilce").fetchall()
    assert [tuple(s) for s in once] == [tuple(s) for s in sonra]  # veri silinmez


def test_son_bilinen_zaman_onceki_basarili_guncelleme(db, hava, monkeypatch):
    monkeypatch.setenv("HAVA_SERVIS_URL", "http://testserver")
    ilk = hava_hazirla(db, 7, istemci=hava)
    sonra = hava_hazirla(db, 7, istemci=httpx.Client(transport=httpx.MockTransport(_kapali_servis)))
    assert sonra == {"hava_verisi": SON_BILINEN, "hava_zamani": ilk["hava_zamani"], "kaynak": "veritabanı"}


def test_risk_motoru_son_bilinen_veriyle_calisir(db, monkeypatch):
    from app.analiz.risk import tum_yollar_risk
    monkeypatch.setenv("HAVA_SERVIS_URL", "http://hava:8002")
    hava_hazirla(db, 10, istemci=httpx.Client(transport=httpx.MockTransport(_kapali_servis)))
    assert len(tum_yollar_risk(db, 10)) == 30


def test_ana_sayfa_bilgi(hava):
    r = hava.get("/")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    assert "/health" in r.text and "son bilinen" in r.text
