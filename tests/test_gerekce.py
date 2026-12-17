"""3.2 Gerekçe modülü testleri.  Sorumlu: İlayda (#49)

1) Saf testler: elle kurulmuş küçük graf (DB yok).
2) Gerçek veriyle: Taşlıyamaç (K06), ULAŞILAMAZ örneği, standart araçta riskli yol.
Sayıların risk motorundan geldiği de kontrol edilir.
"""
import pytest

import app.db as dbmod
from app.analiz.gerekce import etken_metni, gerekce_hesapla, gerekce_uret, neden_metni
from app.analiz.risk import tum_yollar_risk
from app.analiz.rota import en_yakin_hastane, rota_bul


def risk_satiri(yol_id, durum, skor=0, manuel="acik", hesaplanan=None, **etkenler):
    tum = {"tip": 0, "kar": 0, "ruzgar": 0, "rakim": 0, "buzlanma": 0, **etkenler}
    return {"yol_id": yol_id, "skor": skor, "etkenler": tum, "manuel_durum": manuel,
            "hesaplanan_durum": hesaplanan or durum, "durum": durum}


# ---------- 1) Saf testler ----------
#
#   K --Y1(riskli, 10 km)-- A --Y2(açık, 4 km)-- H (hastane)
#   K --Y3(kapalı)-- B
#   A --Y4(riskli)-- C

YOLLAR = [
    {"id": "Y1", "baslangic": "K", "bitis": "A", "tip": "toprak", "uzunluk_km": 10},
    {"id": "Y2", "baslangic": "A", "bitis": "H", "tip": "asfalt", "uzunluk_km": 4},
    {"id": "Y3", "baslangic": "K", "bitis": "B", "tip": "stabilize", "uzunluk_km": 3},
    {"id": "Y4", "baslangic": "A", "bitis": "C", "tip": "toprak", "uzunluk_km": 5},
]
RISKLER = [
    risk_satiri("Y1", "riskli", 3, kar=1, tip=2),
    risk_satiri("Y2", "acik", 0),
    risk_satiri("Y3", "kapali", 4, manuel="kapali", hesaplanan="riskli", kar=2, ruzgar=1, tip=1),
    risk_satiri("Y4", "riskli", 3, kar=1, tip=2),
]


def rota(arac):
    durumlu = [{**y, "durum": r["durum"]} for y, r in zip(YOLLAR, RISKLER)]
    return en_yakin_hastane(durumlu, {"H"}, "K", arac)


def test_etken_metni_sirasi_ve_sifirlar():
    assert etken_metni({"tip": 1, "kar": 2, "ruzgar": 1, "rakim": 0, "buzlanma": 0}, "stabilize") \
        == "kar +2, rüzgâr +1, stabilize +1"
    assert etken_metni({"tip": 0, "kar": 0, "ruzgar": 0, "rakim": 0, "buzlanma": 0}) == "puan veren etken yok"


def test_neden_elle_kapali_plan_ornegi():
    r = risk_satiri("Y12", "kapali", 4, manuel="kapali", hesaplanan="riskli", kar=2, ruzgar=1, tip=1)
    assert neden_metni("Y12", r, "stabilize") == "Y12 kapalı: elle kapatılmış (hava skoru 4: kar +2, rüzgâr +1, stabilize +1)"


def test_neden_elle_riskli_ve_hesaplanan_riskli():
    elle = risk_satiri("Y5", "riskli", 1, manuel="riskli", hesaplanan="acik", kar=1)
    assert neden_metni("Y5", elle, "asfalt").startswith("Y5 riskli: elle riskli girilmiş (hava skoru 1")
    hesap = risk_satiri("Y29", "riskli", 3, kar=1, tip=2)
    assert neden_metni("Y29", hesap, "toprak", ", standart araç geçemez") \
        == "Y29 riskli (skor 3: kar +1, toprak +2), standart araç geçemez"


def test_ulasildi_rotadaki_riskli_ve_gecilemeyen_yollar():
    r = rota("4x4")
    assert r["sonuc"] == "ULAŞILDI" and r["yollar"] == ["Y1", "Y2"]
    maddeler = gerekce_uret(r, YOLLAR, RISKLER, "4x4", "K")
    # Y1 rotada ve riskli; Y3 rotadaki K'ye bağlı ve kapalı; Y4 riskli ama 4x4 geçebilir -> yok
    assert [m["yol_id"] for m in maddeler] == ["Y1", "Y3"]
    assert maddeler[0]["neden"].endswith("rotada uzunluğu ×1,5 sayıldı")
    assert maddeler[1]["neden"].endswith("bu yüzden kullanılmadı")


