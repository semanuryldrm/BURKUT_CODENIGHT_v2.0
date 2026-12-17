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
})();
