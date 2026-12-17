"""Cevap metni: yalnız çekirdeğin hesapladığı veriden yazılır.  Sorumlu: Ertuğrul (#52)"""


def sayi(x: float) -> str:
    """17.0 -> "17", 23.5 -> "23,5" """
    return f"{x:g}".replace(".", ",")


def sablon_cevap(rota: dict, coz: dict) -> str:
    if rota["sonuc"] == "ULAŞILDI":
        return f"{rota['hedef_ad']} ({rota['hedef']}) hastanesine {sayi(rota['maliyet'])} birim maliyetle ulaşılır."
    return f"{coz['kaynak_ad']} ({coz['kaynak']}) yerleşiminden {coz['arac']} araçla hiçbir hastaneye ulaşılamaz."


def olustur(soru: str, coz: dict, rota: dict, adim) -> dict:
    cevap = sablon_cevap(rota, coz)
    adim("cevap yazıldı (şablon)")
    return {
        "soru": soru,
        "cevap": cevap,
        "rota": rota.get("yollar", []),
        "gerekce": [g["neden"] for g in rota.get("gerekce", [])],
        "hava_verisi": rota.get("hava_verisi", "güncel"),
        "sonuc": rota["sonuc"],
        "hedef": rota.get("hedef"),
        "maliyet": rota.get("maliyet"),
        "guzergah": rota.get("guzergah", []),
        "cozumleme": {k: coz[k] for k in ("kaynak", "arac", "saat", "yontem")},
    }
