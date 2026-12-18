"""Ajan servisi testleri (Modül 3).  Sorumlu: Ertuğrul (#50, #51, #52)

Çekirdek servis taklit edilir (httpx.MockTransport): testler çekirdeği çalıştırmadan koşar.
Sahte çekirdeğin cevapları plan bölüm 2'deki kabul örneğiyle aynıdır.
"""
import httpx
import pytest
from fastapi.testclient import TestClient

from ajan import cekirdek, cevap, cozumleyici
from ajan.cevap import uydurmalar
from ajan.cozumleyici import arac_bul, saat_bul
from ajan.main import app

ANAHTAR = "test-anahtari"
YERLESIMLER = [{"id": "K06", "ad": "Taşlıyamaç", "tur": "koy"},
               {"id": "K09", "ad": "Gölkenarı", "tur": "koy"},
               {"id": "K12", "ad": "Süphanaltı", "tur": "koy"},
               {"id": "M", "ad": "Bitlis Merkez", "tur": "merkez"}]
ROTA_K06 = {
    "sonuc": "ULAŞILDI", "hedef": "MUT", "hedef_ad": "Mutki", "maliyet": 17.0,
    "yollar": ["Y18", "Y17"], "guzergah": ["K06", "K07", "MUT"],
    "gerekce": [{"yol_id": "Y20", "durum": "riskli", "skor": 4, "neden": "Y20 riskli (skor 4), bu yüzden daha pahalı"}],
    "hava_verisi": "güncel", "hava_zamani": None,
}
ULASILAMAZ = {"sonuc": "ULAŞILAMAZ", "hedef": None, "hedef_ad": None, "maliyet": None, "yollar": [],
              "guzergah": [], "gerekce": [{"yol_id": "Y27", "durum": "kapali", "neden": "Y27 kapalı (skor 6)"}],
              "hava_verisi": "güncel", "hava_zamani": None}


def sade(metin):
    """Çekirdeğin Türkçe harf normalizasyonunu taklit eder: Taşlıyamaç -> taslıyamac -> taslıyamac"""
    for tr, en in zip("şçöüğıİ", "scougii"):
        metin = metin.replace(tr, en)
    return metin.lower()


class SahteCekirdek:
    """Çekirdeğin /health, /arac/yerlesim-bul ve /arac/rota uçlarını taklit eder."""

    def __init__(self):
        self.istekler = []
        self.rota_cevabi = ROTA_K06

    def __call__(self, istek: httpx.Request) -> httpx.Response:
        self.istekler.append(istek)
        if istek.url.path == "/health":
            return httpx.Response(200, json={"durum": "ok", "servis": "cekirdek"})
        if istek.headers.get("X-Servis-Anahtari") != ANAHTAR:
            return httpx.Response(401, json={"hata": "Servis anahtarı geçersiz"})
        if istek.url.path == "/arac/yerlesim-bul":
            ad = sade(istek.url.params["ad"])
            yer = next((y for y in YERLESIMLER if sade(y["ad"]) == ad or y["id"].lower() == ad), None)
            return httpx.Response(200, json=yer) if yer else httpx.Response(404, json={"hata": "Yerleşim bulunamadı"})
        if istek.url.path == "/arac/rota":
            return httpx.Response(200, json=self.rota_cevabi)
        return httpx.Response(404, json={"hata": "yok"})

    def rota_params(self):
        return [dict(i.url.params) for i in self.istekler if i.url.path == "/arac/rota"]


@pytest.fixture
def sahte(monkeypatch):
    monkeypatch.setenv("SERVIS_ANAHTARI", ANAHTAR)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    s = SahteCekirdek()
    monkeypatch.setattr(cekirdek, "TRANSPORT", httpx.MockTransport(s))
    return s


@pytest.fixture
def ajan(sahte):
    return TestClient(app)


def sor(ajan, soru):
    return ajan.post("/sor", json={"soru": soru})


def test_health_cekirdek_ulasiliyor(ajan):
    assert ajan.get("/health").json() == {"durum": "ok", "servis": "ajan", "cekirdek": "ulaşılıyor"}


