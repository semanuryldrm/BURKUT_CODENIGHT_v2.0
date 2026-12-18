// Haritada en yakın hastaneye rota.  Sorumlu: Ertuğrul
// Köye tıklanınca GET /rota ile en yakın hastane bulunur ve yol haritada çizilir.
// Saat seçici ya da yol durumu değişince (haritayiYenile) rota kendiliğinden yeniden hesaplanır.
// harita.js'ten SONRA yüklenir. Sağlanan: window.rotaGoster(yerlesimId)
(() => {
  if (!window.harita) return;
  const iki = (n) => String(n).padStart(2, "0");
  const katman = L.layerGroup().addTo(harita);
  let yerler = {};          // id -> {ad, tur, lat, lon}
  let kaynak = null;        // rotası gösterilen köy
  let arac = "4x4";         // ambulans
  let sonIstek = 0;
  let yolBilgi = {};        // id -> {uzunluk_km, tip}
  // Tahmini varış süresi: yol tipine göre kış ortalama hızları (km/s): asfalt 60, stabilize 35, toprak 20.
  const HIZ = { asfalt: 60, stabilize: 35, toprak: 20 };
  function sureDakika(yolIdleri) {
    let dk = 0;
    for (const id of yolIdleri) {
      const y = yolBilgi[id];
      if (!y) return null;
      dk += (y.uzunluk_km / (HIZ[y.tip] || 30)) * 60;
    }
    return Math.round(dk);
  }

  const kart = document.createElement("div");
  kart.id = "rota-karti";
  kart.hidden = true;
  document.getElementById("sekme-harita").append(kart);

  async function yerleriYukle() {
    const veri = await api("/harita");
    yerler = Object.fromEntries(veri.yerlesimler.map((y) => [y.id, y]));
    yolBilgi = Object.fromEntries(veri.yollar.map((y) => [y.id, y]));
  }

  function kartCiz(r) {
    const k = yerler[kaynak];
    const saat = window.seciliSaat?.();
    const zaman = saat == null ? "elle girilen yol durumu" : `saat ${iki(saat)}:00`;
    kart.className = r.sonuc === "ULAŞILDI" ? "" : "ulasilamaz";
    kart.innerHTML = `
      <button class="kapat" aria-label="Rotayı kapat">×</button>
      <div class="arac" role="group" aria-label="Araç">
        <button data-arac="4x4" aria-pressed="${arac === "4x4"}">Ambulans (4x4)</button>
        <button data-arac="standart" aria-pressed="${arac === "standart"}">Standart araç</button>
      </div>
      <strong></strong><p></p><small></small>`;
    const [baslik, detay, alt] = [kart.querySelector("strong"), kart.querySelector("p"), kart.querySelector("small")];
    if (r.sonuc === "ULAŞILDI") {
      baslik.textContent = `${k.ad} → ${r.hedef_ad} hastanesi`;
      detay.textContent = r.yollar.length
        ? `${String(r.maliyet).replace(".", ",")} birim maliyet, ${r.yollar.length} yol: ${r.yollar.join(" → ")}` +
          (sureDakika(r.yollar) != null ? ` · tahmini varış ~${sureDakika(r.yollar)} dk` : "")
        : "Yerleşimde hastane var.";
    } else {
      baslik.textContent = `${k.ad}: hastaneye ulaşılamıyor`;
      detay.textContent = arac === "standart"
        ? "Standart araçla geçilebilecek yol yok. Ambulansı (4x4) deneyin."
        : "Kapalı yollar yüzünden hiçbir hastaneye yol kalmadı.";
    }
    alt.textContent = `Hesap: ${zaman}. Saati değiştirince rota yenilenir.`;
    kart.querySelector(".kapat").onclick = temizle;
    kart.querySelectorAll("[data-arac]").forEach((b) => {
      b.onclick = () => { arac = b.dataset.arac; rotayiYenile(false); };
    });
    kart.hidden = false;
  }

  function ciz(r, yaklas) {
    katman.clearLayers();
    const noktalar = r.guzergah.map((id) => [yerler[id].lat, yerler[id].lon]);
    if (noktalar.length > 1) {
      L.polyline(noktalar, { color: "#fff", weight: 14, opacity: 0.95, interactive: false }).addTo(katman);
      L.polyline(noktalar, { color: "#0b6685", weight: 8, interactive: false }).addTo(katman);
      if (yaklas) {
        const sag = innerWidth > 800 ? 420 : 40; // sağda açılan yerleşim paneli rotayı örtmesin
        harita.fitBounds(noktalar, { paddingTopLeft: [60, 150], paddingBottomRight: [sag, 60], maxZoom: 12 });
      }
    }
    const k = yerler[kaynak];
    L.circleMarker([k.lat, k.lon], {
      radius: 11, weight: 4, color: r.sonuc === "ULAŞILDI" ? "#0b6685" : "#c62828", fill: false, interactive: false,
    }).addTo(katman);
  }

  async function rotayiYenile(yaklas = false) {
    if (!kaynak) return;
    const istek = ++sonIstek;
    const params = new URLSearchParams({ kaynak, arac });
    const saat = window.seciliSaat?.();
    if (saat != null) params.set("saat", iki(saat));
    try {
      const r = await api("/rota?" + params);
      if (istek !== sonIstek) return;   // eski cevap yenisinin üstüne yazmasın
      ciz(r, yaklas);
      kartCiz(r);
      alternatifGoster(params, istek);
    } catch (hata) {
      if (istek !== sonIstek) return;
      kart.hidden = false;
      kart.className = "ulasilamaz";
      kart.textContent = "Rota hesaplanamadı: " + hata.message;
    }
  }

  // 7) Alternatif rota: en iyi rotadaki bir yol kapanırsa ikinci en iyi rota (kesikli çizgi + kartta bir satır).
  async function alternatifGoster(params, istek) {
    try {
      const v = await api("/karar/alternatif-rota?" + params);
      if (istek !== sonIstek || !v.alternatif) return;
      const a = v.alternatif;
      const noktalar = a.guzergah.map((id) => [yerler[id].lat, yerler[id].lon]);
      L.polyline(noktalar, { color: "#7b1fa2", weight: 5, dashArray: "8 8", opacity: 0.9, interactive: false }).addTo(katman);
      const satir = document.createElement("p");
      satir.className = "alternatif";
      satir.textContent = `Alternatif: ${a.kapanan_yol} kapanırsa ${a.yollar.join(" → ")} üzerinden ${a.hedef_ad}, ${String(a.maliyet).replace(".", ",")} birim (mor kesikli çizgi).`;
      kart.querySelector("small")?.before(satir);
    } catch (_) { /* alternatif yoksa sessiz geç */ }
  }

  // 5) Ulaşılamayan köyler: seçilen saatte (ambulansla bile) hastaneye yolu kalmayan köyler kırmızı halka + özet.
  const ulasimsizKatman = L.layerGroup().addTo(harita);
  const uyari = document.createElement("div");
  uyari.id = "ulasimsiz-uyari";
  uyari.hidden = true;
  document.getElementById("sekme-harita").append(uyari);

  async function ulasimsizlariGoster() {
    const params = new URLSearchParams({ arac: "4x4" });
    const saat = window.seciliSaat?.();
    if (saat != null) params.set("saat", iki(saat));
    try {
      if (!Object.keys(yerler).length) await yerleriYukle();
      const v = await api("/karar/kureme-onceligi?" + params);
      ulasimsizKatman.clearLayers();
      for (const id of v.ulasimsiz_koyler) {
        const y = yerler[id];
        if (y) L.circleMarker([y.lat, y.lon], { radius: 14, weight: 4, color: "#c62828", fill: true, fillOpacity: 0.15, interactive: false }).addTo(ulasimsizKatman);
      }
      const zaman = saat == null ? "elle girilen yol durumuyla" : `saat ${iki(saat)}:00'da`;
      uyari.textContent = v.ulasimsiz_koyler.length
        ? `⚠ ${zaman} ambulansla bile hastaneye ulaşamayan ${v.ulasimsiz_koyler.length} köy, ${v.ulasimsiz_nufus} kişi: ${v.ulasimsiz_koy_adlari.join(", ")}`
        : `✓ ${zaman} bütün köyler hastaneye ulaşabiliyor`;
      uyari.className = v.ulasimsiz_koyler.length ? "var" : "yok";
      uyari.hidden = false;
    } catch (_) { uyari.hidden = true; }
  }

  function temizle() {
    kaynak = null;
    katman.clearLayers();
    kart.hidden = true;
  }

  window.rotaGoster = async (id) => {
    if (!yerler[id]) await yerleriYukle();
    if (yerler[id]?.tur !== "koy") return; // ilçe merkezlerinde zaten hastane var
    kaynak = id;
    rotayiYenile(true);
  };

  // Saat ya da yol durumu değişince harita yenilenir; rota da onunla birlikte.
  const eskiYenile = window.haritayiYenile;
  window.haritayiYenile = async (...a) => {
    await eskiYenile?.(...a);
    rotayiYenile(false);
    ulasimsizlariGoster();
  };
  yerleriYukle().then(ulasimsizlariGoster).catch(() => {});
})();
