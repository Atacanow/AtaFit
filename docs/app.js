"use strict";

const $ = (s, k = document) => k.querySelector(s);
const $$ = (s, k = document) => [...k.querySelectorAll(s)];
const form = $("#form");
const BOLGELER = ["göğüs", "sırt", "omuz", "kol", "bacak", "kalça", "karın", "baldır"];
const SEVIYE_RENK = { "1-Başlangıç": "var(--yesil)", "2-Orta": "var(--sari)", "3-İleri": "var(--kirmizi)" };
// Her adım bara bir plaka takar: 25, 20, 15, 10, 5 ve 2,5 kg
const PLAKALAR = [
  { renk: "var(--kirmizi)", h: 92, w: 18 }, { renk: "var(--mavi)", h: 88, w: 17 }, { renk: "var(--sari)", h: 80, w: 15 },
  { renk: "var(--yesil)", h: 72, w: 14 }, { renk: "#F7F7F4", h: 56, w: 12, kenar: true }, { renk: "var(--kirmizi)", h: 40, w: 10 },
];
const ADIM_SAYISI = 6;
let adim = 1, sonProfil = null;

// Sunucu adresi: config.js'ten gelir. Boşsa sayfa ile aynı sunucu kullanılır (yerel çalışma).
const API = (window.ATAFIT_API || "").replace(/\/$/, "");
const api = (yol, ayar) => fetch(API + yol, ayar);
// Sunucuya ulaşılamazsa (ör. GitHub Pages'te sunucu uyurken) rapor tarayıcıda, aynı modelle üretilir.
let sunucuVar = false, yerel = null;
const yerelHazir = fetch("veri/atafit.json").then(r => r.json())
  .then(paket => { yerel = AtaFitYerel.motor(paket); return yerel; })
  .catch(() => null);
const kacis = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const hareketAz = matchMedia("(prefers-reduced-motion: reduce)").matches;

/* ------------------------------------------------ sayfa sekmeleri */
$$(".sekme").forEach(b => b.addEventListener("click", () => {
  $$(".sekme").forEach(x => x.classList.toggle("aktif", x === b));
  $$(".sayfa").forEach(s => s.classList.toggle("gizli", s.id !== b.dataset.sayfa));
  if (b.dataset.sayfa === "model") modelYukle();
  if (b.dataset.sayfa === "bilim") bilimYukle();
}));

/* ------------------------------------------------ sihirbaz */
$("#basla").addEventListener("click", () => {
  $("#karsilama").classList.add("gizli");
  $("#sihirbaz").classList.remove("gizli");
  adimGoster(1, "ileri");
});

function plakalariCiz(kac) {
  const g = $("#plakalar"), mevcut = g.children.length / 2;
  if (kac < mevcut) { while (g.children.length > kac * 2) g.lastChild.remove(); return; }
  for (let i = mevcut; i < kac; i++) {
    let sag = 452, sol = 148;
    for (let k = 0; k < i; k++) { sag += PLAKALAR[k].w + 3; sol -= PLAKALAR[k].w + 3; }
    const p = PLAKALAR[i], y = 60 - p.h / 2, kenar = p.kenar ? 'stroke="#AEB4BB" stroke-width="1.5"' : "";
    g.insertAdjacentHTML("beforeend",
      `<rect class="plaka" x="${sag}" y="${y}" width="${p.w}" height="${p.h}" rx="3" fill="${p.renk}" ${kenar}/>` +
      `<rect class="plaka sol-taraf" x="${sol - p.w}" y="${y}" width="${p.w}" height="${p.h}" rx="3" fill="${p.renk}" ${kenar}/>`);
  }
}

function adimGoster(n, yon) {
  adim = n;
  $$(".adim").forEach(f => {
    const aktif = Number(f.dataset.adim) === n;
    f.classList.toggle("gizli", !aktif);
    f.classList.remove("giris-ileri", "giris-geri");
    if (aktif) { void f.offsetWidth; f.classList.add(yon === "geri" ? "giris-geri" : "giris-ileri"); }
  });
  $("#adim-no").textContent = n;
  plakalariCiz(n - 1);
  $("#geri").style.visibility = n === 1 ? "hidden" : "visible";
  $("#atla").classList.toggle("gizli", n !== 4);
  $("#ileri").textContent = n === ADIM_SAYISI ? "Raporumu hazırla" : "Devam";
  $("#form-hata").textContent = "";
  const ilk = $(`.adim[data-adim="${n}"] input:not([type=radio]):not([type=file])`);
  if (ilk && !matchMedia("(max-width: 520px)").matches) ilk.focus({ preventScroll: true });
  window.scrollTo({ top: 0, behavior: hareketAz ? "auto" : "smooth" });
}

