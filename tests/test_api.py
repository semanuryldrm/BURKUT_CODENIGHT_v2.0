"""API testleri.  Sorumlu: Semanur (#16)  Çalıştırma: pytest"""
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_saglik():
    assert client.get("/saglik").json() == {"durum": "ok"}


def test_arayuz_aciliyor():
    assert client.get("/").status_code == 200


def test_s1_kapanislar_ve_ulasimsiz_koyler(tmp_path, monkeypatch):
    """S1: AKOM kapanışları sonrası 4 köy (K03, K04, K05, K08), toplam nüfus 915."""
    import app.db as dbmod
    monkeypatch.setattr(dbmod, "DB_PATH", tmp_path / "s1.db")
    with TestClient(app) as c:
        r = c.post("/gorevler/s1/kapanislar")
        assert r.status_code == 200
        analiz = r.json()["analiz"]
        assert [k["id"] for k in analiz["koyler"]] == ["K03", "K04", "K05", "K08"]
        assert analiz["toplam_nufus"] == 915
        # ikinci aktarım geçmişte kopya oluşturmaz
        assert c.post("/gorevler/s1/kapanislar").json()["kapatilan"] == []
        assert c.get("/analiz/ulasimsiz-koyler").json()["toplam_nufus"] == 915
