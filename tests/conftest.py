"""Her test kendi geçici veritabanıyla çalışır; gerçek kis_kalkani.db'ye dokunulmaz."""
import pytest
from fastapi.testclient import TestClient

import app.db as dbmod
from app.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(dbmod, "DB_PATH", tmp_path / "test.db")
    with TestClient(app) as c:  # açılışta tablolar oluşur ve JSON'lar yüklenir
        yield c
