"""Cevap ve gerekçe metni.  Sorumlu: Ertuğrul (#52, ister 3.3)

Kural: sayıları (maliyet, skor, durum, yol listesi) yalnızca çekirdek hesaplar.
- "rota" ve "gerekce" doğrudan çekirdeğin cevabından alınır.
- "cevap" cümlesi şablonla yazılır. ANTHROPIC_API_KEY varsa Claude daha doğal bir cümle
  yazabilir; ama metnindeki her sayı ve yol/yerleşim kodu çekirdeğin verisinde yoksa
  metin reddedilir ve şablona dönülür.
- Hava servisi kapalıysa (hava_verisi = "son bilinen") cevaba uyarı eklenir (ister 3.5).
"""
import json
import os
import re

KOD = re.compile(r"\b[A-Z]{1,3}\d+\b")      # Y18, K06 gibi yol ve yerleşim kodları
SAYI = re.compile(r"\d+(?:[.,]\d+)?")
HAVA_UYARISI = "Hava verisi alınamadı, son bilinen veri kullanıldı"


def sayi(x: float) -> str:
    """17.0 -> "17", 23.5 -> "23,5" """
    return f"{x:g}".replace(".", ",")


def sablon_cevap(rota: dict, coz: dict) -> str:
    if rota["sonuc"] == "ULAŞILDI" and not rota.get("yollar"):
        # Kaynak zaten hastanesi olan bir ilçe merkezi: yola çıkmaya gerek yok.
        return f"{rota['hedef_ad']} ({rota['hedef']}) zaten hastanesi olan bir merkez; yola çıkmaya gerek yok."
    if rota["sonuc"] == "ULAŞILDI":
        return f"{rota['hedef_ad']} ({rota['hedef']}) hastanesine {sayi(rota['maliyet'])} birim maliyetle ulaşılır."
    return f"{coz['kaynak_ad']} ({coz['kaynak']}) yerleşiminden {coz['arac']} araçla hiçbir hastaneye ulaşılamaz."


# ---------- 3.3: yapay zekânın yazdığı metni doğrulama ----------

def _sayilar(metin: str) -> list[float]:
    metin = KOD.sub(" ", metin).replace("4x4", " ")
    return [float(s.replace(",", ".")) for s in SAYI.findall(metin)]


def izinli_veriler(rota: dict, coz: dict) -> tuple[set[float], set[str]]:
    """Çekirdeğin cevabında ve çözümlemede geçen bütün sayılar ve kodlar."""
    metin = json.dumps({"rota": rota, "cozumleme": coz}, ensure_ascii=False)
    return set(_sayilar(metin)) | {0.0}, set(KOD.findall(metin))


def uydurmalar(metin: str, rota: dict, coz: dict) -> list[str]:
    """Metinde geçip motor verisinde olmayan sayı ve kodlar. Boş liste = metin güvenilir."""
    sayilar, kodlar = izinli_veriler(rota, coz)
    hatali = [k for k in KOD.findall(metin) if k not in kodlar]
    hatali += [sayi(s) for s in _sayilar(metin) if s not in sayilar]
    return hatali


def claude_cevap(rota: dict, coz: dict) -> str:
    import anthropic  # yalnızca anahtar varsa gerekir

    veri = {
        "kaynak": f"{coz['kaynak_ad']} ({coz['kaynak']})", "arac": coz["arac"], "saat": coz["saat"],
        "sonuc": rota["sonuc"], "hedef": rota.get("hedef_ad"), "maliyet": rota.get("maliyet"),
        "yollar": rota.get("yollar", []), "gerekce": [g["neden"] for g in rota.get("gerekce", [])],
    }
    yanit = anthropic.Anthropic(timeout=20, max_retries=1).messages.create(
        model="claude-opus-5-5",
        max_tokens=300,
        output_config={"effort": "low"},
        system=(
            "Afet koordinasyon operatörüne bir ya da iki cümlelik Türkçe cevap yaz. "
            "Yalnızca verilen veriyi kullan; veride olmayan hiçbir sayı, yol ya da yerleşim kodu yazma."
        ),
        messages=[{"role": "user", "content": json.dumps(veri, ensure_ascii=False)}],
    )
    return "".join(b.text for b in yanit.content if b.type == "text").strip()


def cevap_yaz(rota: dict, coz: dict, adim) -> tuple[str, str]:
    """(cevap metni, yöntem) döner. Yöntem: "llm" ya da "şablon"."""
    if os.environ.get("ANTHROPIC_API_KEY"):
        try:
            metin = claude_cevap(rota, coz)
            hatali = uydurmalar(metin, rota, coz)
            if metin and not hatali:
                return metin, "llm"
            adim(f"Claude'un metni reddedildi, motorda olmayan değerler: {', '.join(hatali) or 'boş metin'}")
        except Exception as e:  # ağ hatası, kota... şablona dön
            adim(f"Claude cevap yazamadı ({type(e).__name__}), şablon kullanıldı")
    return sablon_cevap(rota, coz), "şablon"


# ---------- Cevabın tamamı ----------

def gerekce_listesi(rota: dict) -> list[str]:
    gerekce = [g["neden"] for g in rota.get("gerekce", [])]
    if not gerekce and "gerekce" in rota and rota["sonuc"] == "ULAŞILDI":
        gerekce = ["Rotayı etkileyen kapalı ya da riskli yol yok."]
    return gerekce


def olustur(soru: str, coz: dict, rota: dict, adim) -> dict:
    metin, yontem = cevap_yaz(rota, coz, adim)

    # Bu ekler sonradan eklenir: doğrulanmış metne tarih/saat gibi yeni sayılar sokmaz.
    if coz.get("saat_varsayilan"):
        metin += f" Soruda saat belirtilmediği için şu anki saat ({coz['saat']:02d}:00) kullanıldı."
    hava = rota.get("hava_verisi", "güncel")
    if hava == "son bilinen":
        zaman = rota.get("hava_zamani")
        metin += f" {HAVA_UYARISI}" + (f" (son güncelleme: {zaman})." if zaman else ".")
        adim("hava servisine ulaşılamadı, son bilinen veri kullanıldı")
    adim(f"cevap yazıldı ({yontem})")

    return {
        "soru": soru,
        "cevap": metin,
        "rota": rota.get("yollar", []),
        "gerekce": gerekce_listesi(rota),
        "hava_verisi": hava,
        "sonuc": rota["sonuc"],
        "hedef": rota.get("hedef"),
        "maliyet": rota.get("maliyet"),
        "guzergah": rota.get("guzergah", []),
        "cozumleme": {k: coz[k] for k in ("kaynak", "arac", "saat", "yontem")},
        "cevap_yontemi": yontem,
    }