def test_kabul_ornegi_taslıyamac(ajan, sahte):
    r = sor(ajan, "Saat 10:00'da Taşlıyamaç'tan ambulans çıkarsa hangi hastaneye gider, hangi yoldan?")
    assert r.status_code == 200
    c = r.json()
    assert c["cevap"] == "Mutki (MUT) hastanesine 17 birim maliyetle ulaşılır."
    assert c["rota"] == ["Y18", "Y17"]
    assert c["gerekce"] == ["Y20 riskli (skor 4), bu yüzden daha pahalı"]
    assert c["hava_verisi"] == "güncel"
    assert c["cozumleme"] == {"kaynak": "K06", "arac": "4x4", "saat": 10, "yontem": "kural"}
    assert sahte.rota_params() == [{"kaynak": "K06", "arac": "4x4", "saat": "10"}]
    # her adım cevapta: soru -> çözümleme -> çekirdek -> cevap
    assert c["adimlar"][0].startswith("soru alındı")
    assert any(a.startswith("çekirdek /arac/rota çağrıldı") for a in c["adimlar"])
    assert c["adimlar"][-1].startswith("cevap yazıldı")


def test_her_istek_servis_anahtari_tasir(ajan, sahte):
    sor(ajan, "Saat 10:00'da Taşlıyamaç'tan ambulans")
    assert all(i.headers["X-Servis-Anahtari"] == ANAHTAR for i in sahte.istekler)


def test_adimlar_loglanir(ajan, caplog):
    with caplog.at_level("INFO", logger="ajan"):
        istek_id = sor(ajan, "Saat 10:00'da Taşlıyamaç'tan ambulans").json()["istek_id"]
    loglar = [k.getMessage() for k in caplog.records if k.name == "ajan"]
    assert len(loglar) >= 4 and all(f"[{istek_id}]" in l for l in loglar)


def test_ulasilamaz_cevabi(ajan, sahte):
    sahte.rota_cevabi = ULASILAMAZ
    c = sor(ajan, "Saat 03:00'te Süphanaltı'ndan araba çıkarsa?").json()
    assert c["cevap"] == "Süphanaltı (K12) yerleşiminden standart araçla hiçbir hastaneye ulaşılamaz."
    assert c["rota"] == [] and c["gerekce"] == ["Y27 kapalı (skor 6)"]


def test_yerlesim_bulunamazsa_400(ajan):
    r = sor(ajan, "Saat 10:00'da Ankara'dan ambulans çıkarsa?")
    assert r.status_code == 400 and "Örnek" in r.json()["hata"]


@pytest.mark.parametrize("govde", [{}, {"soru": "   "}])
def test_bos_soru_400(ajan, govde):
    assert ajan.post("/sor", json=govde).status_code == 400


def test_cekirdek_kapali_503_ve_ajan_cokmez(monkeypatch):
    def kapali(istek):
        raise httpx.ConnectError("bağlantı reddedildi", request=istek)

    monkeypatch.setattr(cekirdek, "TRANSPORT", httpx.MockTransport(kapali))
    ajan = TestClient(app)
    r = sor(ajan, "Saat 10:00'da Taşlıyamaç'tan ambulans")
    assert r.status_code == 503 and "ulaşılamıyor" in r.json()["hata"]
    assert ajan.get("/health").json()["cekirdek"] == "ulaşılamıyor"


def test_yanlis_anahtar_503(ajan, monkeypatch):
    monkeypatch.setenv("SERVIS_ANAHTARI", "yanlis")
    r = sor(ajan, "Saat 10:00'da Taşlıyamaç'tan ambulans")
    assert r.status_code == 503 and "anahtar" in r.json()["hata"]


# ---------- #51 Çözümleyici ----------

@pytest.mark.parametrize("soru,saat", [
    ("Saat 10:00'da", 10), ("10.30'da", 10), ("saat 7 de", 7), ("sabah 7", 7), ("öğlen", 12),
    ("öğleden sonra 3", 15), ("akşam 8", 20), ("gece 23", 23), ("gece 11", 23), ("gece 2", 2),
    ("gece 12", 0), ("saat yok", None),
])
def test_saat_bicimleri(soru, saat):
    assert saat_bul(soru) == saat


@pytest.mark.parametrize("soru,arac", [
    ("ambulans çıkarsa", "4x4"), ("4x4 araçla", "4x4"), ("arazi aracı", "4x4"),
    ("araba ile", "standart"), ("otomobil", "standart"), ("araç belirtilmemiş", "standart"),
])
def test_arac_bicimleri(soru, arac):
    assert arac_bul(soru) == arac


