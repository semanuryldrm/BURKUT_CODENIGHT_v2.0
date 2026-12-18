"""Karar destek soruları (ekstra): niyet tespiti ve şablon cevaplar.

Niyetler:
  rota      : "hangi hastaneye gider, hangi yoldan?"            (Modül 3, mevcut akış)
  en_erken  : "Çatakbaşı'ndan ambulans en erken kaçta çıkabilir?"  -> /arac/en-erken-cikis
  kureme    : "Saat 3'te önce hangi yolu açalım?"                  -> /arac/kureme-onceligi

Sayıların hepsi çekirdekten gelir; bu dosya yalnızca cümle kurar (ister 3.3 ile aynı ilke).
"""
import re

from ajan.cevap import HAVA_UYARISI, sayi
from ajan.cozumleyici import sadelestir

KUREME = re.compile(r"kure|oncelik|once hangi yol|hangi yol(u|lari)? (once )?ac|ekip")
EN_ERKEN = re.compile(r"ne zaman|kacta|en erken|hangi saatte|saat kacta|ne vakit")


def niyet_bul(soru: str) -> str:
    metin = sadelestir(soru)
    if KUREME.search(metin):
        return "kureme"
    if EN_ERKEN.search(metin):
        return "en_erken"
    return "rota"


def arac_kureme(soru: str) -> str:
    """Küreme sorusunda araç belirtilmezse ambulans (4x4) esas alınır."""
    metin = sadelestir(soru)
    return "standart" if re.search(r"\b(araba|otomobil|standart|binek)", metin) else "4x4"


def _hava_eki(veri: dict, adim) -> str:
    if veri.get("hava_verisi") != "son bilinen":
        return ""
    adim("hava servisine ulaşılamadı, son bilinen veri kullanıldı")
    zaman = veri.get("hava_zamani")
    return f" {HAVA_UYARISI}" + (f" (son güncelleme: {zaman})." if zaman else ".")


def en_erken_cevabi(soru: str, coz: dict, veri: dict, adim) -> dict:
    kaynak = f"{veri['kaynak_ad']} ({veri['kaynak']})"
    bas = veri["baslangic_saat"]
    if veri["sonuc"] != "ULAŞILDI":
        metin = (f"{kaynak} yerleşiminden {veri['arac']} araçla {bas:02d}:00 ile 23:00 arasında "
                 f"hiçbir hastaneye ulaşılamıyor.")
    elif veri["bekleme_saat"] == 0:
        metin = (f"{kaynak} yerleşiminden {veri['arac']} araçla hemen ({bas:02d}:00) çıkılabilir: "
                 f"{veri['hedef_ad']} ({veri['hedef']}) hastanesine {sayi(veri['maliyet'])} birim maliyetle ulaşılır.")
    else:
        metin = (f"{kaynak} yerleşiminden {veri['arac']} araçla en erken {veri['saat']:02d}:00'da çıkılabilir "
                 f"({veri['bekleme_saat']} saat bekleme): {veri['hedef_ad']} ({veri['hedef']}) hastanesine "
                 f"{sayi(veri['maliyet'])} birim maliyetle ulaşılır.")
    metin += _hava_eki(veri, adim)
    gerekce = [f"{bas:02d}:00'da: {g['neden']}" for g in veri.get("simdi_gerekce", [])]
    if not gerekce and veri["sonuc"] == "ULAŞILDI":
        gerekce = ["Başlangıç saatinde rota açık; beklemeye gerek yok."]
    adim("cevap yazıldı (şablon, en erken çıkış)")
    return {
        "soru": soru, "cevap": metin, "rota": veri.get("yollar", []), "gerekce": gerekce,
        "hava_verisi": veri.get("hava_verisi", "güncel"), "niyet": "en_erken",
        "sonuc": veri["sonuc"], "hedef": veri.get("hedef"), "maliyet": veri.get("maliyet"),
        "cikis_saati": veri.get("saat"), "guzergah": veri.get("guzergah", []),
        "cozumleme": {k: coz[k] for k in ("kaynak", "arac", "saat", "yontem")},
        "cevap_yontemi": "şablon",
    }


def kureme_cevabi(soru: str, saat: int, veri: dict, adim) -> dict:
    faydali = [o for o in veri["oneriler"] if o["fayda"]]
    if not veri["ulasimsiz_koyler"]:
        metin = f"Saat {saat:02d}:00'da {veri['arac']} araçla hastaneye ulaşamayan köy yok."
    elif not faydali or not faydali[0]["kurtarilan_nufus"]:
        metin = (f"Saat {saat:02d}:00'da {len(veri['ulasimsiz_koyler'])} köy ({veri['ulasimsiz_nufus']} kişi) "
                 f"ulaşımsız; tek bir yolu açmak hiçbirini kurtarmıyor, birden fazla yol birlikte açılmalı.")
    else:
        ilk = faydali[0]
        metin = (f"Saat {saat:02d}:00'da {len(veri['ulasimsiz_koyler'])} köy ({veri['ulasimsiz_nufus']} kişi) "
                 f"hastaneye ulaşamıyor. Önce {ilk['yol_id']} ({ilk['baslangic_ad']} – {ilk['bitis_ad']}) açılmalı: "
                 f"{', '.join(ilk['kurtarilan_koy_adlari'])} ({ilk['kurtarilan_nufus']} kişi) yeniden ulaşır.")
    metin += _hava_eki(veri, adim)
    gerekce = []
    for o in faydali[:5]:
        parca = [f"{len(o['kurtarilan_koyler'])} köy / {o['kurtarilan_nufus']} kişi kurtarır"] if o["kurtarilan_nufus"] else []
        if o["maliyet_kazanci"]:
            parca.append(f"rotaları toplam {sayi(o['maliyet_kazanci'])} birim kısaltır")
        gerekce.append(f"{o['sira']}. {o['yol_id']} ({o['baslangic_ad']} – {o['bitis_ad']}, {sayi(o['uzunluk_km'])} km): "
                       + ", ".join(parca))
    adim("cevap yazıldı (şablon, küreme önceliği)")
    return {
        "soru": soru, "cevap": metin, "rota": [o["yol_id"] for o in faydali], "gerekce": gerekce,
        "hava_verisi": veri.get("hava_verisi", "güncel"), "niyet": "kureme",
        "ulasimsiz_koyler": veri["ulasimsiz_koyler"], "ulasimsiz_nufus": veri["ulasimsiz_nufus"],
        "cozumleme": {"arac": veri["arac"], "saat": saat, "yontem": "kural"},
        "cevap_yontemi": "şablon",
    }
