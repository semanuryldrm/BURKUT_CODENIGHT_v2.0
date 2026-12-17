// Harita (Leaflet).  Sorumlu: Ertuğrul (#14, #15)
// Sağlanacak: window.harita (L.Map), window.haritayiYenile()
// Çağrılacak: yolSecildi(id), yerlesimSecildi(id)
// Veri: GET /harita
(() => {
  if (!window.L) {
    window.harita = null;
    window.haritayiYenile = () => window.yollariYenile?.();
    document.getElementById("harita").textContent =
      "Harita kütüphanesi (Leaflet) yüklenemedi. İnternet bağlantısını kontrol edin.";
    return;
  }

  const harita = L.map("harita").setView([38.55, 42.3], 9);
  window.harita = harita;
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
  }).addTo(harita);

  const yolKatmani = L.layerGroup().addTo(harita);
  const yerlesimKatmani = L.layerGroup().addTo(harita);

  const hastaneIkonu = L.divIcon({
    className: "hastane-ikon", html: "H", iconSize: [26, 26], popupAnchor: [0, -12],
  });

  // Popup içeriği: kalın başlık + satırlar. textContent kullanıldığı için HTML çalışmaz.
  function popup(baslik, satirlar) {
    const kutu = document.createElement("div");
    const b = document.createElement("strong");
    b.textContent = baslik;
    kutu.append(b);
    for (const satir of satirlar) {
      const div = document.createElement("div");
      div.textContent = satir;
      kutu.append(div);
    }
    return kutu;
  }

  function yolCiz(yol) {
    const cizgi = L.polyline(
      [[yol.baslangic_lat, yol.baslangic_lon], [yol.bitis_lat, yol.bitis_lon]],
      { color: RENK[yol.durum], weight: 5, dashArray: yol.durum === "kapali" ? "8 10" : null }
    );
    cizgi.bindPopup(popup(`${yol.id}: ${yol.baslangic_ad} – ${yol.bitis_ad}`, [
      `Durum: ${DURUM_ADI[yol.durum]}`,
      `Uzunluk: ${yol.uzunluk_km} km`,
      `Tip: ${yol.tip}`,
      `En yüksek rakım: ${yol.en_yuksek_rakim_m} m`,
      `Hava bölgesi: ${yol.hava_bolgesi}`,
    ]));
    cizgi.on("click", () => window.yolSecildi?.(yol.id)); // durum paneli: İlayda (#10)
    cizgi.addTo(yolKatmani);
  }

  function yerlesimCiz(yer) {
    const konum = [yer.lat, yer.lon];
    const isaret = yer.tur === "merkez"
      ? L.marker(konum, { icon: hastaneIkonu, title: yer.ad })
      : L.circleMarker(konum, { radius: 6, color: "#fff", weight: 2, fillColor: "#0f3b66", fillOpacity: 1 });
    const satirlar = [`İlçe: ${yer.ilce}`, `Rakım: ${yer.rakim_m} m`];
    satirlar.push(yer.nufus === null ? "Nüfus: veri yok" : `Nüfus: ${yer.nufus}`);
    if (yer.hastane) satirlar.push("Hastane var");
    isaret.bindPopup(popup(yer.ad, satirlar));
    isaret.on("click", () => window.yerlesimSecildi?.(yer.id)); // detay paneli: İlayda (#8)
    isaret.addTo(yerlesimKatmani);
  }

  function lejantCiz() {
    const durumlar = Object.keys(RENK).map((d) => {
      const cizgi = d === "kapali" ? "dashed" : "solid";
      return `<div><i class="lejant-cizgi" style="border-top: 5px ${cizgi} ${RENK[d]}"></i>${DURUM_ADI[d]} yol</div>`;
    });
    document.getElementById("lejant").innerHTML = durumlar.join("") +
      `<div><i class="lejant-merkez">H</i>İlçe merkezi (hastane)</div>
       <div><i class="lejant-koy"></i>Köy</div>`;
  }

  let sonIstek = 0; // art arda yenilemede geç gelen eski cevabı yok saymak için

  // Durum değişince İlayda'nın formu bunu çağırır: harita ve yol tablosu birlikte tazelenir.
  window.haritayiYenile = async () => {
    const istek = ++sonIstek;
    window.yollariYenile?.();
    try {
      const veri = await api("/harita");
      if (istek !== sonIstek) return;
      yolKatmani.clearLayers();
      yerlesimKatmani.clearLayers();
      veri.yollar.forEach(yolCiz); // önce yollar, noktalar üstte kalsın
      veri.yerlesimler.forEach(yerlesimCiz);
    } catch (hata) {
      console.error("Harita verisi yüklenemedi:", hata);
    }
  };

  lejantCiz();
  window.haritayiYenile();
})();
