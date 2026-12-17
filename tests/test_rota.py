"""2.3 Rota motoru testleri.  Sorumlu: Ertuğrul (#33)"""
import json
from pathlib import Path

import pytest

import app.analiz.rota as rota_modulu
from app.analiz.rota import en_yakin_hastane

ORNEKLER = json.loads(
    (Path(__file__).resolve().parent.parent / "data" / "ornek_testler.json").read_text(encoding="utf-8")
)
ROTA_ORNEKLERI = [o for o in ORNEKLER if "sorgu" in o]


def yol(id, baslangic, bitis, km, durum="acik"):
    return {"id": id, "baslangic": baslangic, "bitis": bitis, "uzunluk_km": km, "durum": durum}


# ---------- Saf çekirdek: elle kurulmuş küçük graflar (H = hastane) ----------

def test_riskli_kisa_yol_yerine_uzun_acik_yol_secilir():
    # Riskli 10 km -> maliyet 15. Açık 6 + 6 km -> maliyet 12.
    yollar = [yol("R", "A", "H", 10, "riskli"), yol("X", "A", "B", 6), yol("Z", "B", "H", 6)]
    r = en_yakin_hastane(yollar, {"H"}, "A", "4x4")
    assert (r["maliyet"], r["yollar"], r["guzergah"]) == (12, ["X", "Z"], ["A", "B", "H"])


def test_riskli_yol_bir_bucuk_kat_sayilir():
    r = en_yakin_hastane([yol("R", "A", "H", 10, "riskli")], {"H"}, "A", "4x4")
    assert r["maliyet"] == 15


def test_riskli_yoldan_standart_gecemez_4x4_gecer():
    yollar = [yol("R", "A", "H", 10, "riskli")]
    r = en_yakin_hastane(yollar, {"H"}, "A", "standart")
    assert r == {"sonuc": "ULAŞILAMAZ", "hedef": None, "maliyet": None, "yollar": [], "guzergah": []}
    assert en_yakin_hastane(yollar, {"H"}, "A", "4x4")["sonuc"] == "ULAŞILDI"


@pytest.mark.parametrize("arac", ["standart", "4x4"])
def test_kapali_yol_hicbir_aracla_kullanilmaz(arac):
    yollar = [yol("K", "A", "H", 1, "kapali"), yol("U", "A", "H", 50)]
    assert en_yakin_hastane(yollar, {"H"}, "A", arac)["yollar"] == ["U"]
    assert en_yakin_hastane(yollar[:1], {"H"}, "A", arac)["sonuc"] == "ULAŞILAMAZ"


def test_en_dusuk_maliyetli_hastane_ve_cift_yon():
    # Yollar hastaneden köye doğru kayıtlı; ters yönde de gidilebilmeli.
    yollar = [yol("U", "H1", "A", 20), yol("Y", "H2", "A", 8)]
    r = en_yakin_hastane(yollar, {"H1", "H2"}, "A", "standart")
    assert (r["hedef"], r["maliyet"]) == ("H2", 8)


def test_kaynak_hastaneliyse_maliyet_sifir():
    r = en_yakin_hastane([], {"H"}, "H", "standart")
    assert (r["sonuc"], r["hedef"], r["maliyet"], r["yollar"]) == ("ULAŞILDI", "H", 0, [])


# ---------- GET /rota ----------

@pytest.mark.parametrize("ornek", ROTA_ORNEKLERI, ids=lambda o: o["sorgu"])
def test_ornek_testler_rota(client, ornek):
    kaynak = ornek["sorgu"].split()[0]  # "K06 en yakın hastane" -> "K06"
    r = client.get("/rota", params={"kaynak": kaynak, "arac": ornek["arac"], "saat": ornek["saat"]}).json()
    assert r["sonuc"] == "ULAŞILDI"
    assert r["hedef"] == ornek["beklenen_hedef"]
    assert r["maliyet"] == ornek["beklenen_maliyet"]
    assert r["yollar"] == ornek["beklenen_yollar"]


def test_rota_secilen_saatin_risk_durumunu_kullanir(client, monkeypatch):
    """Saat 3'te bütün yollar kapalıymış gibi yapılır: saat 3 ulaşılamaz, saat 7 ulaşılır."""
    def sahte_risk(db, saat):
        durum = "kapali" if saat == 3 else "acik"
        return [{"yol_id": r["id"], "durum": durum} for r in db.execute("SELECT id FROM yollar")]

    monkeypatch.setattr(rota_modulu, "tum_yollar_risk", sahte_risk)
    sonuc = lambda saat: client.get("/rota", params={"kaynak": "K06", "arac": "4x4", "saat": saat}).json()["sonuc"]
    assert sonuc("03") == "ULAŞILAMAZ"
    assert sonuc("07") == "ULAŞILDI"


def test_saat_verilmezse_elle_girilen_durum_kullanilir(client):
    client.patch("/yollar/Y21/durum", json={"yeni": "kapali", "kim": "Test", "gerekce": "Deneme"})
    r = client.get("/rota", params={"kaynak": "K09", "arac": "4x4"}).json()
    assert r["sonuc"] == "ULAŞILDI" and "Y21" not in r["yollar"]


@pytest.mark.parametrize("params,kod", [
    ({"kaynak": "YOK", "arac": "4x4", "saat": "07"}, 404),       # olmayan kaynak
    ({"kaynak": "K06", "arac": "tank", "saat": "07"}, 400),      # geçersiz araç
    ({"kaynak": "K06", "arac": "4x4", "saat": "24"}, 400),       # geçersiz saat
    ({"kaynak": "K06", "saat": "07"}, 400),                      # araç eksik
])
def test_rota_hatalari(client, params, kod):
    r = client.get("/rota", params=params)
    assert r.status_code == kod and "hata" in r.json()
