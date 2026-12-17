"""3.1 Servis anahtarı ve /health testleri.  Sorumlu: İlayda (#47)

Anahtar doğrulama küçük bir deneme uygulamasıyla test edilir; /arac/* uçlarının
da 401 döndüğü tests/test_arac.py'de ayrıca denenir.
"""
import pytest
from fastapi import APIRouter, Depends, FastAPI
from fastapi.testclient import TestClient

from app.common import hata_yoneticilerini_kaydet
from app.guvenlik import servis_anahtari_dogrula

ANAHTAR = "test-anahtari"


@pytest.fixture
def deneme(monkeypatch):
    """Tek korumalı uç ve tek açık uç içeren deneme uygulaması."""
    monkeypatch.setenv("SERVIS_ANAHTARI", ANAHTAR)
    uygulama = FastAPI()
    hata_yoneticilerini_kaydet(uygulama)  # çekirdekle aynı {"hata": ...} biçimi
    korumali = APIRouter(dependencies=[Depends(servis_anahtari_dogrula)])

    @korumali.get("/gizli")
    def gizli():
        return {"ok": True}

    @uygulama.get("/acik")
    def acik():
        return {"ok": True}

    uygulama.include_router(korumali)
    return TestClient(uygulama)


def test_anahtarsiz_401(deneme):
    r = deneme.get("/gizli")
    assert r.status_code == 401
    assert "eksik" in r.json()["hata"]


def test_yanlis_anahtar_401(deneme):
    r = deneme.get("/gizli", headers={"X-Servis-Anahtari": "yanlis"})
    assert r.status_code == 401
    assert "yanlış" in r.json()["hata"]


def test_bos_anahtar_401(deneme):
    assert deneme.get("/gizli", headers={"X-Servis-Anahtari": ""}).status_code == 401


def test_dogru_anahtar_200(deneme):
    r = deneme.get("/gizli", headers={"X-Servis-Anahtari": ANAHTAR})
    assert r.status_code == 200 and r.json() == {"ok": True}


def test_korunmayan_uc_anahtarsiz_acik(deneme):
    assert deneme.get("/acik").status_code == 200


def test_sunucuda_anahtar_tanimsizsa_kimse_giremez(deneme, monkeypatch):
    monkeypatch.delenv("SERVIS_ANAHTARI")
    assert deneme.get("/gizli", headers={"X-Servis-Anahtari": ""}).status_code == 401
    assert deneme.get("/gizli", headers={"X-Servis-Anahtari": ANAHTAR}).status_code == 401


def test_health_anahtarsiz(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"durum": "ok", "servis": "cekirdek"}


def test_saglik_da_duruyor(client):
    assert client.get("/saglik").json() == {"durum": "ok"}


@pytest.mark.parametrize("yol", ["/yerlesimler", "/yollar", "/harita", "/risk?saat=10"])
def test_tarayici_uclari_anahtarsiz_acik(client, monkeypatch, yol):
    monkeypatch.setenv("SERVIS_ANAHTARI", ANAHTAR)
    assert client.get(yol).status_code == 200