function adimKontrol(n) {
  const kutu = $(`.adim[data-adim="${n}"]`);
  let ilk = null;
  $$("input[required]", kutu).forEach(i => {
    const bozuk = !i.checkValidity() || i.value === "";
    i.setAttribute("aria-invalid", bozuk);
    if (bozuk && !ilk) ilk = i;
  });
  if (n === 3) {
    const zorunlu = form.yag_mod.value === "biliyorum" ? ["yag_orani"]
      : ["boyun_cm", "bel_cm", ...(form.cinsiyet.value === "Kadın" ? ["kalca_cm"] : [])];
    zorunlu.forEach(ad => {
      const bozuk = !form[ad].value || !form[ad].checkValidity();
      form[ad].setAttribute("aria-invalid", bozuk);
      if (bozuk && !ilk) ilk = form[ad];
    });
  }
  if (ilk) {
    const ad = ilk.closest("label").firstChild.textContent.trim();
    $("#form-hata").textContent = `${ad} alanını kontrol et.`;
    ilk.focus();
    return false;
  }
  return true;
}

$("#geri").addEventListener("click", () => adim > 1 && adimGoster(adim - 1, "geri"));
$("#atla").addEventListener("click", () => {
  $$("[data-kan]").forEach(i => { i.value = ""; });
  adimGoster(adim + 1, "ileri");
});
form.addEventListener("submit", e => {
  e.preventDefault();
  if (!adimKontrol(adim)) return;
  if (adim < ADIM_SAYISI) adimGoster(adim + 1, "ileri");
  else raporIste();
});
form.addEventListener("input", e => e.target.removeAttribute("aria-invalid"));

/* ------------------------------------------------ yağ oranı modu */
function yagModu() {
  const mod = form.yag_mod.value;
  $(".yag-biliyorum").classList.toggle("gizli", mod !== "biliyorum");
  $(".yag-olcu").classList.toggle("gizli", mod !== "olcu");
  $(".kalca").classList.toggle("gizli", form.cinsiyet.value !== "Kadın");
}
$$("input[name=yag_mod], input[name=cinsiyet]").forEach(r => r.addEventListener("change", yagModu));

/* ------------------------------------------------ kan değerleri */
yerelHazir.then(m => m ? m.testler() : api("/kan/testler").then(r => r.json())).then(testler => {
  $("#kan-alanlar").innerHTML = testler.map(t =>
    `<label>${kacis(t.ad)} <span>${kacis(t.birim)}</span><input type="number" step="any" min="0" data-kan="${t.anahtar}"></label>`).join("");
}).catch(() => {});

$("#pdf").addEventListener("change", async e => {
  const dosya = e.target.files[0];
  if (!dosya) return;
  const durum = $("#pdf-durum");
  durum.textContent = "PDF okunuyor…";
  const veri = new FormData(); veri.append("dosya", dosya);
  try {
    let j;
    if (sunucuVar) {
      const r = await api("/kan/oku", { method: "POST", body: veri });
      j = await r.json();
      if (!r.ok) throw new Error(j.detail || "PDF okunamadı");
    } else {
      const m = await yerelHazir;
      if (!m) throw new Error("PDF okunamadı");
      j = { degerler: m.kanMetnindenOku(await AtaFitYerel.pdfMetni(dosya)) };
    }
    for (const [k, v] of Object.entries(j.degerler)) {
      const alan = $(`[data-kan="${k}"]`);
      if (alan) alan.value = v.deger;
    }
    const adet = Object.keys(j.degerler).length;
    $("#kan-detay").open = true;
    durum.textContent = adet ? `${dosya.name}: ${adet} değer okundu. Aşağıdan kontrol et.`
      : "Bu PDF'te tanıdığımız bir test bulunamadı. Değerleri elle girebilirsin.";
  } catch (err) {
    durum.textContent = `${err.message}. Değerleri elle girebilirsin.`;
    $("#kan-detay").open = true;
  }
});

