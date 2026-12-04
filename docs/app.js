"use strict";

const $ = (s, k = document) => k.querySelector(s);
const $$ = (s, k = document) => [...k.querySelectorAll(s)];
const form = $("#form");
const BOLGELER = ["göğüs", "sırt", "omuz", "kol", "bacak", "kalça", "karın", "baldır"];
const SEVIYE_RENK = { "1-Başlangıç": "var(--yesil)", "2-Orta": "var(--sari)", "3-İleri": "var(--kirmizi)" };
let sonProfil = null;
// Sunucu adresi: config.js'ten gelir. Boşsa sayfa ile aynı sunucu kullanılır (yerel çalışma).
const API = (window.ATAFIT_API || "").replace(/\/$/, "");
const api = (yol, ayar) => fetch(API + yol, ayar);

/* ------------------------------------------------ sayfa sekmeleri */
$$(".sekme").forEach(b => b.addEventListener("click", () => {
  $$(".sekme").forEach(x => x.classList.toggle("aktif", x === b));
  $$(".sayfa").forEach(s => s.classList.toggle("gizli", s.id !== b.dataset.sayfa));
  if (b.dataset.sayfa === "model") modelYukle();
}));

/* ------------------------------------------------ yağ oranı modu */
function yagModu() {
  const mod = form.yag_mod.value;
  $(".yag-biliyorum").classList.toggle("gizli", mod !== "biliyorum");
  $(".yag-olcu").classList.toggle("gizli", mod !== "olcu");
  $(".kalca").classList.toggle("gizli", form.cinsiyet.value !== "Kadın");
}
$$("input[name=yag_mod]").forEach(r => r.addEventListener("change", yagModu));
form.cinsiyet.addEventListener("change", yagModu);

/* ------------------------------------------------ kan alanları */
api("/kan/testler").then(r => r.json()).then(testler => {
  $("#kan-alanlar").innerHTML = testler.map(t =>
    `<label>${t.ad} <span>${t.birim}</span><input type="number" step="any" min="0" data-kan="${t.anahtar}"></label>`).join("");
});

$("#pdf").addEventListener("change", async e => {
  const dosya = e.target.files[0];
  if (!dosya) return;
  const durum = $("#pdf-durum");
  durum.textContent = "PDF okunuyor…";
  const veri = new FormData(); veri.append("dosya", dosya);
  try {
    const r = await api("/kan/oku", { method: "POST", body: veri });
    const j = await r.json();
    if (!r.ok) throw new Error(j.detail || "PDF okunamadı");
    const adet = Object.keys(j.degerler).length;
    for (const [k, v] of Object.entries(j.degerler)) {
      const alan = $(`[data-kan="${k}"]`);
      if (alan) alan.value = v.deger;
    }
    $("#kan-detay").open = true;
    durum.textContent = adet
      ? `${adet} değer okundu. Aşağıdan kontrol et; yanlış okunan varsa düzelt.`
      : "PDF'te tanıdığımız bir test bulunamadı. Değerleri elle girebilirsin.";
  } catch (err) {
    durum.textContent = `${err.message}. Değerleri elle girebilirsin.`;
    $("#kan-detay").open = true;
  }
});

/* ------------------------------------------------ fotoğraflar ve bölgeler */
$("#foto").addEventListener("change", e => {
  const kutu = $("#foto-onizleme"); kutu.innerHTML = "";
  [...e.target.files].slice(0, 3).forEach(f => {
    const img = document.createElement("img");
    img.src = URL.createObjectURL(f); img.alt = "Yüklediğin fotoğraf";
    kutu.append(img);
  });
});
$("#bolgeler").innerHTML = BOLGELER.map(b =>
  `<button type="button" class="bolge" aria-pressed="false" data-bolge="${b}">${b[0].toLocaleUpperCase("tr")}${b.slice(1)}</button>`).join("");
$("#bolgeler").addEventListener("click", e => {
  const b = e.target.closest(".bolge");
  if (b) b.setAttribute("aria-pressed", b.getAttribute("aria-pressed") !== "true");
});

/* ------------------------------------------------ gönder */
function sayi(ad) {
  const v = form[ad].value.trim();
  return v === "" ? null : Number(v);
}

