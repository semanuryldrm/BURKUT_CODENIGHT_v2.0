"""API testleri.  Sorumlu: Semanur (#16)  Çalıştırma: pytest"""
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_saglik():
    assert client.get("/saglik").json() == {"durum": "ok"}


def test_arayuz_aciliyor():
    assert client.get("/").status_code == 200