def test_standart_aracta_riskli_yol_gerekcede():
    r = rota("standart")
    assert r["sonuc"] == "ULAŞILAMAZ"
    maddeler = gerekce_uret(r, YOLLAR, RISKLER, "standart", "K")
    # Bölge yalnızca {K}: sınırda Y1 (riskli) ve Y3 (kapalı) var.
    assert {m["yol_id"]: m["neden"] for m in maddeler} == {
        "Y1": "Y1 riskli (skor 3: kar +1, toprak +2), standart araç geçemez",
        "Y3": "Y3 kapalı: elle kapatılmış (hava skoru 4: kar +2, rüzgâr +1, stabilize +1), hiçbir araç geçemez",
    }


def test_madde_alanlari():
    madde = gerekce_uret(rota("4x4"), YOLLAR, RISKLER, "4x4", "K")[0]
    assert set(madde) == {"yol_id", "durum", "skor", "etkenler", "manuel_durum", "hesaplanan_durum", "neden"}


def test_kaynak_hastaneyse_bos_rota_ve_gecilemeyen_komsular():
    durumlu = [{**y, "durum": r["durum"]} for y, r in zip(YOLLAR, RISKLER)]
    r = en_yakin_hastane(durumlu, {"K"}, "K", "4x4")
    assert r["maliyet"] == 0 and r["yollar"] == []
    assert [m["yol_id"] for m in gerekce_uret(r, YOLLAR, RISKLER, "4x4", "K")] == ["Y3"]


# ---------- 2) Gerçek veriyle (taze veritabanı, S1 uygulanmadan) ----------

@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(dbmod, "DB_PATH", tmp_path / "test.db")
    from app.import_data import ice_aktar
    ice_aktar()
    conn = dbmod.baglan()
    yield conn
    conn.close()


def gerekce(db, kaynak, arac, saat):
    r = rota_bul(db, kaynak, arac, saat)
    return r, gerekce_hesapla(db, r, kaynak, arac, saat)


def test_taslıyamac_4x4_saat_10(db):
    # Kabul örneği: Mutki, 17, Y18 -> Y17. Rotadaki yollar açık; rotaya bağlı
    # Y19 ve Y20 riskli ama 4x4 geçebiliyor: kurala göre açıklanacak engel yok.
    r, maddeler = gerekce(db, "K06", "4x4", 10)
    assert (r["hedef"], r["maliyet"], r["yollar"]) == ("MUT", 17, ["Y18", "Y17"])
    assert maddeler == []


def test_taslıyamac_standart_saat_10_riskli_yollar(db):
    r, maddeler = gerekce(db, "K06", "standart", 10)
    assert r["hedef"] == "MUT"
    assert [m["yol_id"] for m in maddeler] == ["Y19", "Y20"]
    assert all(m["durum"] == "riskli" and m["neden"].endswith("standart araç geçemez") for m in maddeler)


def test_ulasilamaz_sinirdaki_yollar(db):
    # K03, standart araç, saat 10: Y09 ve Y10 riskli, Y12 elle kapalı -> köy kopuk.
    r, maddeler = gerekce(db, "K03", "standart", 10)
    assert r["sonuc"] == "ULAŞILAMAZ"
    assert {m["yol_id"]: m["durum"] for m in maddeler} == {"Y09": "riskli", "Y10": "riskli", "Y12": "kapali"}
    y12 = next(m for m in maddeler if m["yol_id"] == "Y12")
    assert y12["neden"].startswith("Y12 kapalı: elle kapatılmış (hava skoru ")
    assert y12["neden"].endswith("hiçbir araç geçemez")


def test_ulasilamaz_4x4_hepsi_kapali(db):
    r, maddeler = gerekce(db, "K03", "4x4", 1)
    assert r["sonuc"] == "ULAŞILAMAZ"
    assert maddeler and all(m["durum"] == "kapali" for m in maddeler)


def test_sayilar_risk_motorundan(db):
    risk = {x["yol_id"]: x for x in tum_yollar_risk(db, 10)}
    _, maddeler = gerekce(db, "K03", "standart", 10)
    for m in maddeler:
        kaynak = risk[m["yol_id"]]
        assert (m["skor"], m["etkenler"], m["durum"], m["manuel_durum"]) == \
            (kaynak["skor"], kaynak["etkenler"], kaynak["durum"], kaynak["manuel_durum"])
        assert f"skor {kaynak['skor']}:" in m["neden"] or f"skoru {kaynak['skor']}:" in m["neden"]
