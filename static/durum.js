// Durum değiştirme formu ve geçmiş tablosu.  Sorumlu: İlayda (#10)
// Sağlanacak: window.yolSecildi(id)
// Veri: PATCH /yollar/{id}/durum   GET /yollar/{id}/gecmis
// Kaydettikten sonra: haritayiYenile()

(() => {
  const panel = document.getElementById("yan-panel");
  const kutu = document.getElementById("durum-paneli");
  let sonKim = ""; // aynı kişi art arda değişiklik yaparsa adını tekrar yazmasın

  const rozet = (durum) =>
    `<span class="rozet" style="background:${RENK[durum]}">${DURUM_ADI[durum]}</span>`;

  window.yolSecildi = async (id) => {
    const secim = (panel.dataset.secim = "yol:" + id);
    const yolAdresi = "/yollar/" + encodeURIComponent(id);
    panel.hidden = false;
    document.getElementById("yerlesim-detay").innerHTML = "";
    kutu.textContent = "Yükleniyor…";

    try {
      // Yol bilgisi GET /yollar/{id}'den gelir (#11, Ertuğrul). O uç henüz yoksa
      // panel yine açılır, sadece yolun adı ve şu anki durumu görünmez.
      const [yol, gecmis] = await Promise.all([
        api(yolAdresi).catch(() => ({ id })),
        api(yolAdresi + "/gecmis"),
      ]);
      if (panel.dataset.secim !== secim) return;
      ciz(yol, gecmis, yolAdresi);
    } catch (e) {
      if (panel.dataset.secim === secim) kutu.textContent = "Yol yüklenemedi: " + e.message;
    }
  };

  function ciz(yol, gecmis, yolAdresi) {
    const guzergah = yol.baslangic
      ? `<p>${htmlTemizle(yol.baslangic_ad || yol.baslangic)} – ${htmlTemizle(yol.bitis_ad || yol.bitis)}</p>`
      : "";
    const secenekler = Object.keys(DURUM_ADI)
      .filter((d) => d !== yol.durum) // aynı duruma geçiş zaten 400 döner
      .map((d) => `<option value="${d}">${DURUM_ADI[d]}</option>`)
      .join("");

    kutu.innerHTML = `
      <h2>Yol ${htmlTemizle(yol.id)} ${yol.durum ? rozet(yol.durum) : ""}</h2>
      ${guzergah}
      <form class="durum-formu">
        <label>Yeni durum <select name="yeni">${secenekler}</select></label>
        <label>Kim <input name="kim" required value="${htmlTemizle(sonKim)}"></label>
        <label>Gerekçe <input name="gerekce" required placeholder="ör. Yoğun tipi"></label>
        <button type="submit">Kaydet</button>
        <p class="hata"></p>
      </form>
      <h3>Geçmiş</h3>
      ${gecmis.length ? gecmisTablosu(gecmis) : "<p>Bu yolda henüz değişiklik yok.</p>"}`;

    kutu.querySelector("form").addEventListener("submit", (olay) => {
      olay.preventDefault(); // sayfa yenilenmesin
      kaydet(olay.target, yol.id, yolAdresi);
    });
  }

  function gecmisTablosu(gecmis) {
    const satirlar = gecmis.map(
      (g) => `
      <tr>
        <td>${htmlTemizle(g.kim)}</td>
        <td>${new Date(g.zaman).toLocaleString("tr-TR")}</td>
        <td>${DURUM_ADI[g.eski]} → ${DURUM_ADI[g.yeni]}</td>
        <td>${htmlTemizle(g.gerekce)}</td>
      </tr>`
    );
    return `<table>
      <tr><th>Kim</th><th>Ne zaman</th><th>Değişim</th><th>Gerekçe</th></tr>
      ${satirlar.join("")}</table>`;
  }

  async function kaydet(form, id, yolAdresi) {
    const dugme = form.querySelector("button");
    const hata = form.querySelector(".hata");
    const govde = Object.fromEntries(new FormData(form)); // {yeni, kim, gerekce}
    dugme.disabled = true; // çift tıklamada iki istek gitmesin
    hata.textContent = "";

    try {
      await api(yolAdresi + "/durum", { method: "PATCH", body: JSON.stringify(govde) });
    } catch (e) {
      hata.textContent = e.message; // sunucudan gelen {"hata": "..."} metni
      dugme.disabled = false;
      return;
    }

    sonKim = govde.kim.trim();
    window.haritayiYenile?.(); // Ertuğrul (#15): çizginin rengi güncellensin
    window.kararYenile?.();    // ekstra: karar destek tabloları da güncellensin
    // Kullanıcı bu arada başka bir şeye geçmediyse paneli tazele.
    if (panel.dataset.secim === "yol:" + id) window.yolSecildi(id);
  }
})();
