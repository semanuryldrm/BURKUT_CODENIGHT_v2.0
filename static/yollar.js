// Yollar sekmesi.  Sorumlu: Ertuğrul (#12)
// Veri: GET /yollar?durum=&tip=&hava_bolgesi=
// Satıra tıklanınca: yolSecildi(id)
// Sağlanan: window.yollariYenile()  (durum değişince tabloyu tazeler)
(() => {
  const TIP_ADI = { asfalt: "Asfalt", stabilize: "Stabilize", toprak: "Toprak" };
  const BOLGELER = ["Adilcevaz", "Ahlat", "Güroymak", "Hizan", "Merkez", "Mutki", "Tatvan"];

  // Sunucu kapalıysa tarayıcı TypeError verir; onun İngilizce metni yerine Türkçe açıklama göster.
  const hataMetni = (hata) => (hata instanceof TypeError ? "Sunucuya ulaşılamıyor" : hata.message);

  const secenekler = (adlar) =>
    Object.entries(adlar).map(([deger, ad]) => `<option value="${deger}">${ad}</option>`).join("");

  document.getElementById("sekme-yollar").innerHTML = `
    <div class="filtreler">
      <label>Durum <select id="yol-durum"><option value="">Tümü</option>${secenekler(DURUM_ADI)}</select></label>
      <label>Tip <select id="yol-tip"><option value="">Tümü</option>${secenekler(TIP_ADI)}</select></label>
      <label>Hava bölgesi <select id="yol-bolge"><option value="">Tümü</option>
        ${BOLGELER.map((b) => `<option>${b}</option>`).join("")}</select></label>
      <span id="yol-sayisi"></span>
    </div>
    <table>
      <thead><tr>
        <th>No</th><th>Başlangıç</th><th>Bitiş</th><th>Uzunluk (km)</th><th>Tip</th>
        <th>En yüksek rakım (m)</th><th>Hava bölgesi</th><th>Durum</th>
      </tr></thead>
      <tbody id="yol-satirlari"></tbody>
    </table>`;

  const durumSec = document.getElementById("yol-durum");
  const tipSec = document.getElementById("yol-tip");
  const bolgeSec = document.getElementById("yol-bolge");
  const govde = document.getElementById("yol-satirlari");
  const sayi = document.getElementById("yol-sayisi");

  function satirOlustur(yol) {
    const tr = document.createElement("tr");
    tr.className = "tiklanir";
    const hucreler = [
      yol.id, yol.baslangic_ad, yol.bitis_ad, yol.uzunluk_km,
      TIP_ADI[yol.tip], yol.en_yuksek_rakim_m, yol.hava_bolgesi, DURUM_ADI[yol.durum],
    ];
    for (const deger of hucreler) tr.insertCell().textContent = deger;

    const durumHucresi = tr.lastElementChild;
    durumHucresi.className = "durum-hucre";
    durumHucresi.style.background = RENK[yol.durum];

    tr.onclick = () => window.yolSecildi?.(yol.id); // paneli İlayda açar (#10)
    return tr;
  }

  let sonIstek = 0; // filtre hızlı değişirse geç gelen eski cevabı yok saymak için

  async function yollariYenile() {
    const istek = ++sonIstek;
    const filtre = new URLSearchParams();
    if (durumSec.value) filtre.set("durum", durumSec.value);
    if (tipSec.value) filtre.set("tip", tipSec.value);
    if (bolgeSec.value) filtre.set("hava_bolgesi", bolgeSec.value);
    try {
      const yollar = await api("/yollar?" + filtre);
      if (istek !== sonIstek) return;
      govde.replaceChildren(...yollar.map(satirOlustur));
      sayi.textContent = yollar.length ? `${yollar.length} yol` : "Bu filtrelere uyan yol yok";
    } catch (hata) {
      if (istek !== sonIstek) return;
      govde.replaceChildren();
      sayi.textContent = "Yollar yüklenemedi: " + hataMetni(hata);
    }
  }

  for (const secim of [durumSec, tipSec, bolgeSec]) secim.onchange = yollariYenile;
  window.yollariYenile = yollariYenile;
  yollariYenile();
})();