@pytest.mark.parametrize("soru,beklenen", [
    ("Saat 10:00'da Taşlıyamaç'tan ambulans çıkarsa hangi hastaneye gider, hangi yoldan?",
     {"kaynak": "K06", "arac": "4x4", "saat": 10}),
    ("taslıyamactan sabah 7 araba ile hastaneye nasıl gidilir", {"kaynak": "K06", "arac": "standart", "saat": 7}),
    ("Gece 23'te Gölkenarı köyünden arazi aracıyla en yakın hastane?", {"kaynak": "K09", "arac": "4x4", "saat": 23}),
    ("Bitlis Merkez'den öğlen otomobille", {"kaynak": "M", "arac": "standart", "saat": 12}),
])
def test_uc_farkli_soru_bicimi_kural(ajan, sahte, soru, beklenen):
    c = sor(ajan, soru).json()
    assert {k: c["cozumleme"][k] for k in beklenen} == beklenen
    assert c["cozumleme"]["yontem"] == "kural"


def test_alakasiz_benzer_ad_kabul_edilmez(ajan, sahte, monkeypatch):
    """Çekirdek "en yakın ad" ile alakasız bir yer döndürse bile ajan onu kaynak saymaz."""
    def her_seye_k06(istek):
        if istek.url.path == "/arac/yerlesim-bul":
            return httpx.Response(200, json=YERLESIMLER[0])
        return sahte(istek)

    monkeypatch.setattr(cekirdek, "TRANSPORT", httpx.MockTransport(her_seye_k06))
    r = sor(ajan, "Saat 10:00'da Ankara'dan ambulans")
    assert r.status_code == 400


def test_saat_disi_deger_400(ajan):
    r = sor(ajan, "Saat 25:00'te Taşlıyamaç'tan ambulans")
    assert r.status_code == 400 and "0-23" in r.json()["hata"]


def test_anahtar_yoksa_claude_cagrilmaz(ajan, monkeypatch):
    monkeypatch.setattr(cozumleyici, "claude_coz", lambda *a: pytest.fail("Claude çağrılmamalı"))
    assert sor(ajan, "Saat 10:00'da Taşlıyamaç'tan ambulans").json()["cozumleme"]["yontem"] == "kural"