function profilTopla() {
  const p = {
    yas: sayi("yas"), cinsiyet: form.cinsiyet.value, kilo: sayi("kilo"), boy_cm: sayi("boy_cm"),
    dinlenik_nabiz: sayi("dinlenik_nabiz"), haftalik_gun: sayi("haftalik_gun"),
    seans_suresi: sayi("seans_suresi"), su: sayi("su"), spor_yili: sayi("spor_yili"),
    hedef: form.hedef.value,
    zayif_bolgeler: $$(".bolge[aria-pressed=true]").map(b => b.dataset.bolge),
  };
  if (form.yag_mod.value === "biliyorum") p.yag_orani = sayi("yag_orani");
  else { p.boyun_cm = sayi("boyun_cm"); p.bel_cm = sayi("bel_cm"); p.kalca_cm = sayi("kalca_cm"); }
  const kan = {};
  $$("[data-kan]").forEach(i => { if (i.value !== "") kan[i.dataset.kan] = Number(i.value); });
  if (Object.keys(kan).length) p.kan = kan;
  return p;
}

function eksikKontrol() {
  let ilk = null;
  $$("input[required]", form).forEach(i => {
    const bozuk = !i.checkValidity() || i.value === "";
    i.setAttribute("aria-invalid", bozuk);
    if (bozuk && !ilk) ilk = i;
  });
  if (form.yag_mod.value === "biliyorum" && !form.yag_orani.value) ilk = ilk || form.yag_orani;
  if (form.yag_mod.value === "olcu") {
    const kadin = form.cinsiyet.value === "Kadın";
    for (const ad of ["boyun_cm", "bel_cm", ...(kadin ? ["kalca_cm"] : [])])
      if (!form[ad].value) { ilk = ilk || form[ad]; form[ad].setAttribute("aria-invalid", true); }
  }
  return ilk;
}

form.addEventListener("submit", async e => {
  e.preventDefault();
  const hata = $("#form-hata"); hata.textContent = "";
  const eksik = eksikKontrol();
  if (eksik) {
    hata.textContent = `"${eksik.closest("label").firstChild.textContent.trim()}" alanını kontrol et.`;
    eksik.focus(); return;
  }
  const buton = $(".ana-buton");
  buton.disabled = true; buton.textContent = "Hazırlanıyor…";
  try {
    const p = profilTopla();
    const r = await api("/yardim-et", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(p) });
    const j = await r.json();
    if (!r.ok) throw new Error(Array.isArray(j.detail) ? j.detail.map(d => d.msg).join(", ") : j.detail);
    sonProfil = p;
    raporCiz(j, p);
    if (matchMedia("(max-width: 900px)").matches) $("#rapor").scrollIntoView({ behavior: "smooth" });
  } catch (err) {
    hata.textContent = `Rapor hazırlanamadı: ${err.message}`;
  } finally {
    buton.disabled = false; buton.textContent = "Bana yardım et";
  }
});

/* ------------------------------------------------ rapor */
const kacis = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

function barbell(olas, secilen) {
  // Plakalar: içten dışa ileri (25 kg) → orta → başlangıç. Plaka boyu olasılığı gösterir.
  const sira = ["3-İleri", "2-Orta", "1-Başlangıç"];
  const H = 200, orta = 100;
  let sag = 452, sol = 188, plakalar = "";
  sira.forEach((ad, i) => {
    const p = olas[ad] ?? 0, h = Math.max(18, 170 * p), w = 24;
    const kenar = ad === secilen ? `stroke="var(--demir)" stroke-width="3"` : "";
    const gecikme = `style="animation-delay:${0.15 + i * 0.12}s"`;
    plakalar += `<rect class="plaka" x="${sag}" y="${orta - h / 2}" width="${w}" height="${h}" rx="4" fill="${SEVIYE_RENK[ad]}" ${kenar} ${gecikme}/>`;
    plakalar += `<rect class="plaka" x="${sol - w}" y="${orta - h / 2}" width="${w}" height="${h}" rx="4" fill="${SEVIYE_RENK[ad]}" ${kenar} ${gecikme}/>`;
    sag += w + 4; sol -= w + 4;
  });
  return `<svg class="barbell" viewBox="0 0 640 ${H}" role="img" aria-label="Seviye olasılıkları">
    <rect class="bar" x="10" y="${orta - 5}" width="620" height="10" rx="3"/>
    <rect class="kol" x="196" y="${orta - 12}" width="248" height="24" rx="4"/>
    <rect class="kol" x="440" y="${orta - 18}" width="10" height="36" rx="2"/>
    <rect class="kol" x="190" y="${orta - 18}" width="10" height="36" rx="2"/>
    ${plakalar}</svg>`;
}

