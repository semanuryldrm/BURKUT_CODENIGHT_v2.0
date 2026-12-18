// Harita (Leaflet) ve yanındaki yol paneli.  Sorumlu: Ertuğrul (#14, #15)
// Sağlanan: window.harita (L.Map), window.haritayiYenile(), window.yoluHaritadaGoster(id)
// Çağrılan: yolSecildi(id), yerlesimSecildi(id)
// Veri: GET /harita

// Aramada büyük/küçük harf ve Türkçe karakter farkını yok sayar: "ILICAK", "ilicak" -> "ilicak"
window.sadelestir = (metin) =>
  metin.toLocaleLowerCase("tr").normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/ı/g, "i");

(() => {
  if (!window.L) {
    window.harita = null;
    window.haritayiYenile = () => window.yollariYenile?.();
    document.getElementById("harita").textContent =
      "Harita kütüphanesi (Leaflet) yüklenemedi. İnternet bağlantısını kontrol edip sayfayı yenileyin.";
    return;
  }

  const ONCELIK = ["kapali", "riskli", "acik"]; // listede sorunlu yollar üstte
  // Sunucu kapalıysa tarayıcı TypeError verir; onun İngilizce metni yerine Türkçe açıklama göster.
  const hataMetni = (hata) => (hata instanceof TypeError ? "Sunucuya ulaşılamıyor" : hata.message);

  let yollar = [];
  let seciliYol = null;
  let durumFiltresi = null; // null = hepsi
  const cizgiler = {}; // yol id -> Leaflet çizgisi

  // ---------- Yol paneli ----------
  const panel = document.createElement("div");
  panel.id = "yol-paneli";
  panel.innerHTML = `
    <h2 id="yol-ozeti">Yollar yükleniyor</h2>
    <p id="yol-hata" role="alert"></p>
    <div id="durum-dugmeleri"></div>
    <input id="yol-ara" type="search" placeholder="Yol no, köy veya ilçe ara" aria-label="Yol ara">
    <div id="yol-listesi"></div>`;
  document.getElementById("sekme-harita").prepend(panel);
  const ozet = document.getElementById("yol-ozeti");
  const hataKutusu = document.getElementById("yol-hata");
  const dugmeler = document.getElementById("durum-dugmeleri");
  const ara = document.getElementById("yol-ara");
  const liste = document.getElementById("yol-listesi");

  // ---------- Harita ----------
  const harita = L.map("harita").setView([38.55, 42.3], 9);
  window.harita = harita;
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
  }).addTo(harita);
  const yolKatmani = L.layerGroup().addTo(harita);
  const yerlesimKatmani = L.layerGroup().addTo(harita);

  // Köy adları yalnızca yakınlaşınca görünür, uzaktan bakınca harita kalabalık olmaz.
  const adlariAyarla = () =>
    harita.getContainer().classList.toggle("koy-adlari", harita.getZoom() >= 11);
  harita.on("zoomend", adlariAyarla);

  // textContent kullanıldığı için verideki HTML çalışmaz.
  function eleman(etiket, sinif, metin = "") {
    const e = document.createElement(etiket);
    e.className = sinif;
    e.textContent = metin;
    return e;
  }

  function popup(baslik, satirlar) {
    const kutu = document.createElement("div");
    kutu.append(eleman("strong", "", baslik), ...satirlar.map((s) => eleman("div", "", s)));
    return kutu;
  }

  // Sağda İlayda'nın paneli açılınca balon onun altında kalmasın diye harita biraz kayar.
  const balonAyari = () => ({ autoPanPaddingBottomRight: [innerWidth > 800 ? 400 : 10, 10] });

  function yolCiz(yol) {
    const uclar = [[yol.baslangic_lat, yol.baslangic_lon], [yol.bitis_lat, yol.bitis_lon]];
    const cizgi = L.polyline(uclar, {
      color: RENK[yol.durum], weight: 5, lineCap: "butt",
      dashArray: yol.durum === "kapali" ? "10 7" : null,
    });
    // Alttaki beyaz şerit: yol zeminden ayrılır, kapalı yol kırmızı-beyaz kar direği gibi görünür.
    cizgi.zemin = L.polyline(uclar, { color: "#fff", weight: 9, interactive: false });
    cizgi.bindPopup(popup(`${yol.id}: ${yol.baslangic_ad} – ${yol.bitis_ad}`, [
      `Durum: ${DURUM_ADI[yol.durum]}`,
      `Uzunluk: ${yol.uzunluk_km} km`,
      `Tip: ${yol.tip}`,
      `En yüksek rakım: ${yol.en_yuksek_rakim_m} m`,
      `Hava bölgesi: ${yol.hava_bolgesi}`,
      ...(window.riskSatirlari?.(yol) ?? []), // 2.4 saat seçiliyse skor ve etkenler (saat.js)
    ]), balonAyari());
    cizgi.on("click", () => yolSec(yol.id, false));
    cizgi.zemin.addTo(yolKatmani);
    cizgi.addTo(yolKatmani);
    cizgiler[yol.id] = cizgi;
  }

  function yerlesimCiz(yer) {
    const merkez = yer.tur === "merkez";
    const konum = [yer.lat, yer.lon];
    const isaret = merkez
      ? L.marker(konum, {
          icon: L.divIcon({ className: "hastane-ikon", html: "H", iconSize: [24, 24], popupAnchor: [0, -10] }),
          alt: yer.ad,
        })
      : L.circleMarker(konum, { radius: 6, color: "#fff", weight: 2, fillColor: "#14303b", fillOpacity: 1 });
    const satirlar = [`İlçe: ${yer.ilce}`, `Rakım: ${yer.rakim_m} m`];
    satirlar.push(yer.nufus === null ? "Nüfus: veri yok" : `Nüfus: ${yer.nufus}`);
    if (yer.hastane) satirlar.push("Hastane var");
    isaret.bindPopup(popup(yer.ad, satirlar), balonAyari());
    isaret.bindTooltip(eleman("span", "", yer.ad), {
      permanent: true, direction: "right", offset: [merkez ? 12 : 6, 0],
      className: merkez ? "yer-adi" : "yer-adi yer-adi-koy",
    });
    isaret.on("click", () => window.yerlesimSecildi?.(yer.id)); // detay paneli: İlayda (#8)
    isaret.on("click", () => window.rotaGoster?.(yer.id)); // en yakın hastaneye rota (rota.js)
    isaret.addTo(yerlesimKatmani);
  }

  // ---------- Filtre ve seçim ----------
  function uyuyorMu(yol) {
    const metin = [yol.id, yol.baslangic_ad, yol.bitis_ad, yol.hava_bolgesi].join(" ");
    return (!durumFiltresi || yol.durum === durumFiltresi) &&
      sadelestir(metin).includes(sadelestir(ara.value.trim()));
  }

  // Çizginin kalınlığı ve saydamlığı: filtre dışı soluk, seçili veya üzerine gelinen kalın.
  function vurgula(uzerindeki = null) {
    for (const yol of yollar) {
      const kalin = yol.id === seciliYol || yol.id === uzerindeki;
      const opacity = uyuyorMu(yol) || kalin ? 1 : 0.15;
      cizgiler[yol.id].setStyle({ weight: kalin ? 9 : 5, opacity });
      cizgiler[yol.id].zemin.setStyle({ weight: kalin ? 14 : 9, opacity });
    }
  }

  function yolSec(id, yaklas = true) {
    const genis = innerWidth > 800;
    const odakListede = liste.contains(document.activeElement);
    seciliYol = id;
    paneliCiz(); // liste yeniden çizilir, bu yüzden klavye odağı seçili satıra geri verilir
    const satir = liste.querySelector('[aria-current="true"]');
    if (odakListede) satir?.focus({ preventScroll: true });
    if (genis) satir?.scrollIntoView({ block: "nearest" });
    if (yaklas) {
      if (!genis) harita.getContainer().scrollIntoView({ block: "center" }); // telefonda harita listenin üstünde
      const sagBosluk = window.yolSecildi && genis ? 420 : 60; // sağda açılan panel yolu örtmesin
      harita.fitBounds(cizgiler[id].getBounds(), {
        maxZoom: 12, paddingTopLeft: [60, 60], paddingBottomRight: [sagBosluk, 60],
      });
      cizgiler[id].openPopup();
    }
    window.yolSecildi?.(id); // durum paneli: İlayda (#10)
  }

  function paneliCiz() {
    const adet = (d) => yollar.filter((y) => y.durum === d).length;
    const sorunlu = adet("kapali") + adet("riskli");
    ozet.textContent = sorunlu ? `${sorunlu} yol dikkat istiyor` : "Tüm yollar açık";

    dugmeler.replaceChildren(...ONCELIK.map((d) => {
      const b = eleman("button", "durum-dugmesi");
      b.dataset.durum = d;
      b.style.setProperty("--renk", RENK[d]);
      b.setAttribute("aria-pressed", durumFiltresi === d);
      b.append(eleman("b", "", adet(d)), eleman("span", "", DURUM_ADI[d]));
      b.onclick = () => {
        durumFiltresi = durumFiltresi === d ? null : d; // ikinci tıklama filtreyi kaldırır
        paneliCiz();
        dugmeler.querySelector(`[data-durum=${d}]`).focus();
      };
      return b;
    }));

    const gorunen = yollar.filter(uyuyorMu)
      .sort((a, b) => ONCELIK.indexOf(a.durum) - ONCELIK.indexOf(b.durum) || a.id.localeCompare(b.id));
    liste.replaceChildren(...gorunen.map((yol) => {
      const b = eleman("button", "yol-satiri");
      b.dataset.durum = yol.durum;
      b.style.setProperty("--renk", RENK[yol.durum]);
      b.setAttribute("aria-current", yol.id === seciliYol);
      const bilgi = eleman("span", "yol-bilgi");
      bilgi.append(
        eleman("b", "", `${yol.baslangic_ad} – ${yol.bitis_ad}`),
        eleman("span", "", `${yol.id}, ${yol.uzunluk_km} km ${yol.tip}`)
      );
      b.append(eleman("i", "direk"), bilgi, eleman("span", "yol-durumu", DURUM_ADI[yol.durum]));
      b.onclick = () => yolSec(yol.id);
      b.onmouseenter = () => vurgula(yol.id);
      b.onmouseleave = () => vurgula();
      return b;
    }));
    if (!gorunen.length) {
      liste.append(eleman("p", "bos", "Bu aramaya uyan yol yok. Aramayı silin ya da başka bir durum seçin."));
    }
    vurgula();
  }
  ara.oninput = paneliCiz;

  function lejantCiz() {
    document.getElementById("lejant").innerHTML = Object.keys(RENK).map((d) =>
      `<span><i class="lejant-cizgi" data-durum="${d}" style="--renk: ${RENK[d]}"></i>${DURUM_ADI[d]}</span>`
    ).join("") +
      `<span><i class="lejant-merkez">H</i>İlçe merkezi, hastane</span>
       <span><i class="lejant-koy"></i>Köy</span>`;
  }

  // Yollar sekmesindeki "Haritada göster" düğmesi bunu çağırır.
  window.yoluHaritadaGoster = (id) => {
    if (!cizgiler[id]) return;
    document.querySelector('[data-sekme="harita"]').click();
    durumFiltresi = null;
    ara.value = "";
    yolSec(id);
  };

  let sonIstek = 0; // art arda yenilemede geç gelen eski cevabı yok saymak için

  // Durum değişince İlayda'nın formu bunu çağırır: harita, panel ve yol tablosu birlikte tazelenir.
  window.haritayiYenile = async () => {
    const istek = ++sonIstek;
    window.yollariYenile?.();
    try {
      const veri = await api("/harita");
      if (istek !== sonIstek) return;
      hataKutusu.textContent = "";
      const ilkAcilis = yollar.length === 0;
      // 2.4: saat seçiliyse durumlar risk motorundan gelir (saat.js), yoksa elle girilen durum.
      const saatli = window.saatliDurumlar ? await window.saatliDurumlar(veri.yollar) : veri.yollar;
      if (istek !== sonIstek) return;
      yollar = saatli;
      yolKatmani.clearLayers();
      yerlesimKatmani.clearLayers();
      // Açık yollar önce çizilir; riskli ve kapalı olanlar üstte kalır.
      for (const d of [...ONCELIK].reverse()) yollar.filter((y) => y.durum === d).forEach(yolCiz);
      veri.yerlesimler.forEach(yerlesimCiz);
      if (ilkAcilis) harita.fitBounds(veri.yerlesimler.map((y) => [y.lat, y.lon]), { padding: [20, 20] });
      adlariAyarla();
      paneliCiz();
    } catch (hata) {
      if (istek !== sonIstek) return;
      // Daha önce yüklenen yollar ekranda kalır, yalnızca güncel olmadıkları söylenir.
      if (!yollar.length) ozet.textContent = "Yollar yüklenemedi";
      hataKutusu.textContent = `Harita güncellenemedi: ${hataMetni(hata)}. Sunucuyu kontrol edip sayfayı yenileyin.`;
    }
  };

  lejantCiz();
  window.haritayiYenile();
})();
