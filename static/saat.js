// 2.4 Haritada saat seçici.  Sorumlu: Semanur (#34)
// Saat seçilince yolların durumu risk motorundan (GET /risk?saat=, İlayda #29) okunur
// ve harita yeniden renklenir. "Elle girilen" seçiliyken Modül 1'deki manuel durum gösterilir.
// Sağlanan: window.saatliDurumlar(yollar), window.riskSatirlari(yol), window.seciliSaat()
// harita.js'ten ÖNCE yüklenir; kontrol, harita panelinin başına eklenir.
(() => {
  const ETKEN_ADI = { tip: "Yol tipi", kar: "Kar", ruzgar: "Rüzgâr", rakim: "Rakım", buzlanma: "Buzlanma" };
  let saat = null; // null = elle girilen durum

  const iki = (n) => String(n).padStart(2, "0");
  window.seciliSaat = () => saat;

  // harita.js /harita verisini aldıktan sonra bunu çağırır.
  window.saatliDurumlar = async (yollar) => {
    if (saat === null) return yollar;
    const risk = await api("/risk?saat=" + iki(saat));
    const yolRiski = Object.fromEntries(risk.map((r) => [r.yol_id, r]));
    return yollar.map((y) => {
      const r = yolRiski[y.id];
      return r
        ? { ...y, durum: r.durum, skor: r.skor, etkenler: r.etkenler, manuel_durum: r.manuel_durum ?? y.durum }
        : y;
    });
  };

  // Yol balonuna eklenecek satırlar.
  window.riskSatirlari = (yol) => {
    if (yol.skor == null) return [];
    const etkenler = Object.entries(yol.etkenler || {})
      .filter(([, puan]) => puan)
      .map(([ad, puan]) => `${ETKEN_ADI[ad] || ad} +${puan}`)
      .join(", ");
    return [
      `Risk skoru (${iki(saat)}:00): ${yol.skor}${etkenler ? " · " + etkenler : ""}`,
      `Elle girilen durum: ${DURUM_ADI[yol.manuel_durum] || "-"}`,
    ];
  };

  function kontrolEkle() {
    const panel = document.getElementById("yol-paneli");
    if (!panel) return setTimeout(kontrolEkle, 50); // harita.js paneli oluşturana kadar bekle
    const kutu = document.createElement("div");
    kutu.id = "saat-secici";
    kutu.innerHTML = `
      <label><input type="checkbox" id="saat-acik"> Hava riskine göre göster (15 Ocak 2027)</label>
      <div class="saat-satiri">
        <input type="range" id="saat-kaydirici" min="0" max="23" step="1" value="${new Date().getHours()}" disabled
               aria-label="Saat">
        <output id="saat-etiketi">Elle girilen durum</output>
        <button type="button" id="saat-oynat" title="24 saati oynat">▶ oynat</button>
      </div>`;
    panel.querySelector("h2").after(kutu);

    const acik = kutu.querySelector("#saat-acik");
    const kaydirici = kutu.querySelector("#saat-kaydirici");
    const etiket = kutu.querySelector("#saat-etiketi");
    let zamanlayici;

    function uygula() {
      saat = acik.checked ? Number(kaydirici.value) : null;
      kaydirici.disabled = !acik.checked;
      etiket.textContent = saat === null ? "Elle girilen durum" : `${iki(saat)}:00`;
      clearTimeout(zamanlayici); // kaydırırken her adımda istek atmasın
      zamanlayici = setTimeout(() => window.haritayiYenile?.(), 150);
    }
    acik.addEventListener("change", uygula);
    kaydirici.addEventListener("input", uygula);

    // Ekstra: saat oynatıcı. 24 saat ~0,8 sn arayla akar; tekrar basınca durur.
    const oynat = kutu.querySelector("#saat-oynat");
    let oynatici = null;
    oynat.addEventListener("click", () => {
      if (oynatici) { clearInterval(oynatici); oynatici = null; oynat.textContent = "▶ oynat"; return; }
      if (!acik.checked) acik.checked = true;
      oynat.textContent = "⏸ durdur";
      oynatici = setInterval(() => {
        kaydirici.value = (Number(kaydirici.value) + 1) % 24;
        uygula();
      }, 800);
    });
  }
  kontrolEkle();
})();