/* ------------------------------------------------ fotoğraflar ve bölgeler */
$("#foto").addEventListener("change", e => {
  const kutu = $("#foto-onizleme"); kutu.innerHTML = "";
  [...e.target.files].slice(0, 3).forEach((f, i) => {
    const img = document.createElement("img");
    img.src = URL.createObjectURL(f); img.alt = `Yüklediğin fotoğraf ${i + 1}`;
    img.style.animationDelay = `${i * 0.08}s`;
    kutu.append(img);
  });
});
$("#bolgeler").innerHTML = BOLGELER.map(b =>
  `<button type="button" class="bolge" aria-pressed="false" data-bolge="${b}">${b[0].toLocaleUpperCase("tr")}${b.slice(1)}</button>`).join("");
$("#bolgeler").addEventListener("click", e => {
  const b = e.target.closest(".bolge");
  if (b) b.setAttribute("aria-pressed", b.getAttribute("aria-pressed") !== "true");
});

/* ------------------------------------------------ rapor isteği */
const sayi = ad => { const v = form[ad].value.trim(); return v === "" ? null : Number(v); };

function profilTopla() {
  const p = {
    yas: sayi("yas"), cinsiyet: form.cinsiyet.value, kilo: sayi("kilo"), boy_cm: sayi("boy_cm"),
    dinlenik_nabiz: sayi("dinlenik_nabiz"), haftalik_gun: Number(form.haftalik_gun.value),
    dinlenme_sn: Number(form.dinlenme_sn.value), su: sayi("su"), spor_yili: sayi("spor_yili"),
    hedef: form.hedef.value, zayif_bolgeler: $$(".bolge[aria-pressed=true]").map(b => b.dataset.bolge),
  };
  if (form.yag_mod.value === "biliyorum") p.yag_orani = sayi("yag_orani");
  else { p.boyun_cm = sayi("boyun_cm"); p.bel_cm = sayi("bel_cm"); p.kalca_cm = sayi("kalca_cm"); }
  const kan = {};
  $$("[data-kan]").forEach(i => { if (i.value !== "") kan[i.dataset.kan] = Number(i.value); });
  if (Object.keys(kan).length) p.kan = kan;
  return p;
}

async function raporIste() {
  const buton = $("#ileri");
  buton.disabled = true; buton.textContent = "Hazırlanıyor…";
  try {
    const p = profilTopla();
    let j = null;
    if (sunucuVar) {
      try {
        const r = await api("/yardim-et", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(p) });
        const yanit = await r.json();
        if (r.status === 422) throw new Error(yanit.detail.map(d => d.msg).join(", "));
        if (r.ok) j = yanit;
      } catch (err) {
        if (!(err instanceof TypeError)) throw err;   // ağ hatası: tarayıcı motoruna geç
        sunucuVar = false;
      }
    }
    if (!j) {
      const m = await yerelHazir;
      if (!m) throw new Error("Model dosyası yüklenemedi. Sayfayı yenile.");
      j = m.yardimEt(p);
    }
    sonProfil = p;
    plakalariCiz(ADIM_SAYISI);
    setTimeout(() => raporCiz(j, p), hareketAz ? 0 : 450);
  } catch (err) {
    $("#form-hata").textContent = `Rapor hazırlanamadı: ${err.message}`;
  } finally {
    buton.disabled = false; buton.textContent = "Raporumu hazırla";
  }
}