function olcek(cins, yag) {
  const erkek = cins === "Erkek";
  const [alt, ust] = erkek ? [3, 40] : [8, 48];
  const sinir = erkek ? [5, 13, 17, 24] : [13, 20, 24, 31];
  const yuzde = v => `${((Math.min(Math.max(v, alt), ust) - alt) / (ust - alt)) * 100}%`;
  const stil = sinir.map((s, i) => `--b${i + 1}:${yuzde(s)}`).join(";");
  const noktalar = [alt, ...sinir, ust], adlar = ["Esansiyel", "Atletik", "Fitness", "Ortalama", "Yüksek"];
  const etiketler = adlar.map((ad, i) => `<span style="left:${yuzde((noktalar[i] + noktalar[i + 1]) / 2)}">${ad}</span>`).join("");
  return `<div class="olcek" style="${stil}" role="img" aria-label="Yağ oranı %${yag}"><i style="left:${yuzde(yag)}"></i></div>
    <div class="olcek-etiket">${etiketler}</div>`;
}

function raporCiz(r, p) {
  const s = r.seviye, seviyeAd = Object.keys(s.olasiliklar).find(k => k.startsWith(String(s.seviye)));
  const modelAd = Object.keys(s.olasiliklar).find(k => k.startsWith(String(s.model_seviye)));
  const tavanNotu = s.model_seviye > s.seviye
    ? `Model ${modelAd.slice(2)} dedi, ama ${p.spor_yili} yıllık deneyimin için programı bir kademe hafif tutuyoruz.`
    : `Lojistik regresyon modeli (${s.model_surumu}) bu olasılıkları hesapladı.`;

  let kanHtml;
  if (r.kan.sonuclar) {
    const satir = r.kan.sonuclar.map(k => {
      const tur = k.Durum.includes("Düşük") ? "dusuk" : k.Durum.includes("Yüksek") ? "yuksek" : "normal";
      return `<tr><td>${kacis(k.Test)}</td><td>${kacis(k["Değer"])}</td><td>${kacis(k.Referans)}</td>
        <td class="durum ${tur}">${kacis(k.Durum)}</td><td class="not not-sutun">${kacis(k.Not)}</td></tr>`;
    }).join("");
    const branslar = Object.entries(r.kan.gidilecek_branslar)
      .map(([b, t]) => `<li><b>${kacis(b)}</b>: ${t.map(kacis).join(", ")}</li>`).join("");
    kanHtml = `<table class="kan-tablo"><thead><tr><th>Test</th><th>Sonuç</th><th>Referans</th><th>Durum</th><th class="not-sutun">Not</th></tr></thead>
      <tbody>${satir}</tbody></table>
      ${branslar ? `<h3>Gitmen önerilen bölümler</h3><ul class="branslar">${branslar}</ul>` : `<p class="basari">Bütün değerlerin referans aralığında.</p>`}
      ${r.kan.eksik_testler.length ? `<p class="ipucu">Tahlilinde olmayan, spor yapanlara önerilen testler: ${r.kan.eksik_testler.join(", ")}.</p>` : ""}
      <p class="ipucu">${kacis(r.kan.ipucu)}</p>`;
  } else {
    kanHtml = `<p>Kan değeri girmedin. Bir sonraki kontrolünde şu testleri istemeni öneririz:</p>
      <p class="ipucu">${r.kan.onerilen_panel.join(", ")}.</p>`;
  }

  const gunler = r.program.gunler;
  const gunSekme = gunler.map((g, i) =>
    `<button type="button" class="gun-sekme" role="tab" aria-selected="${i === 0}" data-gun="${i}">${kacis(g.gun)}</button>`).join("");

  $("#rapor").classList.remove("bos");
  $("#rapor").innerHTML = `
    <section class="blok">
      <h2>Seviyen</h2>
      <div class="seviye-sonuc"><span class="seviye-ad" style="color:${SEVIYE_RENK[seviyeAd]}">${seviyeAd.slice(2)}</span>
        <span class="seviye-not">${tavanNotu}</span></div>
      ${barbell(s.olasiliklar, seviyeAd)}
      <p class="ipucu">${Object.entries(s.olasiliklar).map(([k, v]) => `${k.slice(2)} %${(v * 100).toFixed(1)}`).join(", ")}. Plaka ne kadar büyükse o seviyenin olasılığı o kadar yüksek.</p>
    </section>
    <section class="blok">
      <h2>Kan değerlerin</h2>${kanHtml}
    </section>
    <section class="blok">
      <h2>Yağ oranın: %${r.yag.oran} <small class="seviye-not">${kacis(r.yag.kategori)}</small></h2>
      ${olcek(p.cinsiyet, r.yag.oran)}
      <p class="ipucu">Kaynak: ${kacis(r.yag.kaynak)}. Daha kesin sonuç için DEXA taraması en doğru yöntem.</p>
    </section>
    <section class="blok">
      <h2>Haftalık programın</h2>
      <p class="seviye-not">${kacis(r.program.hedef)}, haftada ${r.program.gun_sayisi} gün${r.program.zayif_bolgeler.length ? `. Öncelikli bölgeler sarı noktayla işaretli: ${r.program.zayif_bolgeler.join(", ")}` : ""}.</p>
      <div class="gun-sekmeleri" role="tablist">${gunSekme}</div>
      <div id="gun-icerik"></div>
      <ul class="notlar"><li>${kacis(r.program.kardiyo)}</li>${r.program.notlar.map(n => `<li>${kacis(n)}</li>`).join("")}</ul>
    </section>
    <section class="blok">
      <div class="katki">
        <h2>Modeli birlikte geliştirelim</h2>
        <p>Bench, squat veya deadlift ağırlıklarını girersen seviyeni kuvvetine göre ölçeriz. İzin verirsen ölçümlerin modelin bir sonraki eğitiminde kullanılır.</p>
        <div class="izgara" id="kaldirislar">
          ${["bench", "squat", "deadlift"].map(h => `
            <label>${h[0].toUpperCase() + h.slice(1)} (kg)<input type="number" min="0" step="2.5" data-kald="${h}_kg"></label>
            <label>Tekrar<input type="number" min="1" max="10" value="1" data-kald="${h}_tekrar"></label>`).join("")}
        </div>
        <div class="secim" style="margin-top:14px;flex-direction:column">
          <label><input type="checkbox" id="riza-egitim"> Ölçümlerimin model eğitiminde kullanılmasına izin veriyorum.</label>
          <label><input type="checkbox" id="riza-saglik"> Yüklediğim tahlil PDF'inin şifreli olarak saklanmasına açık rıza veriyorum.</label>
        </div>
        <button type="button" class="ikincil-buton" id="kaydet">Ölçümlerimi kaydet</button>
        <p id="kaydet-sonuc" role="status"></p>
      </div>
    </section>`;

  const gunGoster = i => {
    $$(".gun-sekme").forEach(b => b.setAttribute("aria-selected", b.dataset.gun == i));
    $("#gun-icerik").innerHTML = `<table class="hareketler"><tbody>${gunler[i].hareketler.map(h => `
      <tr class="${h["Bölge"].includes("⭐") ? "oncelik" : ""}"><td>${kacis(h.Hareket)}</td>
      <td class="not">${kacis(h["Bölge"].replace(" ⭐", ""))}</td>
      <td class="set">${h.Set} × ${kacis(h.Tekrar)}</td><td class="not">${kacis(h.Dinlenme)} dinlen</td></tr>`).join("")}</tbody></table>`;
  };
  $(".gun-sekmeleri").addEventListener("click", e => { const b = e.target.closest(".gun-sekme"); if (b) gunGoster(b.dataset.gun); });
  gunGoster(0);
  $("#kaydet").addEventListener("click", kaydet);
}

