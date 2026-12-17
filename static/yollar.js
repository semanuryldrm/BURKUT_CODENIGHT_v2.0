// Yollar sekmesi.  Sorumlu: Ertuğrul (#12)
// Veri: GET /yollar?durum=&tip=&hava_bolgesi=   (arama ve sıralama tarayıcıda yapılır)
// Satıra tıklanınca: yolSecildi(id)   Haritada göster: yoluHaritadaGoster(id)
// Sağlanan: window.yollariYenile()  (durum değişince tabloyu tazeler)
(() => {
  const TIP_ADI = { asfalt: "Asfalt", stabilize: "Stabilize", toprak: "Toprak" };
  const BOLGELER = ["Adilcevaz", "Ahlat", "Güroymak", "Hizan", "Merkez", "Mutki", "Tatvan"];
  const SUTUNLAR = [
    ["id", "No"], ["baslangic_ad", "Başlangıç"], ["bitis_ad", "Bitiş"], ["uzunluk_km", "Uzunluk (km)"],
    ["tip", "Tip"], ["en_yuksek_rakim_m", "En yüksek rakım (m)"], ["hava_bolgesi", "Hava bölgesi"], ["durum", "Durum"],
  ];

  // Sunucu kapalıysa tarayıcı TypeError verir; onun İngilizce metni yerine Türkçe açıklama göster.
  const hataMetni = (hata) => (hata instanceof TypeError ? "Sunucuya ulaşılamıyor" : hata.message);

  const secenekler = (adlar) =>
    Object.entries(adlar).map(([deger, ad]) => `<option value="${deger}">${ad}</option>`).join("");

  document.getElementById("sekme-yollar").innerHTML = `
    <div class="filtreler">
      <label>Ara <input id="yol-tablo-ara" type="search" placeholder="Yol no veya yerleşim"></label>
      <label>Durum <select id="yol-durum"><option value="">Tümü</option>${secenekler(DURUM_ADI)}</select></label>
      <label>Tip <select id="yol-tip"><option value="">Tümü</option>${secenekler(TIP_ADI)}</select></label>
      <label>Hava bölgesi <select id="yol-bolge"><option value="">Tümü</option>
        ${BOLGELER.map((b) => `<option>${b}</option>`).join("")}</select></label>
      <button id="yol-temizle">Filtreleri temizle</button>
      <span id="yol-sayisi" role="status"></span>
    </div>
    <div class="tablo-kutusu"><table>
      <thead><tr>
        ${SUTUNLAR.map(([alan, ad]) => `<th data-alan="${alan}"><button>${ad}</button></th>`).join("")}
        <th></th>
      </tr></thead>
      <tbody id="yol-satirlari"></tbody>
    </table></div>`;

  const sec = (id) => document.getElementById(id);
  const ara = sec("yol-tablo-ara"), durumSec = sec("yol-durum"), tipSec = sec("yol-tip"), bolgeSec = sec("yol-bolge");
  const basliklar = document.querySelectorAll("#sekme-yollar th[data-alan]");

  let yollar = []; // sunucudan gelen, filtrelenmiş yollar
  let sirala = { alan: "id", yon: 1 }; // yon: 1 artan, -1 azalan

  function satirOlustur(yol) {
    const tr = document.createElement("tr");
    const hucreler = [
      yol.id, yol.baslangic_ad, yol.bitis_ad, yol.uzunluk_km,
      TIP_ADI[yol.tip], yol.en_yuksek_rakim_m, yol.hava_bolgesi, DURUM_ADI[yol.durum],
    ];
    for (const deger of hucreler) tr.insertCell().textContent = deger;

    // Yol numarası düğme olduğu için satır klavyeyle de açılabilir (tıklama satıra ulaşır).
    const no = document.createElement("button");
    no.className = "yol-no";
    no.textContent = yol.id;
    tr.cells[0].replaceChildren(no);

    tr.cells[7].className = "durum-hucre";
    tr.cells[7].dataset.durum = yol.durum;
    tr.cells[7].style.background = RENK[yol.durum];

    const goster = document.createElement("button");
    goster.textContent = "Haritada göster";
    goster.onclick = (olay) => {
      olay.stopPropagation(); // satırın tıklaması ayrıca çalışmasın
      window.yoluHaritadaGoster?.(yol.id);
    };
    tr.insertCell().append(goster);

    tr.onclick = () => window.yolSecildi?.(yol.id); // paneli İlayda açar (#10)
    return tr;
  }

  function tabloyuCiz() {
    const { alan, yon } = sirala;
    const aranan = sadelestir(ara.value.trim());
    const gorunen = yollar
      .filter((y) => sadelestir(`${y.id} ${y.baslangic_ad} ${y.bitis_ad}`).includes(aranan))
      .sort((a, b) => yon * (typeof a[alan] === "number" ? a[alan] - b[alan] : a[alan].localeCompare(b[alan], "tr")));
    sec("yol-satirlari").replaceChildren(...gorunen.map(satirOlustur));
    sec("yol-sayisi").textContent = gorunen.length ? `${gorunen.length} yol` : "Bu filtrelere uyan yol yok";
    for (const th of basliklar) {
      th.ariaSort = th.dataset.alan !== alan ? "none" : yon === 1 ? "ascending" : "descending";
    }
  }

  let sonIstek = 0; // filtre hızlı değişirse geç gelen eski cevabı yok saymak için

  async function yollariYenile() {
    const istek = ++sonIstek;
    const filtre = new URLSearchParams();
    if (durumSec.value) filtre.set("durum", durumSec.value);
    if (tipSec.value) filtre.set("tip", tipSec.value);
    if (bolgeSec.value) filtre.set("hava_bolgesi", bolgeSec.value);
    try {
      const cevap = await api("/yollar?" + filtre);
      if (istek !== sonIstek) return;
      yollar = cevap;
      tabloyuCiz();
    } catch (hata) {
      if (istek !== sonIstek) return;
      sec("yol-satirlari").replaceChildren();
      sec("yol-sayisi").textContent = "Yollar yüklenemedi: " + hataMetni(hata);
    }
  }

  for (const th of basliklar) {
    th.firstChild.onclick = () => {
      const alan = th.dataset.alan;
      sirala = { alan, yon: sirala.alan === alan ? -sirala.yon : 1 };
      tabloyuCiz();
    };
  }
  ara.oninput = tabloyuCiz;
  for (const secim of [durumSec, tipSec, bolgeSec]) secim.onchange = yollariYenile;
  sec("yol-temizle").onclick = () => {
    ara.value = durumSec.value = tipSec.value = bolgeSec.value = "";
    yollariYenile();
  };

  window.yollariYenile = yollariYenile;
  yollariYenile();
})();
