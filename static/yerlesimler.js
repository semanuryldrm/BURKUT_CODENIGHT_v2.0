// Yerleşimler sekmesi ve detay paneli.  Sorumlu: İlayda (#6, #8)
// Sağlanacak: window.yerlesimSecildi(id)
// Veri: GET /yerlesimler?ilce=&sirala=&yon=   GET /yerlesimler/{id}

// Her şey bu fonksiyonun içinde: isimler diğer JS dosyalarıyla çakışmaz.
(() => {
  // Metni HTML'e güvenle koymak için (durum.js de kullanır).
  window.htmlTemizle = (metin) =>
    String(metin ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

  const TUR_ADI = { merkez: "İlçe merkezi", koy: "Köy" };

  // ---------- #6: Yerleşimler sekmesi ----------
  const sekme = document.getElementById("sekme-yerlesimler");
  sekme.innerHTML = `
    <div class="arac-cubugu">
      <label>İlçe: <select id="yer-ilce"><option value="">Tümü</option></select></label>
      <button data-sirala="rakim">Rakım</button>
      <button data-sirala="nufus">Nüfus</button>
      <span id="yer-sayi"></span>
    </div>
    <p id="yer-hata" class="hata"></p>
    <table>
      <thead><tr><th>Ad</th><th>İlçe</th><th>Tür</th><th>Rakım (m)</th><th>Nüfus</th></tr></thead>
      <tbody id="yer-govde"></tbody>
    </table>`;

  const ilceSecimi = document.getElementById("yer-ilce");
  const govde = document.getElementById("yer-govde");
  const butonlar = sekme.querySelectorAll("[data-sirala]");

  let sirala = ""; // "", "rakim" veya "nufus"
  let yon = "asc";
  let istekNo = 0; // hızlı tıklamada eski cevabın yenisini ezmesini önler

  async function listeyiYukle() {
    const no = ++istekNo;
    const p = new URLSearchParams(); // Türkçe karakterleri de doğru kodlar
    if (ilceSecimi.value) p.set("ilce", ilceSecimi.value);
    if (sirala) {
      p.set("sirala", sirala);
      p.set("yon", yon);
    }

    const hata = document.getElementById("yer-hata");
    try {
      const liste = await api("/yerlesimler?" + p);
      if (no !== istekNo) return;
      hata.textContent = "";
      document.getElementById("yer-sayi").textContent = `${liste.length} yerleşim`;
      govde.innerHTML = liste
        .map(
          (y) => `
          <tr class="tiklanir" data-id="${htmlTemizle(y.id)}">
            <td>${htmlTemizle(y.ad)}</td><td>${htmlTemizle(y.ilce)}</td>
            <td>${TUR_ADI[y.tur]}</td><td>${y.rakim_m}</td><td>${y.nufus ?? "–"}</td>
          </tr>`
        )
        .join("");
    } catch (e) {
      if (no === istekNo) hata.textContent = "Liste yüklenemedi: " + e.message;
    }
  }

  // Açılır menüdeki ilçeler: her ilçenin bir merkezi var, adları oradan alınır.
  async function ilceleriYukle() {
    try {
      const merkezler = await api("/yerlesimler?tur=merkez");
      merkezler
        .map((m) => m.ilce)
        .sort((a, b) => a.localeCompare(b, "tr"))
        .forEach((ilce) => ilceSecimi.add(new Option(ilce, ilce)));
    } catch (e) {
      document.getElementById("yer-hata").textContent = "İlçeler yüklenemedi: " + e.message;
    }
  }

  ilceSecimi.addEventListener("change", listeyiYukle);

  // İlk tıklama artan, aynı butona tekrar tıklama azalan sıralar.
  butonlar.forEach((b) =>
    b.addEventListener("click", () => {
      yon = sirala === b.dataset.sirala && yon === "asc" ? "desc" : "asc";
      sirala = b.dataset.sirala;
      butonlar.forEach((x) => {
        const ad = x.dataset.sirala === "rakim" ? "Rakım" : "Nüfus";
        x.textContent = x === b ? `${ad} ${yon === "asc" ? "▲" : "▼"}` : ad;
      });
      listeyiYukle();
    })
  );

  govde.addEventListener("click", (olay) => {
    const satir = olay.target.closest("tr[data-id]");
    if (satir) window.yerlesimSecildi?.(satir.dataset.id);
  });

  ilceleriYukle();
  listeyiYukle();

  // ---------- #8: Yerleşim detay paneli ----------
  const panel = document.getElementById("yan-panel");
  const detay = document.getElementById("yerlesim-detay");

  window.yerlesimSecildi = async (id) => {
    // Panelde son seçilen neyse o kalsın: cevap gelene kadar başka bir şeye
    // tıklandıysa eski cevap çizilmez. (durum.js de aynı alanı kullanır.)
    const secim = (panel.dataset.secim = "yerlesim:" + id);
    panel.hidden = false;
    document.getElementById("durum-paneli").innerHTML = "";
    detay.textContent = "Yükleniyor…";

    try {
      const y = await api("/yerlesimler/" + encodeURIComponent(id));
      if (panel.dataset.secim !== secim) return;

      const rozet = (durum) =>
        `<span class="rozet" style="background:${RENK[durum]}">${DURUM_ADI[durum]}</span>`;

      detay.innerHTML = `
        <h2>${htmlTemizle(y.ad)}</h2>
        <p>${TUR_ADI[y.tur]} · ${htmlTemizle(y.ilce)} · ${y.rakim_m} m
          ${y.nufus != null ? ` · Nüfus ${y.nufus}` : ""}${y.hastane ? " · Hastane var" : ""}</p>
        <h3>Bağlı yollar (${y.bagli_yollar.length})</h3>
        <table>
          <tr><th>Yol</th><th>Güzergâh</th><th>Km</th><th>Durum</th></tr>
          ${y.bagli_yollar
            .map(
              (yol) => `
              <tr class="tiklanir" data-yol="${htmlTemizle(yol.id)}">
                <td>${htmlTemizle(yol.id)}</td>
                <td>${htmlTemizle(yol.baslangic_ad)} – ${htmlTemizle(yol.bitis_ad)}</td>
                <td>${yol.uzunluk_km}</td><td>${rozet(yol.durum)}</td>
              </tr>`
            )
            .join("")}
        </table>
        <h3>Komşu yerleşimler</h3>
        <table>
          <tr><th>Yerleşim</th><th>Yol</th><th>Durum</th></tr>
          ${y.komsular
            .map(
              (k) => `
              <tr class="tiklanir" data-yerlesim="${htmlTemizle(k.id)}">
                <td>${htmlTemizle(k.ad)}</td><td>${htmlTemizle(k.yol_id)}</td>
                <td>${rozet(k.durum)}</td>
              </tr>`
            )
            .join("")}
        </table>`;
    } catch (e) {
      if (panel.dataset.secim === secim) detay.textContent = "Detay yüklenemedi: " + e.message;
    }
  };

  // Yola tıklayınca durum paneli, komşuya tıklayınca o yerleşimin detayı açılır.
  detay.addEventListener("click", (olay) => {
    const satir = olay.target.closest("tr");
    if (satir?.dataset.yol) window.yolSecildi?.(satir.dataset.yol);
    else if (satir?.dataset.yerlesim) window.yerlesimSecildi(satir.dataset.yerlesim);
  });
})();