/* ------------------------------------------------ rapor çizimi */
function kaldirmaBari(olas, secilen) {
  // Plaka boyu modelin o seviyeye verdiği olasılığı gösterir; içten dışa ileri → orta → başlangıç
  const sira = ["3-İleri", "2-Orta", "1-Başlangıç"];
  let sag = 452, sol = 188, plakalar = "";
  sira.forEach((ad, i) => {
    const h = Math.max(16, 170 * (olas[ad] ?? 0)), w = 26, y = 100 - h / 2;
    const kenar = ad === secilen ? 'stroke="#fff" stroke-width="3"' : "";
    const gecikme = `style="animation-delay:${0.2 + i * 0.15}s"`;
    plakalar += `<rect class="plaka" x="${sag}" y="${y}" width="${w}" height="${h}" rx="4" fill="${SEVIYE_RENK[ad]}" ${kenar} ${gecikme}/>`;
    plakalar += `<rect class="plaka sol-taraf" x="${sol - w}" y="${y}" width="${w}" height="${h}" rx="4" fill="${SEVIYE_RENK[ad]}" ${kenar} ${gecikme}/>`;
    sag += w + 4; sol -= w + 4;
  });
  return `<svg class="kaldir" viewBox="0 0 640 200" role="img" aria-label="Seviye olasılıkları"><g class="kaldir-grup">
    <rect class="bar" x="10" y="95" width="620" height="10" rx="4"/>
    <rect class="kol" x="196" y="88" width="248" height="24" rx="5"/>
    ${plakalar}</g></svg>`;
}

function olcek(cins, yag) {
  const erkek = cins === "Erkek";
  const [alt, ust] = erkek ? [3, 40] : [8, 48];
  const sinir = erkek ? [5, 13, 17, 24] : [13, 20, 24, 31];
  const yuzde = v => `${((Math.min(Math.max(v, alt), ust) - alt) / (ust - alt)) * 100}%`;
  const stil = sinir.map((s, i) => `--b${i + 1}:${yuzde(s)}`).join(";");
  const noktalar = [alt, ...sinir, ust], adlar = ["Esansiyel", "Atletik", "Fitness", "Ortalama", "Yüksek"];
  return `<div class="olcek" style="${stil}" role="img" aria-label="Yağ oranı %${yag}"><i style="left:${yuzde(yag)}"></i></div>
    <div class="olcek-etiket">${adlar.map((a, i) => `<span style="left:${yuzde((noktalar[i] + noktalar[i + 1]) / 2)}">${a}</span>`).join("")}</div>`;
}

function kanBolumu(k) {
  if (!k.sonuclar) {
    return `<p>Kan değeri girmedin. Bir sonraki kontrolünde şu testleri iste:</p><p class="ipucu">${k.onerilen_panel.join(", ")}.</p>`;
  }
  const satir = k.sonuclar.map(s => {
    const tur = s.Durum.includes("Düşük") ? "dusuk" : s.Durum.includes("Yüksek") ? "yuksek" : "normal";
    return `<tr><td>${kacis(s.Test)}</td><td>${kacis(s["Değer"])}</td><td>${kacis(s.Referans)}</td>
      <td class="durum ${tur}">${kacis(s.Durum)}</td><td class="not not-sutun">${kacis(s.Not)}</td></tr>`;
  }).join("");
  const branslar = Object.entries(k.gidilecek_branslar).map(([b, t]) => `<li><b>${kacis(b)}</b>: ${t.map(kacis).join(", ")}</li>`).join("");
  return `<table class="kan-tablo"><thead><tr><th>Test</th><th>Sonuç</th><th>Referans</th><th>Durum</th><th class="not-sutun">Not</th></tr></thead>
    <tbody>${satir}</tbody></table>
    ${branslar ? `<h3>Gitmen önerilen bölümler</h3><ul class="branslar">${branslar}</ul>` : `<p class="basari">Bütün değerlerin referans aralığında.</p>`}
    ${k.eksik_testler.length ? `<p class="ipucu">Tahlilinde olmayan, spor yapanlara önerilen testler: ${k.eksik_testler.join(", ")}.</p>` : ""}
    <p class="ipucu">${kacis(k.ipucu)}</p>`;
}