def test_claude_varsa_llm_yontemi(ajan, sahte, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")

    class SahteParse:
        def parse(self, **kw):
            assert kw["model"] == "claude-opus-5-5" and kw["output_config"] == {"effort": "low"}
            return type("Y", (), {"parsed_output": cozumleyici.ClaudeCozumu(yerlesim="Taşlıyamaç", arac="4x4", saat=10)})

    import anthropic
    monkeypatch.setattr(anthropic, "Anthropic", lambda **kw: type("A", (), {"messages": SahteParse()})())
    c = sor(ajan, "on saatte taşlıyamaçtaki hastayı ambulansla götürelim").json()
    assert c["cozumleme"] == {"kaynak": "K06", "arac": "4x4", "saat": 10, "yontem": "llm"}


def test_claude_hata_verirse_kurala_duser(ajan, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")

    def patla(*a):
        raise RuntimeError("kota doldu")

    monkeypatch.setattr(cozumleyici, "claude_coz", patla)
    c = sor(ajan, "Saat 10:00'da Taşlıyamaç'tan ambulans").json()
    assert c["cozumleme"]["yontem"] == "kural"
    assert any("kural tabanlıya geçildi" in a for a in c["adimlar"])


# ---------- #52 Cevap ve sayı doğrulama (3.3) ----------

KOZ = {"kaynak": "K06", "kaynak_ad": "Taşlıyamaç", "arac": "4x4", "saat": 10, "yontem": "kural"}


@pytest.mark.parametrize("metin,hatali", [
    ("Mutki'ye 17 birim maliyetle, Y18 ve Y17 üzerinden ulaşılır.", []),
    ("Saat 10:00'da 4x4 ile Mutki'ye 17 birimle gidilir; Y20 riskli (skor 4).", []),
    ("Mutki'ye 15 birim maliyetle ulaşılır.", ["15"]),           # uydurma maliyet
    ("Y21 üzerinden Mutki'ye 17 birimle gidilir.", ["Y21"]),     # rotada olmayan yol
])
def test_uydurma_sayi_ve_kod_yakalanir(metin, hatali):
    assert uydurmalar(metin, ROTA_K06, KOZ) == hatali


def claude_metin_yazsin(monkeypatch, metin):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setattr(cozumleyici, "claude_coz", lambda soru, adim: cozumleyici.kural_coz(soru, adim))
    monkeypatch.setattr(cevap, "claude_cevap", lambda rota, coz: metin)


def test_claude_metni_dogruysa_kullanilir(ajan, monkeypatch):
    claude_metin_yazsin(monkeypatch, "Ambulans Y18 ve Y17 üzerinden Mutki'ye 17 birim maliyetle ulaşır.")
    c = sor(ajan, "Saat 10:00'da Taşlıyamaç'tan ambulans").json()
    assert c["cevap"] == "Ambulans Y18 ve Y17 üzerinden Mutki'ye 17 birim maliyetle ulaşır."
    assert c["cevap_yontemi"] == "llm"


def test_uydurma_sayili_claude_metni_reddedilir(ajan, monkeypatch):
    claude_metin_yazsin(monkeypatch, "Ambulans Mutki'ye 12 birim maliyetle, 9 dakikada ulaşır.")
    c = sor(ajan, "Saat 10:00'da Taşlıyamaç'tan ambulans").json()
    assert c["cevap"] == "Mutki (MUT) hastanesine 17 birim maliyetle ulaşılır."
    assert c["cevap_yontemi"] == "şablon"
    assert any("reddedildi" in a and "12" in a for a in c["adimlar"])


def test_sayilar_yalniz_motordan(ajan, sahte):
    """Cevaptaki maliyet ve rota, çekirdeğin döndürdüğü değerlerle birebir aynı."""
    c = sor(ajan, "Saat 10:00'da Taşlıyamaç'tan ambulans").json()
    assert (c["maliyet"], c["rota"], c["hedef"]) == (17.0, ["Y18", "Y17"], "MUT")
    assert uydurmalar(c["cevap"], ROTA_K06, KOZ) == []


def test_son_bilinen_hava_uyarisi(ajan, sahte):
    sahte.rota_cevabi = {**ROTA_K06, "hava_verisi": "son bilinen", "hava_zamani": "2026-12-18T03:10"}
    c = sor(ajan, "Saat 10:00'da Taşlıyamaç'tan ambulans").json()
    assert c["hava_verisi"] == "son bilinen"
    assert c["cevap"].startswith("Mutki (MUT) hastanesine 17 birim maliyetle ulaşılır.")
    assert "Hava verisi alınamadı, son bilinen veri kullanıldı (son güncelleme: 2026-12-18T03:10)." in c["cevap"]


def test_saat_yoksa_su_anki_saat_kullanilir_ve_belirtilir(ajan, sahte, monkeypatch):
    # Gerçek çekirdek /arac/rota'da saati zorunlu tutar: ajan saatsiz istek göndermemeli.
    monkeypatch.setattr(cozumleyici, "varsayilan_saat", lambda: 9)
    r = sor(ajan, "Taşlıyamaç'tan ambulans çıkarsa?")
    assert r.status_code == 200
    assert sahte.rota_params() == [{"kaynak": "K06", "arac": "4x4", "saat": "09"}]
    c = r.json()
    assert c["cozumleme"]["saat"] == 9
    assert "Soruda saat belirtilmediği için şu anki saat (09:00) kullanıldı." in c["cevap"]


def test_varsayilan_saat_gecerli():
    assert 0 <= cozumleyici.varsayilan_saat() <= 23


def test_yerlesim_koduyla_soru(ajan, sahte):
    c = sor(ajan, "Sabah 7 K09 standart araç").json()
    assert c["cozumleme"] == {"kaynak": "K09", "arac": "standart", "saat": 7, "yontem": "kural"}


def test_kaynak_zaten_hastaneli_merkez(ajan, sahte):
    sahte.rota_cevabi = {**ROTA_K06, "hedef": "M", "hedef_ad": "Bitlis Merkez", "maliyet": 0,
                         "yollar": [], "guzergah": ["M"], "gerekce": []}
    c = sor(ajan, "Bitlis Merkez'den gece 11 ambulans").json()
    assert c["cevap"] == "Bitlis Merkez (M) zaten hastanesi olan bir merkez; yola çıkmaya gerek yok."
    assert "0 birim" not in c["cevap"]


def test_gerekce_bossa_aciklama(ajan, sahte):
    sahte.rota_cevabi = {**ROTA_K06, "gerekce": []}
    assert sor(ajan, "Saat 10:00'da Taşlıyamaç'tan ambulans").json()["gerekce"] == [
        "Rotayı etkileyen kapalı ya da riskli yol yok."]


def test_ana_sayfa_bilgi_ve_ornek(ajan):
    r = ajan.get("/")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    assert "/sor" in r.text and "/docs" in r.text and "Taşlıyamaç" in r.text
    assert "http://testserver/sor" in r.text