/* ------------------------------------------------ canlı veriye katkı */
async function kaydet() {
  const sonuc = $("#kaydet-sonuc");
  const rizaEgitim = $("#riza-egitim").checked, rizaSaglik = $("#riza-saglik").checked;
  try {
    let kid = null;
    try { kid = localStorage.getItem("atafit_kid"); } catch {}
    if (!kid) {
      const r = await api("/kullanicilar", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ riza_egitim: rizaEgitim, riza_saglik: rizaSaglik }) });
      kid = (await r.json()).kullanici_id;
      try { localStorage.setItem("atafit_kid", kid); } catch {}
    } else {
      await api(`/kullanicilar/${kid}/riza`, { method: "PATCH", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ riza_egitim: rizaEgitim, riza_saglik: rizaSaglik }) });
    }
    const olcum = { ...sonProfil };
    delete olcum.kan; delete olcum.hedef; delete olcum.zayif_bolgeler;
    if (olcum.yag_orani == null) olcum.yag_orani = null;
    $$("[data-kald]").forEach(i => { if (i.value !== "") olcum[i.dataset.kald] = Number(i.value); });
    const r = await api(`/kullanicilar/${kid}/olcumler`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(olcum) });
    const j = await r.json();
    if (!r.ok) throw new Error(Array.isArray(j.detail) ? j.detail.map(d => d.msg).join(", ") : j.detail);

    const pdf = $("#pdf").files[0];
    if (pdf && rizaSaglik) {
      const veri = new FormData(); veri.append("dosya", pdf);
      await api(`/kan/oku?kullanici_id=${kid}`, { method: "POST", body: veri });
    }
    const ad = { 1: "Başlangıç", 2: "Orta", 3: "İleri" }[j.objektif_seviye];
    sonuc.className = "basari";
    sonuc.textContent = j.objektif_seviye
      ? `Kaydedildi. Kuvvetine göre seviyen: ${ad}.${rizaEgitim ? " Bu ölçüm bir sonraki eğitimde kullanılacak." : ""}`
      : "Kaydedildi. Kuvvete göre seviye için en az bir kaldırış ağırlığı gir.";
  } catch (err) {
    sonuc.className = "hata"; sonuc.textContent = `Kaydedilemedi: ${err.message}`;
  }
}