/* ------------------------------------------------ kanıt katmanı */
// Kaynak bilgisi tarayıcı paketinden gelir (sunucu raporu da aynı kimlikleri kullanır)
const kaynakBul = id => (yerel ? yerel.kaynaklar() : []).find(k => k.id === id);
const kisaYazar = k => k.yazar.split(/[,(]/)[0].replace(" ve ark.", "").trim();
const atif = ids => ids.map(id => {
  const k = kaynakBul(id);
  return k ? `<a class="atif" href="${kacis(k.url)}" target="_blank" rel="noopener" title="${kacis(k.baslik)}">${kacis(kisaYazar(k))} ${k.yil}</a>` : "";
}).join(" ");

const HACIM_TAVAN = 30;
function hacimBolumu(b) {
  const yuzde = v => `${Math.min(v, HACIM_TAVAN) / HACIM_TAVAN * 100}%`;
  const satirlar = b.hacim.filter(h => h.set > 0).map((h, i) => `
    <div class="hacim-satir ${h.durum}">
      <span class="hacim-ad">${kacis(h.bolge)}</span>
      <span class="hacim-iz" role="img" aria-label="${kacis(h.bolge)}: haftada ${h.set} set">
        <i class="hacim-bant" style="left:${yuzde(10)};width:calc(${yuzde(20)} - ${yuzde(10)})"></i>
        <i class="hacim-dolgu" style="width:${yuzde(h.set)};animation-delay:${(i * 0.05).toFixed(2)}s"></i>
      </span>
      <span class="hacim-sayi"><b>${h.set}</b> set, ${h.siklik} gün</span>
    </div>`).join("");
  const dusuk = b.hacim.filter(h => h.durum === "dusuk" && h.set > 0);
  return `<h2>Kas başına haftalık set</h2>
    <p class="kucuk">Gri bant araştırmalardaki 10-20 set aralığı. Program senin 2 setlik çalışma tarzınla yazıldı; aşağıdaki çizelge onu literatürle karşılaştırır.</p>
    <div class="hacim">${satirlar}</div>
    ${dusuk.length ? `<p class="ipucu">Bandın altında kalanlar: ${dusuk.map(h => `${kacis(h.bolge)} (${h.set})`).join(", ")}. Bu bölgeleri büyütmek istiyorsan ilgili harekete set ekle ya da haftada bir gün daha çalış.</p>` : ""}
    <p class="kaynaklar-satir">Kaynak: ${atif(b.hacim_kaynak)}</p>`;
}

function beslenmeBolumu(n) {
  const aralik = ([a, b]) => `${a}–${b}`;
  return `<h2>Beslenme hedefin</h2>
    <div class="kalori"><b>${aralik(n.kalori)}</b><span>kcal / gün</span></div>
    <p class="kucuk">${kacis(n.degisim)}. Tahmini idame: ${n.idame} kcal.</p>
    <div class="makrolar">
      <div class="makro"><b>${aralik(n.protein_g)} g</b><span>Protein</span><small>${kacis(n.protein_kural)}</small></div>
      <div class="makro"><b>${aralik(n.yag_g)} g</b><span>Yağ</span><small>Kalorinin %15-30'u</small></div>
      <div class="makro"><b>${aralik(n.karbonhidrat_g)} g</b><span>Karbonhidrat</span><small>Kalan kalori</small></div>
    </div>
    <p class="ipucu">${kacis(n.ogun)}. ${kacis(n.not)}</p>
    <p class="kaynaklar-satir">Kaynak: ${atif(n.kaynak)}</p>`;
}

function kanitBolumu(liste) {
  return `<h2>Araştırmalar ne diyor</h2>
    <ul class="kanitlar">${liste.map(k => `<li><span>${kacis(k.metin)}</span> ${atif(k.kaynak)}</li>`).join("")}</ul>`;
}

function yazdirmaProgrami(gunler) {
  return `<div class="yazdir-gunler">${gunler.map(g => `<div class="yazdir-gun"><h3>${kacis(g.gun)} <small>${g.toplam_set ? `${g.toplam_set} set` : ""}</small></h3>
    <table class="hareketler"><tbody>${g.hareketler.map(h => `<tr><td>${kacis(h.Hareket)}</td><td>${kacis(h["Bölge"].replace(" ⭐", ""))}</td>
      <td>${h["Bölge"] === "kardiyo" ? kacis(h.Tekrar) : `${h.Set} × ${kacis(h.Tekrar)}`}</td><td>${h.Dinlenme === "–" ? "" : kacis(h.Dinlenme)}</td></tr>`).join("")}</tbody></table></div>`).join("")}</div>`;
}

function raporCiz(r, p) {
  const s = r.seviye;
  const seviyeAd = Object.keys(s.olasiliklar).find(k => k.startsWith(String(s.seviye)));
  const modelAd = Object.keys(s.olasiliklar).find(k => k.startsWith(String(s.model_seviye)));
  const seviyeNotu = s.model_seviye > s.seviye
    ? `Model ${modelAd.slice(2)} dedi; ${p.spor_yili} yıllık deneyimin için programı bir kademe hafif tutuyoruz.`
    : `Lojistik regresyon modeli (${s.model_surumu}) vücut ve antrenman bilgilerinden hesapladı.`;
  const gunler = r.program.gunler, d = r.program.dinlenme;
  let gecikme = 0;
  const sira = () => `style="animation-delay:${(gecikme += 0.12).toFixed(2)}s"`;

  $("#sihirbaz").classList.add("gizli");
  const kutu = $("#rapor");
  kutu.classList.remove("gizli");
  kutu.innerHTML = `
    <section class="rapor-bas">
      <div>
        <p class="ust-yazi">Seviyen</p>
        <div class="seviye-ad" style="color:${SEVIYE_RENK[seviyeAd]}">${seviyeAd.slice(2)}</div>
        <p>${seviyeNotu}</p>
        <div class="olasilik">${Object.entries(s.olasiliklar).map(([k, v]) =>
          `<span><i style="background:${SEVIYE_RENK[k]}"></i>${k.slice(2)} <b>%${(v * 100).toFixed(0)}</b></span>`).join("")}</div>
      </div>
      ${kaldirmaBari(s.olasiliklar, seviyeAd)}
    </section>
    <div class="rapor-izgara">
      <section class="blok ${r.kan.sonuclar ? "genis" : ""}" ${sira()}><h2>Kan değerlerin</h2>${kanBolumu(r.kan)}</section>
      <section class="blok ${r.kan.sonuclar ? "genis yag-blok" : ""}" ${sira()}>
        <div><h2>Yağ oranın</h2><div class="yag-buyuk">%${r.yag.oran}<small>${kacis(r.yag.kategori)}</small></div></div>
        <div>${olcek(p.cinsiyet, r.yag.oran)}
        <p class="ipucu">Kaynak: ${kacis(r.yag.kaynak)}. En kesin sonuç DEXA taramasıyla alınır.</p></div>
      </section>
      <section class="blok genis" ${sira()}>
        <h2>Haftalık programın</h2>
        <p class="kucuk">${kacis(r.program.hedef)}, haftada ${r.program.gun_sayisi} gün.${r.program.zayif_bolgeler.length ? ` Sarı noktalı hareketler öncelikli bölgelerin için: ${r.program.zayif_bolgeler.join(", ")}.` : ""}</p>
        <div class="dinlenme-kutu"><b>${kacis(d.onerilen)}</b><span>${kacis(d.yorum)}</span></div>
        <div class="gun-sekmeleri" role="tablist">${gunler.map((g, i) =>
          `<button type="button" class="gun-sekme" role="tab" aria-selected="${i === 0}" data-gun="${i}">${kacis(g.gun)}${g.toplam_set ? ` <small>${g.toplam_set} set</small>` : ""}</button>`).join("")}</div>
        <div id="gun-icerik"></div>
        ${yazdirmaProgrami(gunler)}
        <ul class="notlar"><li>${kacis(r.program.kardiyo)}</li>${r.program.notlar.slice(1).map(n => `<li>${kacis(n)}</li>`).join("")}</ul>
        <button type="button" class="ikincil-buton yazdir-buton" id="yazdir">Programı yazdır veya PDF kaydet</button>
      </section>
      ${r.bilim ? `
      <section class="blok" ${sira()}>${hacimBolumu(r.bilim)}</section>
      <section class="blok" ${sira()}>${beslenmeBolumu(r.bilim.beslenme)}</section>
      <section class="blok genis" ${sira()}>${kanitBolumu(r.bilim.kanitlar)}</section>` : ""}
      <section class="blok genis katki" ${sira()}>
        <h2>Modeli birlikte geliştirelim</h2>
        <p>Bench, squat veya deadlift ağırlıklarını girersen seviyeni kuvvetine göre de ölçeriz. İzin verirsen ölçümlerin modelin bir sonraki eğitiminde kullanılır.</p>
        <div class="izgara">${["bench", "squat", "deadlift"].map(h => `
          <label>${h[0].toUpperCase() + h.slice(1)} (kg)<input type="number" min="0" step="2.5" data-kald="${h}_kg"></label>
          <label>Tekrar<input type="number" min="1" max="10" value="1" data-kald="${h}_tekrar"></label>`).join("")}</div>
        <div class="rizalar">
          <label><input type="checkbox" id="riza-egitim"> Ölçümlerimin model eğitiminde kullanılmasına izin veriyorum.</label>
          <label><input type="checkbox" id="riza-saglik"> Yüklediğim tahlil PDF'inin şifreli olarak saklanmasına açık rıza veriyorum.</label>
        </div>
        <button type="button" class="ikincil-buton" id="kaydet">Ölçümlerimi kaydet</button>
        <p id="kaydet-sonuc" role="status"></p>
      </section>
    </div>
    <div class="rapor-alt">
      <button type="button" class="ikincil-buton" id="duzenle">Bilgilerimi düzenle</button>
      <button type="button" class="ikincil-buton" id="bastan">Baştan başla</button>
    </div>`;

  const gunGoster = i => {
    $$(".gun-sekme").forEach(b => b.setAttribute("aria-selected", b.dataset.gun == i));
    $("#gun-icerik").innerHTML = `<table class="hareketler"><tbody>${gunler[i].hareketler.map((h, k) => `
      <tr class="${h["Bölge"].includes("⭐") ? "oncelik" : ""}" style="animation-delay:${k * 0.04}s"><td>${kacis(h.Hareket)}</td>
      <td class="not">${kacis(h["Bölge"].replace(" ⭐", ""))}</td>
      <td class="set">${h["Bölge"] === "kardiyo" ? kacis(h.Tekrar) : `${h.Set} × ${kacis(h.Tekrar)}`}</td>
      <td class="not">${h.Dinlenme === "–" ? "" : `${kacis(h.Dinlenme)} dinlen`}</td></tr>`).join("")}</tbody></table>
      <p class="ipucu">Toplam ${gunler[i].toplam_set} çalışma seti. Setler ısınma hariçtir.</p>`;
  };
  $(".gun-sekmeleri").addEventListener("click", e => { const b = e.target.closest(".gun-sekme"); if (b) gunGoster(b.dataset.gun); });
  gunGoster(0);
  $("#kaydet").addEventListener("click", kaydet);
  $("#yazdir").addEventListener("click", () => window.print());
  $("#duzenle").addEventListener("click", () => { kutu.classList.add("gizli"); $("#sihirbaz").classList.remove("gizli"); adimGoster(1, "geri"); });
  $("#bastan").addEventListener("click", () => location.reload());
  window.scrollTo({ top: 0, behavior: hareketAz ? "auto" : "smooth" });
}

/* ------------------------------------------------ canlı veriye katkı */
async function kaydet() {
  const sonuc = $("#kaydet-sonuc");
  if (!sunucuVar && !(await sunucuyuDene())) {
    sonuc.className = "hata";
    sonuc.textContent = "Ölçüm kaydı için sunucuya ulaşılamadı. Raporun tarayıcında hazırlandı; kayıt için biraz sonra tekrar dene.";
    return;
  }
  const rizaEgitim = $("#riza-egitim").checked, rizaSaglik = $("#riza-saglik").checked;
  const json = govde => ({ method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(govde) });
  try {
    let kid = null;
    try { kid = localStorage.getItem("atafit_kid"); } catch {}
    if (kid) {
      const r = await api(`/kullanicilar/${kid}/riza`, { ...json({ riza_egitim: rizaEgitim, riza_saglik: rizaSaglik }), method: "PATCH" });
      if (!r.ok) kid = null;   // sunucu sıfırlandıysa yeni kullanıcı aç
    }
    if (!kid) {
      kid = (await (await api("/kullanicilar", json({ riza_egitim: rizaEgitim, riza_saglik: rizaSaglik }))).json()).kullanici_id;
      try { localStorage.setItem("atafit_kid", kid); } catch {}
    }
    const olcum = { ...sonProfil };
    delete olcum.kan; delete olcum.hedef; delete olcum.zayif_bolgeler;
    $$("[data-kald]").forEach(i => { if (i.value !== "") olcum[i.dataset.kald] = Number(i.value); });
    const r = await api(`/kullanicilar/${kid}/olcumler`, json(olcum));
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
    const j = sunucuVar ? await (await api("/model")).json() : (await yerelHazir).modelDurumu();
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
      <div class="kart" style="animation-delay:.1s"><h2>Karışıklık matrisi</h2>${matris}</div>
      <div class="kart" style="animation-delay:.2s"><h2>Yorum</h2><ul class="notlar">${y.yorum.map(t => `<li>${kacis(t)}</li>`).join("")}</ul></div>
      <div class="kart" style="animation-delay:.3s"><h2>Sürüm geçmişi</h2><table class="surumler"><tr><th>Sürüm</th><th>Veri</th><th>Macro F1</th><th></th></tr>
        ${j.surum_gecmisi.slice().reverse().map(s => `<tr><td>${s.surum}</td><td>${s.tur === "canli" ? "Kullanıcı" : "Kaggle"}</td>
          <td>${s.macro_f1.toFixed(3)}</td><td>${s.surum === y.surum ? '<span class="etiket">Yayında</span>' : ""}</td></tr>`).join("")}</table></div>`;
  } catch (err) {
    kutu.innerHTML = `<p class="hata">Model bilgisi alınamadı: ${kacis(err.message)}</p>`;
  }
}


/* ------------------------------------------------ bilim sayfası */
const BILIM_GRUPLAR = [
  ["Hacim ve sıklık", "Kas başına haftada kaç set ve kaç gün.",
    ["schoenfeld2017_hacim", "baz2022_hacim", "pelland2026", "schoenfeld2016_frekans", "acsm2009"]],
  ["Yük, tükeniş ve dinlenme", "Ne kadar ağır, tükenişe ne kadar yakın, setler arasında ne kadar.",
    ["schoenfeld2017_yuk", "refalo2023", "robinson2024", "singer2024"]],
  ["Beslenme", "Kalori, protein ve kilo değişim hızı.",
    ["morton2018", "issn2017_protein", "helms2014", "iraki2019", "tenhaaf2014", "oneill2023", "frankenfield2005"]],
  ["Toparlanma ve kardiyo", "Deload, uyku ve kardiyonun kas kazanımıyla etkileşimi.",
    ["bell2023", "rogerson2024", "lamon2021", "wilson2012", "schumann2022"]],
  ["Ölçüm ve kan", "Yağ ölçümünün hata payı ve sporcularda demir.",
    ["potter2022", "ais_demir"]],
];
async function bilimYukle() {
  const kutu = $("#bilim-icerik");
  if (kutu.dataset.dolu) return;
  const m = await yerelHazir;
  if (!m) { kutu.innerHTML = `<p class="hata">Kaynak listesi yüklenemedi.</p>`; return; }
  const hepsi = Object.fromEntries(m.kaynaklar().map(k => [k.id, k]));
  kutu.innerHTML = BILIM_GRUPLAR.map(([baslik, alt, ids], gi) => `
    <section class="bilim-grup" style="animation-delay:${(gi * 0.08).toFixed(2)}s">
      <header><h2>${baslik}</h2><p>${alt}</p></header>
      <ol class="kaynak-liste">${ids.map(id => hepsi[id]).filter(Boolean).map(k => `
        <li id="k-${k.id}">
          <h3><a href="${kacis(k.url)}" target="_blank" rel="noopener">${kacis(k.baslik)}</a></h3>
          <p class="kaynak-kunye">${kacis(k.yazar)} (${k.yil}). <i>${kacis(k.dergi)}</i></p>
          <p>${kacis(k.ozet)}</p>
        </li>`).join("")}</ol>
    </section>`).join("");
  kutu.dataset.dolu = "1";
}

/* ------------------------------------------------ sunucu kontrolü */
// Ücretsiz sunucu uyuyorsa ilk istek bir dakika sürebilir; bu sırada site tarayıcı motoruyla çalışır.
async function sunucuyuDene(bekle = 4000) {
  try {
    const r = await api("/saglik", { signal: AbortSignal.timeout(bekle) });
    sunucuVar = r.ok && (await r.json()).durum === "ok";
  } catch { sunucuVar = false; }
  return sunucuVar;
}

yagModu();
sunucuyuDene(60000);
