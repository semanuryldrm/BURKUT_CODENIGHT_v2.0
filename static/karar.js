// Karar destek sekmesi (ekstra). Veri: GET /karar/ulasilabilirlik, /karar/kureme-onceligi, /karar/en-erken-cikis
// Sayıların hepsi çekirdeğin risk ve rota motorundan gelir; burada yalnızca gösterilir.
(() => {
  const SEVIYE = {
    standart: { renk: "#2e7d32", ad: "Normal araç ulaşır" },
    "4x4": { renk: "#f57c00", ad: "Yalnız ambulans / 4x4" },
    yok: { renk: "#c62828", ad: "Hiçbir araç ulaşamaz" },
  };
  const iki = (s) => String(s).padStart(2, "0");
  const saatSecenekleri = (secili) =>
    Array.from({ length: 24 }, (_, s) => `<option value="${iki(s)}" ${s === secili ? "selected" : ""}>${iki(s)}:00</option>`).join("");
  const kacis = (t) => String(t ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const sayi = (x) => String(x).replace(".", ",");

  const kok = document.getElementById("sekme-karar");
  kok.innerHTML = `
    <h2>24 saatlik ulaşılabilirlik</h2>
    <p class="karar-aciklama">Her hücre: o saatte köyden en yakın hastaneye hangi araç ulaşabiliyor (15 Ocak 2027). Hücreye tıklayınca o saat için küreme önceliği hesaplanır.</p>
    <div id="karar-lejant" class="karar-lejant">${Object.values(SEVIYE).map((v) => `<span><i style="background:${v.renk}"></i>${v.ad}</span>`).join("")}</div>
    <div class="tablo-kutusu"><table id="karar-isi"></table></div>

    <div class="karar-izgara">
      <div>
        <h2>Kar küreme önceliği</h2>
        <div class="filtreler">
          <label>Saat <select id="kureme-saat">${saatSecenekleri(3)}</select></label>
          <label>Araç <select id="kureme-arac"><option value="4x4">Ambulans / 4x4</option><option value="standart">Standart</option></select></label>
        </div>
        <p id="kureme-ozet" class="karar-ozet" role="status"></p>
        <table><thead><tr><th>Sıra</th><th>Yol</th><th>Kurtarılan köyler</th><th>Nüfus</th><th>Rota kısalması</th></tr></thead>
        <tbody id="kureme-satirlari"></tbody></table>
      </div>
      <div>
        <h2>En erken güvenli çıkış</h2>
        <div class="filtreler">
          <label>Köy <select id="erken-koy"></select></label>
          <label>Araç <select id="erken-arac"><option value="4x4">Ambulans / 4x4</option><option value="standart">Standart</option></select></label>
          <label>Saatten itibaren <select id="erken-saat">${saatSecenekleri(3)}</select></label>
        </div>
        <div id="erken-sonuc" class="karar-ozet" role="status"></div>
      </div>
    </div>`;

  const $ = (id) => document.getElementById(id);
  const hata = (el, e) => (el.textContent = e instanceof TypeError ? "Sunucuya ulaşılamıyor" : e.message);

  async function isiHaritasi() {
    try {
      const veri = await api("/karar/ulasilabilirlik");
      const bas = `<thead><tr><th>Köy</th>${Array.from({ length: 24 }, (_, s) => `<th>${iki(s)}</th>`).join("")}</tr></thead>`;
      const govde = veri.koyler.map((k) => `<tr><th title="${kacis(k.ilce)} · ${k.nufus} kişi">${kacis(k.ad)}</th>${k.saatler
        .map((h) => `<td data-saat="${h.saat}" style="background:${SEVIYE[h.seviye].renk}"
          title="${kacis(k.ad)} ${iki(h.saat)}:00 – ${SEVIYE[h.seviye].ad}${h.hedef ? ` → ${h.hedef}, maliyet ${sayi(h.maliyet)}` : ""}"></td>`).join("")}</tr>`).join("");
      const alt = `<tfoot><tr><th>Ulaşımsız nüfus</th>${veri.saatlik_ulasimsiz_nufus.map((n) => `<td class="nufus">${n || ""}</td>`).join("")}</tr></tfoot>`;
      $("karar-isi").innerHTML = bas + `<tbody>${govde}</tbody>` + alt;
      $("erken-koy").innerHTML = veri.koyler.map((k) => `<option value="${k.id}">${kacis(k.ad)} (${k.id})</option>`).join("");
      enErken();
    } catch (e) { hata($("karar-isi"), e); }
  }

  async function kureme() {
    const ozet = $("kureme-ozet"), satirlar = $("kureme-satirlari");
    try {
      const v = await api(`/karar/kureme-onceligi?saat=${$("kureme-saat").value}&arac=${$("kureme-arac").value}`);
      ozet.textContent = v.ulasimsiz_koyler.length
        ? `${$("kureme-saat").value}:00'da ${v.ulasimsiz_koyler.length} köy (${v.ulasimsiz_nufus} kişi) hastaneye ulaşamıyor: ${v.ulasimsiz_koy_adlari.join(", ")}.`
        : `${$("kureme-saat").value}:00'da ulaşımsız köy yok.`;
      const faydali = v.oneriler.filter((o) => o.fayda);
      satirlar.innerHTML = faydali.length ? faydali.map((o) => `<tr>
          <td>${o.sira}</td><td><b>${o.yol_id}</b> ${kacis(o.baslangic_ad)} – ${kacis(o.bitis_ad)} (${sayi(o.uzunluk_km)} km)</td>
          <td>${kacis(o.kurtarilan_koy_adlari.join(", ")) || "–"}</td><td>${o.kurtarilan_nufus || "–"}</td>
          <td>${o.maliyet_kazanci ? sayi(o.maliyet_kazanci) : "–"}</td></tr>`).join("")
        : `<tr><td colspan="5">Tek başına fayda sağlayan kapalı yol yok.</td></tr>`;
    } catch (e) { hata(ozet, e); }
  }

  async function enErken() {
    const kutu = $("erken-sonuc");
    if (!$("erken-koy").value) return;
    try {
      const v = await api(`/karar/en-erken-cikis?kaynak=${$("erken-koy").value}&arac=${$("erken-arac").value}&saat=${$("erken-saat").value}`);
      const bas = `${iki(v.baslangic_saat)}:00`;
      const metin = v.sonuc !== "ULAŞILDI"
        ? `${kacis(v.kaynak_ad)}: ${bas} ile 23:00 arasında hiçbir hastaneye ulaşılamıyor.`
        : v.bekleme_saat === 0
          ? `${kacis(v.kaynak_ad)}: hemen çıkılabilir → ${kacis(v.hedef_ad)}, maliyet ${sayi(v.maliyet)} (${v.yollar.join(" → ")}).`
          : `${kacis(v.kaynak_ad)}: en erken <b>${iki(v.saat)}:00</b> (${v.bekleme_saat} saat bekleme) → ${kacis(v.hedef_ad)}, maliyet ${sayi(v.maliyet)} (${v.yollar.join(" → ")}).`;
      const gerekce = v.simdi_gerekce.map((g) => `<li>${kacis(g.neden)}</li>`).join("");
      kutu.innerHTML = `<p>${metin}</p>${gerekce ? `<p>${bas}'da neden çıkılamıyor:</p><ul>${gerekce}</ul>` : ""}`;
    } catch (e) { hata(kutu, e); }
  }

  $("karar-isi").addEventListener("click", (e) => {
    const td = e.target.closest("td[data-saat]");
    if (!td) return;
    $("kureme-saat").value = iki(td.dataset.saat);
    $("erken-saat").value = iki(td.dataset.saat);
    kureme(); enErken();
  });
  ["kureme-saat", "kureme-arac"].forEach((id) => $(id).addEventListener("change", kureme));
  ["erken-koy", "erken-arac", "erken-saat"].forEach((id) => $(id).addEventListener("change", enErken));

  // Elle durum değişince (durum paneli) tablolar tazelensin.
  window.kararYenile = () => { isiHaritasi(); kureme(); };
  isiHaritasi();
  kureme();
})();