/* ------------------------------------------------ model sayfası */
async function modelYukle() {
  const kutu = $("#model-icerik");
  try {
    const j = await (await api("/model")).json();
    const y = j.yayinda;
    if (!y) { kutu.innerHTML = `<p>Henüz yayında model yok. Sunucuda <b>python -m atafit.egitim</b> komutunu çalıştır.</p>`; return; }
    const m = y.metrikler, cm = m.karisiklik_matrisi, ad = ["Başlangıç", "Orta", "İleri"];
    const enBuyuk = Math.max(...cm.flat());
    const matris = `<table class="matris"><tr><th></th>${ad.map(a => `<th>${a}</th>`).join("")}</tr>
      ${cm.map((satir, i) => `<tr><th>${ad[i]}</th>${satir.map((v, k) => {
        const a = 0.12 + 0.88 * v / enBuyuk;
        const renk = i === k ? `rgba(46,158,91,${a})` : v ? `rgba(215,38,61,${a})` : "#F2F3F0";
        return `<td style="background:${renk};color:${a > .55 ? "#fff" : "inherit"}">${v}</td>`;
      }).join("")}</tr>`).join("")}</table>
      <p class="ipucu">Satır gerçek seviye, sütun modelin tahmini. Köşegen doğru tahminler.</p>`;
    kutu.innerHTML = `
      <div class="kart"><h2>Yayındaki model: ${y.surum}</h2>
        <p class="ipucu">${y.tur === "canli" ? "Kullanıcı verisiyle eğitildi" : "Kaggle Gym Members veri setiyle eğitildi"}, ${y.eda.ornek_sayisi} kişi, ${new Date(y.tarih).toLocaleString("tr-TR")}.</p>
        <div class="metrikler">
          <div class="metrik"><b>${m.macro_f1.toFixed(2)}</b><span>Macro F1 (baseline ${m.baseline_macro_f1.toFixed(2)})</span></div>
          <div class="metrik"><b>%${(m.accuracy * 100).toFixed(0)}</b><span>Doğruluk</span></div>
          <div class="metrik"><b>${m.roc_auc_ovr.toFixed(2)}</b><span>ROC-AUC</span></div>
          <div class="metrik"><b>${m.cv5_macro_f1_ort.toFixed(2)}</b><span>5 katlı CV (± ${m.cv5_macro_f1_std.toFixed(3)})</span></div>
        </div></div>
      <div class="kart"><h2>Karışıklık matrisi</h2>${matris}</div>
      <div class="kart"><h2>Yorum</h2><ul class="notlar">${y.yorum.map(t => `<li>${kacis(t)}</li>`).join("")}</ul></div>
      <div class="kart"><h2>Sürüm geçmişi</h2><table class="surumler"><tr><th>Sürüm</th><th>Veri</th><th>Macro F1</th><th></th></tr>
        ${j.surum_gecmisi.slice().reverse().map(s => `<tr><td>${s.surum}</td><td>${s.tur === "canli" ? "Kullanıcı" : "Kaggle"}</td>
          <td>${s.macro_f1.toFixed(3)}</td><td>${s.surum === y.surum ? '<span class="etiket">Yayında</span>' : ""}</td></tr>`).join("")}</table></div>`;
  } catch (err) {
    kutu.innerHTML = `<p class="hata">Model bilgisi alınamadı: ${kacis(err.message)}</p>`;
  }
}

/* ------------------------------------------------ ücretsiz sunucu uyandırma */
async function sunucuyuUyandir() {
  const durum = $("#sunucu-durum");
  const zaman = setTimeout(() => { durum.hidden = false; }, 1500);
  try { await api("/saglik"); durum.hidden = true; }
  catch { durum.hidden = false; durum.textContent = "Sunucuya ulaşılamadı. Biraz sonra sayfayı yenile."; }
  finally { clearTimeout(zaman); }
}

yagModu();
sunucuyuUyandir();
