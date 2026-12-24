"use strict";

const $ = (s, k = document) => k.querySelector(s);
const $$ = (s, k = document) => [...k.querySelectorAll(s)];
const form = $("#form");
const BOLGELER = ["göğüs", "sırt", "omuz", "kol", "bacak", "kalça", "karın", "baldır"];
const SEVIYE_RENK = { "1-Başlangıç": "var(--sv1)", "2-Orta": "var(--sv2)", "3-İleri": "var(--sv3)" };
const ADIMLAR = ["Seni tanıyalım", "Antrenman düzenin", "Yağ oranın", "Kan tahlilin", "Öncelikli bölgeler", "Sınırların", "Hedefin"];
const ADIM_SAYISI = ADIMLAR.length;
let adim = 1, sonProfil = null, sonRapor = null;

// Site sunucusuzdur: rapor, PDF okuma ve takip tarayıcıda, Python'la aynı modelle (docs/veri/atafit.json) çalışır.
let yerel = null, paketHam = null;
// JSON'lar her açılışta sunucuyla doğrulanır: yeni kod eski paketle eşleşmesin
const yerelHazir = fetch("veri/atafit.json", { cache: "no-cache" }).then(r => r.json())
  .then(paket => { paketHam = paket; yerel = AtaFitYerel.motor(paket); return yerel; })
  .catch(() => null);
const kacis = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const hareketAz = matchMedia("(prefers-reduced-motion: reduce)").matches;
const tr = v => String(v).replace(".", ",");
const buyukHarf = s => s ? s[0].toLocaleUpperCase("tr-TR") + s.slice(1) : s;

/* ------------------------------------------------ sayfalar */
const SAYFALAR = ["asistan", "takip", "formlar", "bilim", "dogrulama", "model", "guncellemeler"];
function sayfaGoster(ad, kaydir = true) {
  if (ad === "yontem") ad = "model";            // eski bağlantılar
  if (!SAYFALAR.includes(ad)) ad = "asistan";
  $$(".sekme").forEach(x => {
    const aktif = x.dataset.sayfa === ad;
    x.classList.toggle("aktif", aktif);
    if (aktif) x.setAttribute("aria-current", "page"); else x.removeAttribute("aria-current");
  });
  $$(".sayfa").forEach(s => s.classList.toggle("gizli", s.id !== ad));
  if (ad === "model") modelYukle();
  if (ad === "dogrulama") dogrulamaYukle();
  if (ad === "guncellemeler") guncellemelerYukle();
  if (ad === "bilim") bilimYukle();
  if (ad === "takip") takipCiz();
  if (ad === "formlar") formSayfaCiz();
  const hedef = ad === "asistan" ? location.pathname + location.search : `#${ad}`;
  if (location.hash !== (ad === "asistan" ? "" : `#${ad}`)) history.replaceState(null, "", hedef);
  if (kaydir) window.scrollTo({ top: 0, behavior: "auto" });
}
const sayfaAc = ad => sayfaGoster(ad);
$$(".sekme").forEach(b => b.addEventListener("click", () => sayfaGoster(b.dataset.sayfa)));
document.addEventListener("click", e => {
  const g = e.target.closest("[data-git]");
  if (g) { e.preventDefault(); sayfaGoster(g.dataset.git); }
});
// Yöntem sayfasındaki içindekiler bağlantıları: sayfa açıkken yalnızca kaydır
window.addEventListener("hashchange", () => {
  const ad = location.hash.slice(1);
  if (SAYFALAR.includes(ad) || ad === "yontem") sayfaGoster(ad);
});

/* ------------------------------------------------ sihirbaz */
$("#basla").addEventListener("click", () => {
  $("#karsilama").classList.add("gizli");
  $("#sihirbaz").classList.remove("gizli");
  adimGoster(1, "ileri");
});

// Her adım bara bir plaka takar (IWF renkleri): 25, 20, 15, 10, 5, 2,5 ve 1,25 kg
const PLAKALAR = [
  { renk: "var(--kirmizi)", h: 92, w: 18 }, { renk: "var(--mavi)", h: 88, w: 17 }, { renk: "var(--sari)", h: 80, w: 15 },
  { renk: "var(--yesil)", h: 72, w: 14 }, { renk: "#F7F7F4", h: 56, w: 12, kenar: true }, { renk: "var(--kirmizi)", h: 40, w: 10 },
  { renk: "#C9CDD2", h: 32, w: 8 },
];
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
// n. adımdayken önceki adımların plakaları takılı; rapor hazırlanırken (n > adım sayısı) bar dolar
const ilerlemeCiz = n => plakalariCiz(Math.min(n - 1, PLAKALAR.length));

function adimGoster(n, yon) {
  adim = n;
  $$(".adim").forEach(f => {
    const aktif = Number(f.dataset.adim) === n;
    f.classList.toggle("gizli", !aktif);
    f.classList.remove("giris-ileri", "giris-geri");
    if (aktif) { void f.offsetWidth; f.classList.add(yon === "geri" ? "giris-geri" : "giris-ileri"); }
  });
  $("#adim-no").textContent = n;
  $("#ilerleme-bar").setAttribute("aria-label", `İlerleme: ${ADIMLAR[n - 1]}, adım ${n} / ${ADIM_SAYISI}`);
  ilerlemeCiz(n);
  $("#geri").style.visibility = n === 1 ? "hidden" : "visible";
  $("#atla").classList.toggle("gizli", n !== 4);
  $("#ileri").textContent = n === ADIM_SAYISI ? "Raporumu hazırla" : "Devam";
  $("#form-hata").textContent = "";
  const ilk = $(`.adim[data-adim="${n}"] input:not([type=radio]):not([type=file])`);
  if (ilk && !matchMedia("(max-width: 760px)").matches) ilk.focus({ preventScroll: true });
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
yerelHazir.then(m => m ? m.testler() : []).then(testler => {
  $("#kan-alanlar").innerHTML = testler.map(t =>
    `<label>${kacis(t.ad)} <span>${kacis(t.birim)}</span><input type="number" step="any" min="0" data-kan="${t.anahtar}"></label>`).join("");
}).catch(() => {});

$("#pdf").addEventListener("change", async e => {
  const dosya = e.target.files[0];
  if (!dosya) return;
  const durum = $("#pdf-durum");
  durum.textContent = "PDF okunuyor…";
  try {
    const m = await yerelHazir;
    if (!m) throw new Error("PDF okunamadı");
    const j = { degerler: m.kanMetnindenOku(await AtaFitYerel.pdfMetni(dosya), form.cinsiyet.value) };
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

/* ------------------------------------------------ öncelikli bölgeler */
$("#bolgeler").innerHTML = BOLGELER.map(b =>
  `<button type="button" class="bolge" aria-pressed="false" data-bolge="${b}">${buyukHarf(b)}</button>`).join("");
$("#bolgeler").addEventListener("click", e => {
  const b = e.target.closest(".bolge");
  if (b) b.setAttribute("aria-pressed", b.getAttribute("aria-pressed") !== "true");
});

/* ------------------------------------------------ kişisel sınırlar */
yerelHazir.then(m => {
  if (!m) return;
  const { set_tavanlari, seans_sureleri, seans_set_secenekleri } = m.kisiselSecenekler();
  $("#set-tavani").insertAdjacentHTML("beforeend", set_tavanlari.map(s =>
    `<label><input type="radio" name="set_tavani" value="${s}"><span>${s}</span></label>`).join(""));
  $("#seans-set").insertAdjacentHTML("beforeend", seans_set_secenekleri.map(s =>
    `<label><input type="radio" name="seans_set" value="${s}"><span>${s}</span></label>`).join(""));
  $("#seans-dk").insertAdjacentHTML("afterbegin", seans_sureleri.filter(d => d < 80).map(d =>
    `<label><input type="radio" name="seans_dk" value="${d}"><span>${d} dk</span></label>`).join(""));
  const gruplar = {};
  m.hareketKatalog().forEach(h => { (gruplar[h.bolge] ||= []).push(h); });
  $("#kacinilan").innerHTML = Object.entries(gruplar).map(([bolge, liste]) => `
    <div class="kacinilan-grup"><span>${kacis(buyukHarf(bolge))}</span>
      <div>${liste.map(h => `<span class="hap-kutu"><button type="button" class="hap" aria-pressed="false" data-kacin="${h.anahtar}">${kacis(h.ad)}</button>${m.form(h.ad)
        ? `<button type="button" class="hap-bak" data-form="${kacis(h.ad)}" aria-label="${kacis(h.ad)} nasıl yapılır" title="Nasıl yapılır">?</button>` : ""}</span>`).join("")}</div>
    </div>`).join("");
});
$("#kacinilan").addEventListener("click", e => {
  const b = e.target.closest("[data-kacin]");
  if (!b) return;
  b.setAttribute("aria-pressed", b.getAttribute("aria-pressed") !== "true");
  const n = $$("[data-kacin][aria-pressed=true]").length;
  $("#kacinilan-sayi").textContent = n ? `${n} hareket seçili` : "";
});

/* ------------------------------------------------ yardım baloncukları (?) */
// Formdaki "?" düğmeleri: fareyle üstüne gelince ya da klavyeyle odaklanınca kısa açıklama gösterir; dokununca ya da
// tıklayınca açık kalır, ikinci dokunuş, dışarı tıklama, Esc ya da kaydırma kapatır. Baloncuk ekrandan taşmaz.
const balon = Object.assign(document.createElement("div"), { className: "yardim-balon", id: "yardim-balon", hidden: true });
balon.setAttribute("role", "tooltip");
document.body.append(balon);
let balonSahibi = null, balonSabit = false;
function balonGoster(b, sabit = false) {
  if (balonSahibi && balonSahibi !== b) balonGizle(true);
  balonSahibi = b; balonSabit = sabit;
  balon.textContent = b.dataset.yardim;
  balon.hidden = false;
  balon.classList.remove("acik", "ustte");
  const r = b.getBoundingClientRect(), g = balon.offsetWidth, y = balon.offsetHeight;
  const sol = Math.max(12, Math.min(r.left + r.width / 2 - g / 2, innerWidth - g - 12));
  const ustte = r.bottom + 10 + y > innerHeight && r.top - 10 - y > 0;
  balon.style.left = `${sol}px`;
  balon.style.top = `${ustte ? r.top - 10 - y : r.bottom + 10}px`;
  balon.style.setProperty("--ok", `${Math.max(14, Math.min(r.left + r.width / 2 - sol, g - 14))}px`);
  balon.classList.toggle("ustte", ustte);
  b.setAttribute("aria-describedby", "yardim-balon");
  b.setAttribute("aria-expanded", "true");
  balon.classList.add("acik");          // yukarıdaki ölçüm başlangıç stilini hesaplattı, geçiş yine çalışır
}
function balonGizle(zorla = false) {
  if (!balonSahibi || (balonSabit && !zorla)) return;
  balonSahibi.setAttribute("aria-expanded", "false");
  balonSahibi.removeAttribute("aria-describedby");
  balonSahibi = null; balonSabit = false;
  balon.classList.remove("acik");
  balon.hidden = true;
}
document.addEventListener("pointerover", e => {
  const b = e.target.closest && e.target.closest(".yardim");
  if (b && e.pointerType === "mouse" && !balonSabit) balonGoster(b);
});
document.addEventListener("pointerout", e => {
  const b = e.target.closest && e.target.closest(".yardim");
  if (b && e.pointerType === "mouse" && b === balonSahibi && !b.contains(e.relatedTarget)) balonGizle();
});
document.addEventListener("focusin", e => {
  if (e.target.matches && e.target.matches(".yardim:focus-visible")) balonGoster(e.target);
});
document.addEventListener("focusout", e => { if (e.target === balonSahibi) balonGizle(true); });
document.addEventListener("click", e => {
  const b = e.target.closest(".yardim");
  if (!b) { balonGizle(true); return; }
  e.preventDefault();                                   // özet (details) içindeyken açılıp kapanmasın
  if (b === balonSahibi && balonSabit) balonGizle(true); else balonGoster(b, true);
});
document.addEventListener("keydown", e => { if (e.key === "Escape") balonGizle(true); });
addEventListener("scroll", () => balonGizle(true), { passive: true });
addEventListener("resize", () => balonGizle(true));

/* ------------------------------------------------ rapor isteği */
const sayi = ad => { const v = form[ad].value.trim(); return v === "" ? null : Number(v); };

function profilTopla() {
  const p = {
    yas: sayi("yas"), cinsiyet: form.cinsiyet.value, kilo: sayi("kilo"), boy_cm: sayi("boy_cm"),
    dinlenik_nabiz: sayi("dinlenik_nabiz"), haftalik_gun: Number(form.haftalik_gun.value),
    dinlenme_sn: Number(form.dinlenme_sn.value), su: sayi("su"), spor_yili: sayi("spor_yili"),
    hedef: form.hedef.value, zayif_bolgeler: $$(".bolge[aria-pressed=true]").map(b => b.dataset.bolge),
    kisisel: {
      set_tavani: form.set_tavani.value ? Number(form.set_tavani.value) : null,
      seans_set: form.seans_set.value ? Number(form.seans_set.value) : null,
      seans_dk: form.seans_dk.value ? Number(form.seans_dk.value) : null,
      kacinilan: $$("[data-kacin][aria-pressed=true]").map(b => b.dataset.kacin),
    },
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
    const m = await yerelHazir;
    if (!m) throw new Error("Model dosyası yüklenemedi. Sayfayı yenile.");
    const j = m.yardimEt(p);
    sonProfil = p; sonRapor = j; yzTemizle();
    ilerlemeCiz(ADIM_SAYISI + 1);
    raporCiz(j, p);
  } catch (err) {
    $("#form-hata").textContent = `Rapor hazırlanamadı: ${err.message}`;
  } finally {
    buton.disabled = false; buton.textContent = "Raporumu hazırla";
  }
}

/* ------------------------------------------------ rapor çizimi */
function olasilikBarlari(olas, secilen) {
  return `<div class="olasiliklar" role="img" aria-label="Modelin seviye olasılıkları">${Object.entries(olas).map(([ad, v], i) => `
    <div class="olasilik-satir ${ad === secilen ? "secili" : ""}">
      <span>${kacis(ad.slice(2))}</span>
      <span class="olasilik-iz"><i style="width:${(v * 100).toFixed(1)}%;animation-delay:${(0.15 + i * 0.1).toFixed(2)}s"></i></span>
      <b>%${(v * 100).toFixed(0)}</b>
    </div>`).join("")}</div>`;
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
      <td class="durum ${tur}">${kacis(s.Durum)}</td><td class="not not-sutun">${kacis(s.Not)} ${atif(s.Kaynak || [])}</td></tr>`;
  }).join("");
  const branslar = Object.entries(k.gidilecek_branslar).map(([b, t]) => `<li><b>${kacis(b)}</b>: ${t.map(kacis).join(", ")}</li>`).join("");
  return `<div class="tablo-kaydir"><table class="kan-tablo"><thead><tr><th>Test</th><th>Sonuç</th><th>Referans</th><th>Durum</th><th class="not-sutun">Not</th></tr></thead>
    <tbody>${satir}</tbody></table></div>
    ${branslar ? `<h3>Gitmen önerilen bölümler</h3><ul class="branslar">${branslar}</ul>` : `<p class="basari">Bütün değerlerin referans aralığında.</p>`}
    ${k.eksik_testler.length ? `<p class="ipucu">Tahlilinde olmayan, spor yapanlara önerilen testler: ${k.eksik_testler.join(", ")}.</p>` : ""}
    <p class="ipucu">${kacis(k.ipucu)}</p>${bulguAc("tahlil")}`;
}

/* ------------------------------------------------ kanıt katmanı */
// Kaynak bilgisi tarayıcı paketinden gelir (Python raporu da aynı kimlikleri kullanır)
const kaynakBul = id => (yerel ? yerel.kaynaklar() : []).find(k => k.id === id);
const kisaYazar = k => k.yazar.split(/[,(]/)[0].replace(" ve ark.", "").trim();
const atif = ids => ids.map(id => {
  const k = kaynakBul(id);
  return k ? `<a class="atif" href="${kacis(k.url)}" target="_blank" rel="noopener" title="${kacis(k.baslik)}">${kacis(kisaYazar(k))} ${k.yil}</a>` : "";
}).join(" ");

const HACIM_TAVAN = 26;
function hacimBolumu(b, ipucu = true) {
  const yuzde = v => `${Math.min(v, HACIM_TAVAN) / HACIM_TAVAN * 100}%`;
  const satirlar = b.hacim.map((h, i) => `
    <div class="hacim-satir ${h.durum}">
      <span class="hacim-ad">${kacis(h.kas)}</span>
      <span class="hacim-iz" role="img" aria-label="${kacis(h.kas)}: haftada ${h.set} set, hedef ${h.alt}-${h.ust}">
        <i class="hacim-bant" style="left:${yuzde(h.alt)};width:calc(${yuzde(h.ust)} - ${yuzde(h.alt)})"></i>
        <i class="hacim-dolgu" style="width:${yuzde(h.set)};animation-delay:${(i * 0.05).toFixed(2)}s"></i>
      </span>
      <span class="hacim-sayi"><b>${h.set}</b> set · haftada ${tr(Math.round(h.siklik * 10) / 10)} kez</span>
    </div>`).join("");
  const dusuk = b.hacim.filter(h => h.durum === "dusuk");
  return `<h2>Kas başına haftalık set</h2>
    <p class="kucuk">Doğrudan çalışan set 1, yardımcı olarak çalışan set 0,5 sayılır. Kesik çizgili bant; seviyen, gün sayın ve önceliklerine göre hedef aralık.</p>
    <div class="hacim">${satirlar}</div>
    ${ipucu && dusuk.length ? `<p class="ipucu">Hedefin altında kalanlar: ${dusuk.map(h => `${kacis(h.kas)} (${h.set}/${h.alt})`).join(", ")}. Haftaya bir gün eklersen program bu açığı kapatır.</p>` : ""}
    <p class="kaynaklar-satir">Kaynak: ${atif(b.hacim_kaynak)}</p>${bulguAc("hacim")}`;
}

function denetimBolumu(d) {
  return `<div class="denetim-bas"><div><h2>Program kalite denetimi</h2>
      <p class="kucuk">Programın, araştırmalardan çıkarılan ölçütlerle sınandı. Aynı denetim 900 simüle kullanıcıda da çalıştırıldı.</p></div>
      <b class="denetim-skor ${d.tamam ? "tam" : ""}">${d.gecen}/${d.toplam}</b></div>
    <ul class="denetim">${d.olcutler.map(o => `<li class="${o.gecti ? "gecti" : "kaldi"}">
      <span class="isaret" aria-hidden="true">${o.gecti ? "✓" : "✕"}</span>
      <span><b>${kacis(o.ad)}</b>${o.gecti ? "" : `<small>${kacis(o.detay)}</small>`} ${atif(o.kaynak)}</span></li>`).join("")}</ul>`;
}

function mezoBolumu(haftalar) {
  return `<h3>5 haftalık döngü</h3>
    <ol class="mezo">${haftalar.map(h => `<li class="${h.deload ? "deload" : ""}">
      <span class="mezo-hafta">${h.hafta}. hafta</span><b>${kacis(h.ad)}</b>
      <span class="mezo-rir">${h.deload ? "hafif" : `${h.rir} tekrar kala`}</span>
      <small>${kacis(h.aciklama)}</small></li>`).join("")}</ol>
    <p class="kaynaklar-satir">Kaynak: ${atif(["bell2023", "rogerson2024", "robinson2024"])}</p>`;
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
    <p class="kaynaklar-satir">Kaynak: ${atif(n.kaynak)}</p>${bulguAc("protein")}`;
}

function kanitBolumu(liste) {
  // Bir notun kaynağında sayısal bulgu varsa, makalenin sayıları notun altında açılır
  const bulgular = yerel ? yerel.bulgular() : [], kullanilan = new Set(["hacim", "protein", "tahlil"]);
  return `<h2>Programın arkasındaki araştırmalar</h2>
    <p class="kucuk">Programındaki her kararın dayandığı bulgu ve kaynağı.</p>
    <ul class="kanitlar">${liste.map(k => {
      const b = bulgular.find(x => !kullanilan.has(x.id) && x.kaynak.some(id => k.kaynak.includes(id)));
      if (b) kullanilan.add(b.id);
      return `<li><span>${kacis(k.metin)}</span> ${atif(k.kaynak)}${b ? `
        <details class="kanit-grafik"><summary>Makalenin sayıları</summary>${bulguKart(b, true)}</details>` : ""}</li>`;
    }).join("")}</ul>`;
}

function yazdirmaProgrami(gunler) {
  return `<div class="yazdir-gunler">${gunler.map(g => `<div class="yazdir-gun"><h3>${kacis(g.gun)} <small>${g.toplam_set} set, ~${g.sure_dk} dk</small></h3>
    <table class="hareketler"><tbody>${g.hareketler.map(h => `<tr><td>${kacis(h.Hareket)}</td><td>${kacis(h["Bölge"].replace(" ⭐", ""))}</td>
      <td>${h["Bölge"] === "kardiyo" ? kacis(h.Tekrar) : `${h.Set} × ${kacis(h.Tekrar)}`}</td><td>${h.Dinlenme === "–" ? "" : kacis(h.Dinlenme)}${h["Süperset"] ? ` (${h["Süperset"]})` : ""}</td></tr>`).join("")}</tbody></table></div>`).join("")}</div>`;
}

function raporCiz(r, p) {
  const s = r.seviye;
  const seviyeAd = Object.keys(s.olasiliklar).find(k => k.startsWith(String(s.seviye)));
  const modelAd = Object.keys(s.olasiliklar).find(k => k.startsWith(String(s.model_seviye)));
  const seviyeNotu = s.model_seviye > s.seviye
    ? `Model ${modelAd.slice(2)} dedi; ${p.spor_yili} yıllık deneyimin için programı bir kademe hafif tutuyoruz.`
    : `Lojistik regresyon modeli vücut ve antrenman bilgilerinden hesapladı. Model sürümü: ${s.model_surumu}.`;
  const gunler = r.program.gunler, d = r.program.dinlenme;
  let gecikme = 0;
  const sira = () => `style="animation-delay:${(gecikme += 0.08).toFixed(2)}s"`;

  $("#sihirbaz").classList.add("gizli");
  const kutu = $("#rapor");
  kutu.classList.remove("gizli");
  kutu.innerHTML = `
    <section class="rapor-bas">
      <div>
        <p class="ust-baslik">Tahmini antrenman seviyen</p>
        <div class="seviye-ad">${kacis(seviyeAd.slice(2))}</div>
        <p>${kacis(seviyeNotu)}</p>
      </div>
      ${olasilikBarlari(s.olasiliklar, seviyeAd)}
    </section>
    <div class="rapor-izgara">
      <section class="blok genis" ${sira()}>
        <div class="blok-bas"><h2>Programın: ${kacis(r.program.gunler.map(g => g.gun).join(" · "))}</h2><span class="etiket">${kacis(r.program.hedef)} · haftada ${r.program.gun_sayisi} gün</span></div>
        <p class="kucuk">${r.program.gunler.length === 1 ? "Yeni başlayan programı: her seansta aynı tüm vücut antrenmanı, aralarında en az bir gün dinlen. Orta seviyeye geçince Takip seni İtiş · Çekiş · Bacak'a geçirir." : "Tek bir döngü: üç günü sırayla yap, her seansta sıradaki güne geç."} ${r.program.zayif_bolgeler.length ? `<span class="oncelik-not">Turuncu çizgili hareketler öncelikli bölgelerin için: ${kacis(r.program.zayif_bolgeler.join(", "))}.</span>` : "Bir güne dokunarak o günün hareketlerini gör."}</p>
        <div class="dinlenme-kutu"><b>${kacis(d.onerilen)}</b><span>${kacis(d.yorum)}</span></div>
        ${kisiselOzet(r.program.kisisel)}
        ${yzProgramBolumu()}
        <div class="gun-sekmeleri" role="tablist" aria-label="Antrenman günleri">${gunler.map((g, i) =>
          `<button type="button" class="gun-sekme" role="tab" aria-selected="${i === 0}" data-gun="${i}">${kacis(g.gun)} <small>${g.toplam_set} set · ${g.sure_dk} dk</small></button>`).join("")}</div>
        <div id="gun-icerik"></div>
        ${yazdirmaProgrami(gunler)}
        ${r.program.mezosiklus ? mezoBolumu(r.program.mezosiklus) : ""}
        <h3>Notlar</h3>
        <ul class="notlar"><li>${kacis(r.program.kardiyo)}</li>${r.program.notlar.slice(1).map(n => `<li>${kacis(n)}</li>`).join("")}</ul>
        <div class="program-butonlar">
          <button type="button" class="ana-buton" id="takibe-al">Bu programla takibe başla</button>
          <button type="button" class="ikincil-buton" id="yazdir">PDF olarak kaydet</button>
        </div>
      </section>
      <section class="blok ${r.kan.sonuclar ? "genis yag-blok" : ""}" ${sira()}>
        <div><h2>Yağ oranın</h2><div class="yag-buyuk">%${tr(r.yag.oran)}<small>${kacis(r.yag.kategori)}</small></div></div>
        <div>${olcek(p.cinsiyet, r.yag.oran)}
        <p class="ipucu">Yöntem: ${kacis(r.yag.kaynak)}. En kesin sonuç DEXA taramasıyla alınır.</p></div>
      </section>
      <section class="blok ${r.kan.sonuclar ? "genis" : ""}" ${sira()}><h2>Kan değerlerin</h2>${kanBolumu(r.kan)}</section>
      ${r.bilim ? `
      <section class="blok" ${sira()}>${beslenmeBolumu(r.bilim.beslenme)}</section>
      <section class="blok" ${sira()}>${hacimBolumu(r.bilim)}</section>
      ${r.bilim.denetim ? `<section class="blok genis" ${sira()}>${denetimBolumu(r.bilim.denetim)}</section>` : ""}
      <section class="blok genis" ${sira()}>${kanitBolumu(r.bilim.kanitlar)}</section>` : ""}
    </div>
    <div class="rapor-alt">
      <button type="button" class="ikincil-buton" id="duzenle">Bilgilerimi düzenle</button>
      <button type="button" class="ikincil-buton" id="bastan">Baştan başla</button>
    </div>`;

  const gunGoster = i => {
    $$(".gun-sekme").forEach(b => b.setAttribute("aria-selected", b.dataset.gun == i));
    const ss = gunler[i].hareketler;
    $("#gun-icerik").innerHTML = `<div class="tablo-kaydir"><table class="hareketler"><tbody>${ss.map((h, k) => `
      <tr class="${[h["Bölge"].includes("⭐") ? "oncelik" : "", h["Süperset"] ? "superset" : "",
                   h["Süperset"] && ss[k + 1] && ss[k + 1]["Süperset"] === h["Süperset"] ? "ss-ilk" : ""].join(" ")}" style="animation-delay:${k * 0.03}s"><td>${kacis(h.Hareket)}${h["Süperset"] ? ` <span class="ss-etiket" title="Süperset: iki hareketi dinlenmeden art arda yap">${kacis(h["Süperset"])}</span>` : ""}${h.yz ? ` <span class="yz-rozet" title="Yapay zekâ düzenledi">YZ</span>` : ""}${formDugme(h.Hareket)}</td>
      <td class="not">${kacis(h["Bölge"].replace(" ⭐", ""))}</td>
      <td class="set">${h["Bölge"] === "kardiyo" ? kacis(h.Tekrar) : `${h.Set} × ${kacis(h.Tekrar)}`}</td>
      <td class="not">${h.Dinlenme === "–" ? "" : `${kacis(h.Dinlenme)} dinlen`}</td></tr>`).join("")}</tbody></table></div>
      <p class="ipucu">Toplam ${gunler[i].toplam_set} çalışma seti, ısınmayla yaklaşık ${gunler[i].sure_dk} dakika. ${ss.some(h => h["Süperset"]) ? "Aynı S etiketli iki hareket süperset: arada dinlenme yok, turdan sonra dinlen." : ""}</p>`;
  };
  $(".gun-sekmeleri").addEventListener("click", e => { const b = e.target.closest(".gun-sekme"); if (b) gunGoster(b.dataset.gun); });
  gunGoster(0);
  $("#yazdir").addEventListener("click", () => window.print());
  $("#takibe-al").addEventListener("click", () => { takibeAl(r); takipGun = 0; sayfaAc("takip"); });
  $("#duzenle").addEventListener("click", () => { yzTemizle(); kutu.classList.add("gizli"); $("#sihirbaz").classList.remove("gizli"); adimGoster(1, "geri"); });
  yzProgramBagla(p);
  $("#bastan").addEventListener("click", () => location.reload());
  window.scrollTo({ top: 0, behavior: hareketAz ? "auto" : "smooth" });
}

/* ------------------------------------------------ kişisel sınırlar ve yapay zekâ düzenlemesi */
let katalogAd = {};
yerelHazir.then(m => { if (m) katalogAd = Object.fromEntries(m.hareketKatalog().map(h => [h.anahtar, h.ad])); });

function kisiselOzet(k) {
  if (!k) return "";
  const parca = [];
  if (k.set_tavani) parca.push(`kas başına haftada en fazla ${k.set_tavani} set`);
  if (k.seans_set) parca.push(`seansta en fazla ${k.seans_set} set`);
  if (k.seans_dk) parca.push(`seans ${k.seans_dk} dakikayı geçmiyor`);
  if (k.kacinilan && k.kacinilan.length) parca.push(`${k.kacinilan.length} hareket yerine alternatifi kondu`);
  return parca.length ? `<p class="kisisel-ozet"><b>Senin sınırların:</b> ${kacis(parca.join(" · "))}</p>` : "";
}

// Yapay zekâ önerileri kurallı programın üstüne uygulanır; kullanıcı her an kurallı programa dönebilir.
let yzSonuc = null, kuralRaporu = null, yzMetinSon = "";
function yzTemizle() { yzSonuc = null; kuralRaporu = null; }

const degisiklikYazi = d => {
  const ad = a => kacis(katalogAd[a] || a);
  return { degistir: `${ad(d.hareket)} yerine <b>${ad(d.yeni)}</b>`, set: `${ad(d.hareket)}: <b>${d.set} set</b>`,
           cikar: `${ad(d.hareket)} <b>çıkarıldı</b>`, ekle: `<b>${ad(d.yeni)}</b> eklendi (${d.set} set)` }[d.tur] || "";
};

function yzProgramBolumu() {
  if (!window.AtaFitYZ) return "";
  if (yzSonuc) {
    const { uygulanan, reddedilen, ozet, uyari } = yzSonuc;
    return `<div class="yz-program sonuc">
      <p class="yz-etiket">Yapay zekâ düzenlemesi</p>
      ${ozet ? `<p>${kacis(ozet)}</p>` : ""}
      ${uygulanan.length ? `<ul class="yz-degisiklik">${uygulanan.map(d => `<li><span class="gun-ad">${kacis(d.gun)}</span>
        <span>${degisiklikYazi(d)}<small>${kacis(d.neden || "")} ${atif(d.kaynak)}</small></span></li>`).join("")}</ul>`
        : `<p class="ipucu">Yapay zekâ programda değişiklik gerekmediğini düşündü ya da önerileri sınırlara uymadı.</p>`}
      ${reddedilen.length ? `<details class="yz-red"><summary>Uygulanmayan öneriler (${reddedilen.length})</summary><ul>${reddedilen.map(d =>
        `<li>${degisiklikYazi(d) || kacis(d.tur || "")} <small>${kacis(d.red)}</small></li>`).join("")}</ul></details>` : ""}
      ${uyari ? `<p class="uyari-not">${kacis(uyari)}</p>` : ""}
      <div class="yz-butonlar"><button type="button" class="ikincil-buton" id="yz-geri">Kurallı programa dön</button>
        <button type="button" class="metin-buton" id="yz-yeniden">Yeniden düzenle</button></div>
    </div>`;
  }
  if (!AtaFitYZ.anahtarVar())
    return `<div class="yz-program kapali"><div><b>Yapay zekâyla kişiselleştir</b>
      <p class="ipucu">Kendini anlat (toparlanman, ağrıyan bölgen, sevdiğin hareketler); yapay zekâ bu programı sitedeki kaynaklara dayanarak düzenlesin. Kendi ücretsiz Gemini anahtarınla çalışır.</p></div>
      <button type="button" class="ikincil-buton" id="yz-anahtar-ac">Anahtarı ekle</button></div>`;
  return `<form class="yz-program" id="yz-program-form">
    <label for="yz-metin"><b>Yapay zekâyla kişiselleştir</b></label>
    <p class="ipucu">Kendini anlat. Yapay zekâ en fazla 8 değişiklik önerir. Her değişikliğin bir kaynağı olmalı ve sınırlarını aşmamalı; uymayan öneri uygulanmaz.</p>
    <textarea id="yz-metin" rows="3" maxlength="800" placeholder="Örn. 16 setten fazlasında toparlanamıyorum, squatta dizim rahatsız oluyor, sırtıma daha çok yüklenmek istiyorum.">${kacis(yzMetinSon)}</textarea>
    <div class="yz-butonlar"><button type="submit" class="ana-buton">Programımı düzenle</button>
      <span class="ipucu">Metnin ve programın Google'a gönderilir; adını yazma.</span></div>
    <p id="yz-program-durum" role="status"></p>
  </form>`;
}

function yzProgramBagla(p) {
  const ac = $("#yz-anahtar-ac");
  if (ac) ac.addEventListener("click", () => { $("#soru-ac").click(); const d = $("#yz-ayar details"); if (d) d.open = true; });
  const geri = $("#yz-geri");
  if (geri) geri.addEventListener("click", () => { const r = kuralRaporu; yzTemizle(); sonRapor = r; raporCiz(r, p); });
  const yeniden = $("#yz-yeniden");
  if (yeniden) yeniden.addEventListener("click", () => { const r = kuralRaporu; yzTemizle(); sonRapor = r; raporCiz(r, p); $("#yz-metin").focus(); });
  const f = $("#yz-program-form");
  if (!f) return;
  f.addEventListener("submit", async e => {
    e.preventDefault();
    const metin = $("#yz-metin").value.trim(), durum = $("#yz-program-durum"), buton = $("button[type=submit]", f);
    yzMetinSon = metin;
    if (metin.length < 5) { durum.className = "hata"; durum.textContent = "Önce kendinden biraz bahset."; return; }
    const m = await yerelHazir;
    // Doz ve teşhis içeren metin yapay zekâya gönderilmez (Soru Sor ile aynı kural)
    const guvenlik = new Set(m.sss().filter(g => g.guvenlik).map(g => g.id)), eslesen = m.soruCevapla(metin, null);
    if (eslesen.sonuclar.length && guvenlik.has(eslesen.sonuclar[0].id)) {
      durum.className = "hata";
      durum.textContent = "Metninde ilaç, doz ya da teşhisle ilgili ifadeler var; bunlar yapay zekâya gönderilmiyor. O kısmı çıkarıp yeniden dene.";
      return;
    }
    buton.disabled = true; buton.textContent = "Düzenleniyor…"; durum.className = ""; durum.textContent = "";
    try {
      const temel = sonRapor;
      const s = await AtaFitYZ.programDuzenle(m, temel, p, metin);
      kuralRaporu = temel; yzSonuc = s; sonRapor = s.rapor;
      raporCiz(s.rapor, p);
      const blok = $(".yz-program"); if (blok) blok.scrollIntoView({ behavior: hareketAz ? "auto" : "smooth", block: "start" });
    } catch (h) {
      if (h.tur === "anahtar") { AtaFitYZ.anahtarSil(); yzAyarCiz(); }
      durum.className = "hata"; durum.textContent = h.message || "Yapay zekâ cevap veremedi.";
      buton.disabled = false; buton.textContent = "Programımı düzenle";
    }
  });
}

/* ------------------------------------------------ yöntem sayfası */
const SINIF_AD = ["Başlangıç", "Orta", "İleri"];
const OZELLIK_AD = { yas: "Yaş", kilo: "Kilo (kg)", boy: "Boy (m)", bmi: "Vücut kitle indeksi", yag_orani: "Yağ oranı (%)",
  dinlenik_nabiz: "Dinlenik nabız", haftalik_gun: "Haftalık antrenman günü", su: "Günlük su (L)", cinsiyet: "Cinsiyet", cinsiyet_Male: "Cinsiyet: erkek" };
const sayiTr = (v, k = 2) => tr(Number(v).toFixed(k));
// Isı haritası rengi: vurgu renginin yoğunluğu değerle artar
const yogunluk = (v, renk = "var(--vurgu)") => `background:color-mix(in srgb, ${renk} ${Math.round(8 + 82 * v)}%, transparent);color:${v > .55 ? "var(--vurgu-yazi)" : "inherit"}`;

function matrisCiz(cm, caption = "", kucuk = false) {
  const en = Math.max(...cm.flat());
  return `<table class="matris ${kucuk ? "kucuk-matris" : ""}">${caption ? `<caption>${kacis(caption)}</caption>` : ""}
    <tr><th></th>${SINIF_AD.map(a => `<th scope="col">${a}</th>`).join("")}</tr>
    ${cm.map((satir, i) => `<tr><th scope="row">${SINIF_AD[i]}</th>${satir.map((v, k) => {
      const oran = en ? v / en : 0;
      return `<td style="${v === 0 ? "background:var(--yuzey-2);color:var(--murekkep-3)" : yogunluk(oran, i === k ? "var(--vurgu)" : "var(--sicak)")}">${v}</td>`;
    }).join("")}</tr>`).join("")}</table>`;
}

function yontemBolum(id, no, baslik, aciklama, govde) {
  return `<section class="yontem-bolum" id="${id}">
    <header><span class="no">${no}</span><h2>${baslik}</h2>${aciklama ? `<p>${aciklama}</p>` : ""}</header>
    <div class="yontem-govde">${govde}</div></section>`;
}

let katsayiSinif = "3-İleri";
function katsayiCiz(kats) {
  const satirlar = Object.entries(kats[katsayiSinif]).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]));
  const en = Math.max(...Object.values(kats).flatMap(o => Object.values(o).map(Math.abs)));
  return satirlar.map(([ad, v]) => {
    const w = Math.abs(v) / en * 50;
    return `<div class="katsayi-satir"><span>${kacis(OZELLIK_AD[ad] || ad)}</span>
      <span class="katsayi-iz"><i class="${v < 0 ? "eksi" : ""}" style="${v < 0 ? `right:50%` : `left:50%`};width:${w.toFixed(1)}%"></i></span>
      <b>${v > 0 ? "+" : ""}${sayiTr(v)}</b></div>`;
  }).join("");
}

async function modelYukle() {
  const kutu = $("#model-icerik");
  if (kutu.dataset.dolu) return;
  try {
    const m = await yerelHazir;
    const j = m.modelDurumu();
    const y = j.yayinda;
    if (!y) { kutu.innerHTML = `<p>Henüz yayında model yok.</p>`; return; }
    const M = paketHam ? paketHam.model : null;
    const mt = y.metrikler, eda = y.eda || {}, on = y.on_isleme || {};
    const sinifRapor = mt.sinif_raporu || {};

    // 1. Veri ve önişleme
    const akis = on.giris ? `<ol class="akis">
        <li><b>${on.giris}</b><span>satır okundu</span></li>
        <li><b>${on.eksik_deger}</b><span>eksik değerli satır</span></li>
        <li><b>${on.aralik_disi}</b><span>aralık dışı değer</span></li>
        <li><b>${on.tekrar}</b><span>tekrarlanan satır</span></li>
        <li><b>${on.cikis}</b><span>satır modele girdi</span></li></ol>` : "";
    const veri = yontemBolum("y-veri", "1 · Veri seti ve önişleme", "Veri ve önişleme",
      "Kaggle'daki Gym Members Exercise Dataset: 973 spor salonu üyesi, 15 sütun.",
      `<div class="kart"><h3 style="margin-top:0">Temizlik adımları</h3>${akis}
        <p class="ipucu" style="margin-top:14px">Eksik, aralık dışı ve tekrarlanan satırlar kontrol edildi. Sayısal değişkenler standartlaştırıldı (ortalama 0, standart sapma 1), cinsiyet tek sıcak kodlamayla sayıya çevrildi. Veri %80 eğitim, %20 test olarak katmanlı biçimde bölündü.</p></div>
       <div class="kart"><h3 style="margin-top:0">Modelin kullandığı değişkenler</h3>
        <p class="ipucu">${y.ozellikler.map(o => kacis(OZELLIK_AD[o] || o)).join(" · ")}</p>
        <p class="ipucu">Hedef değişken: deneyim seviyesi (1 Başlangıç, 2 Orta, 3 İleri).</p></div>`);

    // 2. EDA
    const dagilim = eda.sinif_dagilimi || {}, toplam = Object.values(dagilim).reduce((a, b) => a + b, 0);
    const enCok = Math.max(...Object.values(dagilim));
    const dagilimHtml = Object.entries(dagilim).map(([ad, n], i) => `<div class="dagilim-satir"><span>${kacis(ad.slice(2))}</span>
      <span class="dagilim-iz"><i style="width:${(n / enCok * 100).toFixed(1)}%;background:${SEVIYE_RENK[ad]};animation-delay:${i * 0.1}s"></i></span>
      <b>${n}<small>%${Math.round(n / toplam * 100)}</small></b></div>`).join("");
    const ozetTablo = M && M.sayisal ? `<div class="tablo-kaydir"><table class="ozellik-tablo"><thead><tr><th>Değişken</th><th>Ortalama</th><th>Standart sapma</th></tr></thead>
      <tbody>${M.sayisal.map((o, i) => `<tr><td>${kacis(OZELLIK_AD[o] || o)}</td><td>${sayiTr(M.ortalama[i])}</td><td>${sayiTr(M.olcek[i])}</td></tr>`).join("")}</tbody></table></div>
      <p class="ipucu">Eğitim bölümündeki değerler; standartlaştırmada bu ortalama ve sapmalar kullanılıyor.</p>` : "";
    const edaHtml = yontemBolum("y-eda", "2 · EDA", "Keşifsel veri analizi",
      "Sınıflar dengeli değil: İleri seviye, diğerlerinin yarısı kadar. Bu yüzden eğitimde sınıf ağırlıkları dengelendi.",
      `<div class="kart"><h3 style="margin-top:0">Seviye dağılımı (${toplam} kişi)</h3><div class="dagilim">${dagilimHtml}</div></div>
       ${ozetTablo ? `<div class="kart"><h3 style="margin-top:0">Sayısal değişkenlerin özeti</h3>${ozetTablo}</div>` : ""}`);

    // 3. Eğitim
    const p = mt.en_iyi_parametre || {};
    const siniflar = Object.keys(y.katsayilar || {});
    if (!siniflar.includes(katsayiSinif)) katsayiSinif = siniflar[0];
    const egitim = yontemBolum("y-egitim", "3 · Model eğitimi", "Model eğitimi",
      "Çok sınıflı lojistik regresyon; standartlaştırma ve kodlama ile aynı boru hattında.",
      `<div class="kart"><h3 style="margin-top:0">Ayarlar</h3>
         <table class="veri-tablo"><tbody>
           <tr><th>Algoritma</th><td>Lojistik regresyon (3 sınıf)</td></tr>
           <tr><th>Hiperparametre araması</th><td>5 katlı çapraz doğrulama</td></tr>
           <tr><th>Seçilen düzenlileştirme (C)</th><td>${kacis(p.clf__C ?? "–")}</td></tr>
           <tr><th>Sınıf ağırlığı</th><td>${p.clf__class_weight === "balanced" ? "Dengeli" : kacis(p.clf__class_weight ?? "Yok")}</td></tr>
           ${mt.cv_macro_f1 ? `<tr><th>Arama sırasındaki en iyi macro F1</th><td>${sayiTr(mt.cv_macro_f1, 3)}</td></tr>` : ""}
         </tbody></table></div>
       ${siniflar.length ? `<div class="kart"><h3 style="margin-top:0">Değişkenlerin etkisi</h3>
         <p class="ipucu">Standartlaştırılmış katsayılar. Sağa uzanan çubuk o sınıfın olasılığını artırır, sola uzanan azaltır.</p>
         <div class="katsayi-sekmeler" role="tablist">${siniflar.map(s => `<button type="button" class="filtre" data-katsayi="${kacis(s)}" aria-pressed="${s === katsayiSinif}">${kacis(s.slice(2))}</button>`).join("")}</div>
         <div class="katsayilar" id="katsayilar">${katsayiCiz(y.katsayilar)}</div></div>` : ""}`);

    // 4. Değerlendirme
    const sinifSatir = ["1", "2", "3"].filter(k => sinifRapor[k]).map((k, i) => `<tr><td>${SINIF_AD[i]}</td>
      <td>${sayiTr(sinifRapor[k].precision)}</td><td>${sayiTr(sinifRapor[k].recall)}</td><td>${sayiTr(sinifRapor[k]["f1-score"])}</td><td>${sinifRapor[k].support}</td></tr>`).join("");
    const degerlendirme = yontemBolum("y-degerlendirme", "4 · Değerlendirme", "Değerlendirme ve yorum",
      `Test bölümünde (${on.cikis ? Math.round(on.cikis * 0.2) : "%20"} kişi) ölçüldü. Dengesiz sınıflar nedeniyle ana ölçüt macro F1.`,
      `<div class="metrikler">
         <div class="metrik"><b>${sayiTr(mt.macro_f1)}</b><span>Macro F1 · her zaman en sık sınıfı söyleyen tahmin ${sayiTr(mt.baseline_macro_f1)}</span></div>
         <div class="metrik"><b>%${Math.round(mt.accuracy * 100)}</b><span>Doğruluk · dengeli doğruluk %${Math.round((mt.balanced_accuracy || mt.accuracy) * 100)}</span></div>
         <div class="metrik"><b>${sayiTr(mt.roc_auc_ovr)}</b><span>ROC-AUC (biri diğerlerine karşı)</span></div>
         <div class="metrik"><b>${sayiTr(mt.cv5_macro_f1_ort)}</b><span>5 katlı çapraz doğrulama, ± ${sayiTr(mt.cv5_macro_f1_std, 3)}</span></div>
       </div>
       <div class="kart"><h3 style="margin-top:0">Karışıklık matrisi</h3><div class="tablo-kaydir">${matrisCiz(mt.karisiklik_matrisi)}</div>
         <p class="ipucu">Satır gerçek seviye, sütun modelin tahmini. Köşegen doğru tahminler; turuncu hücreler hatalar.</p></div>
       ${sinifSatir ? `<div class="kart"><h3 style="margin-top:0">Sınıf bazında</h3><div class="tablo-kaydir"><table class="sinif-tablo"><thead><tr><th>Sınıf</th><th>Kesinlik</th><th>Duyarlılık</th><th>F1</th><th>Kişi</th></tr></thead><tbody>${sinifSatir}</tbody></table></div></div>` : ""}
       <div class="kart"><h3 style="margin-top:0">Yorum</h3><ul class="notlar">${y.yorum.map(t => `<li>${kacis(t)}</li>`).join("")}</ul>
         <p class="ipucu" style="margin-top:14px">Model yaşa, kiloya ve haftalık güne bakıyor ama kaldırdığın ağırlığı bilmiyor. Bu yüzden rapor, kaç yıldır spor yaptığını güvenlik amaçlı üst sınır olarak kullanıyor ve kullanıcılar kaldırış ağırlıklarını girdikçe yeni modeller eğitiliyor.</p></div>
       <div class="kart"><h3 style="margin-top:0">Sürüm geçmişi</h3><div class="tablo-kaydir"><table class="surumler"><thead><tr><th>Sürüm</th><th>Veri</th><th>Macro F1</th><th>Tarih</th><th></th></tr></thead><tbody>
         ${j.surum_gecmisi.slice().reverse().map(s => `<tr><td>${kacis(s.surum)}</td><td>${s.tur === "canli" ? "Kullanıcı" : "Kaggle"}</td>
           <td>${sayiTr(s.macro_f1, 3)}</td><td>${new Date(s.tarih).toLocaleDateString("tr-TR")}</td><td>${s.surum === y.surum ? '<span class="etiket">Yayında</span>' : ""}</td></tr>`).join("")}</tbody></table></div>
         <p class="ipucu" style="margin-top:12px">Yeni bir model yalnızca yayındakinden kötü değilse yayına alınır.</p></div>`);

    kutu.innerHTML = veri + edaHtml + egitim + degerlendirme;
    kutu.addEventListener("click", e => {
      const b = e.target.closest("[data-katsayi]");
      if (!b) return;
      katsayiSinif = b.dataset.katsayi;
      $$("[data-katsayi]", kutu).forEach(x => x.setAttribute("aria-pressed", x === b));
      $("#katsayilar").innerHTML = katsayiCiz(y.katsayilar);
    });
    kutu.dataset.dolu = "1";
  } catch (err) {
    kutu.innerHTML = `<p class="hata">Model bilgisi alınamadı: ${kacis(err.message)}</p>`;
  }
}
// İçindekiler bağlantıları sayfa değiştirmesin, yalnızca kaydırsın
$(".sayfa-ici").addEventListener("click", e => {
  const a = e.target.closest("a"); if (!a) return;
  e.preventDefault();
  $(a.getAttribute("href"))?.scrollIntoView({ behavior: hareketAz ? "auto" : "smooth" });
});

/* ------------------------------------------------ bilim sayfası */
const BILIM_GRUPLAR = [
  ["Hacim ve sıklık", ["schoenfeld2017_hacim", "baz2022_hacim", "pelland2026", "remmert2026", "scarpelli2022", "hammarstrom2020", "schoenfeld2016_frekans", "ramos_campo2024", "acsm2009",
    "krieger2010", "krieger2009", "schoenfeld2019_hacim", "bickel2011", "spiering2021", "grgic2018", "moesgaard2022"]],
  ["Hareket seçimi", ["maeo2021", "maeo2023", "kinoshita2023", "wolf2023", "simao2012", "nunes2021", "zhang2025",
    "fry2003", "noteboom2024", "madsen1984", "kubo2019", "plotkin2023_kalca", "green2007",
    "schoenfeld_grgic2020", "escamilla2001_diz", "hartmann2013", "edington2018", "haugen2023"]],
  ["Yük ve dinlenme", ["schoenfeld2017_yuk", "schoenfeld2021_yuk", "refalo2023", "robinson2024", "schoenfeld2016_dinlenme", "singer2024",
    "plotkin2022", "schoenfeld2015_tempo"]],
  ["Beslenme", ["morton2018", "issn2017_protein", "schoenfeld_aragon2018", "helms2014", "iraki2019", "helms2023", "tenhaaf2014",
    "oneill2023", "frankenfield2005", "efsa2010_su", "garthe2011", "murphy2022", "mountjoy2023"]],
  ["Toparlanma", ["bell2023", "rogerson2024", "coleman2024", "morannavarro2017", "belcher2019", "thomas2018", "lamon2021", "leproult2011", "wilson2012", "schumann2022",
    "grandou2020", "meeusen2013", "craven2022", "watson2015", "bartholomew2008", "stults2014", "bosquet2013"]],
  ["Tahlil ve ölçüm", ["pettersson2008", "kreider2017", "iom2011", "endo2024", "ada2025", "ais_demir", "potter2022", "grgic2020", "steele2023", "latella2024"]],
];
const BULGU_KONU = { hacim: "Hacim", frekans: "Sıklık", uzun: "Hareket seçimi", dinlenme: "Dinlenme", protein: "Beslenme", uyku: "Toparlanma", tahlil: "Tahlil" };
let bilimFiltre = "Tümü", bilimArama = "";

async function bilimYukle() {
  const kutu = $("#bilim-icerik");
  if (kutu.dataset.dolu) return;
  const m = await yerelHazir;
  if (!m) { kutu.innerHTML = `<p class="hata">Kaynak listesi yüklenemedi. Sayfayı yenile.</p>`; return; }
  const hepsi = m.kaynaklar();
  const grubu = {};
  BILIM_GRUPLAR.forEach(([ad, ids]) => ids.forEach(id => { grubu[id] ||= ad; }));
  hepsi.forEach(k => { k._grup = grubu[k.id] || "Diğer"; });
  const gruplar = ["Tümü", ...BILIM_GRUPLAR.map(g => g[0]), ...(hepsi.some(k => k._grup === "Diğer") ? ["Diğer"] : [])];

  $("#bulgular").innerHTML = `<header class="bolum-bas"><div><h2>Öne çıkan bulgular</h2>
      <p>Programı en çok şekillendiren ${m.bulgular().length} sonuç, makalelerin kendi sayılarıyla. Yeşil çubuk, programın uyguladığı seçenek.</p></div></header>
    <div class="bulgu-izgara">${m.bulgular().map((b, i) => bulguKart(b, false, i)).join("")}</div>`;

  kutu.innerHTML = `<header class="bolum-bas"><div><h2>Kaynak kütüphanesi</h2><p>${hepsi.length} hakemli makale ve kılavuz. Başlığa tıklayınca makalenin kendisi açılır.</p></div></header>
    <div class="kutuphane-arac">
      <label class="arama"><span class="gizli-etiket">Kaynaklarda ara</span>
        <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/></svg>
        <input type="search" id="kaynak-ara" placeholder="Yazar, konu ya da dergi ara" autocomplete="off"></label>
      <div class="filtreler" role="group" aria-label="Konuya göre süz">${gruplar.map(g => {
        const n = g === "Tümü" ? hepsi.length : hepsi.filter(k => k._grup === g).length;
        return `<button type="button" class="filtre" data-filtre="${kacis(g)}" aria-pressed="${g === bilimFiltre}">${kacis(g)}<small>${n}</small></button>`;
      }).join("")}</div>
    </div>
    <ol class="kaynak-liste" id="kaynak-liste"></ol>`;

  const listeCiz = () => {
    const q = bilimArama.toLocaleLowerCase("tr-TR");
    const liste = hepsi.filter(k => (bilimFiltre === "Tümü" || k._grup === bilimFiltre)
      && (!q || `${k.baslik} ${k.yazar} ${k.dergi} ${k.ozet} ${k.yil}`.toLocaleLowerCase("tr-TR").includes(q)))
      .sort((a, b) => b.yil - a.yil);
    $("#kaynak-liste").innerHTML = liste.length ? liste.map(k => `
      <li id="k-${k.id}">
        <span class="kaynak-yil">${k.yil}</span>
        <div><span class="kaynak-grup">${kacis(k._grup)}</span>
        <h3><a href="${kacis(k.url)}" target="_blank" rel="noopener">${kacis(k.baslik)}</a></h3>
        <p class="kaynak-kunye">${kacis(k.yazar)} · <i>${kacis(k.dergi)}</i></p>
        <p>${kacis(k.ozet)}</p></div>
      </li>`).join("") : `<li class="bos-sonuc">“${kacis(bilimArama)}” için kaynak bulunamadı.</li>`;
  };
  listeCiz();
  $("#kaynak-ara").addEventListener("input", e => { bilimArama = e.target.value.trim(); listeCiz(); });
  $(".filtreler", kutu).addEventListener("click", e => {
    const b = e.target.closest("[data-filtre]"); if (!b) return;
    bilimFiltre = b.dataset.filtre;
    $$("[data-filtre]", kutu).forEach(x => x.setAttribute("aria-pressed", x === b));
    listeCiz();
  });
  kutu.dataset.dolu = "1";
}

/* ------------------------------------------------ doğrulama (yöntem sayfasının sonu) */
function cizgiGrafik(turlar, deger, baslik, G = 720, birim = "%") {
  const Y = Math.round(G * 0.36), sol = 44, alt = 34, ust = 22, sag = 20;
  const x = i => sol + (turlar.length === 1 ? 0 : i * (G - sol - sag) / (turlar.length - 1));
  const y = v => ust + (1 - v / 100) * (Y - ust - alt);
  const yol = turlar.map((t, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(deger(t)).toFixed(1)}`).join("");
  const izgara = [0, 25, 50, 75, 100].map(v => `<line x1="${sol}" x2="${G - sag}" y1="${y(v)}" y2="${y(v)}" class="izgara"/>
      <text x="${sol - 8}" y="${y(v) + 4}" text-anchor="end" class="eksen">${v}</text>`).join("");
  const noktalar = turlar.map((t, i) => `<g class="nokta" tabindex="0"><circle cx="${x(i)}" cy="${y(deger(t))}" r="5"/>
      <circle cx="${x(i)}" cy="${y(deger(t))}" r="16" class="vurgu-alan"><title>${kacis(t.tur)}: ${birim}${deger(t).toFixed(1)}\n${kacis(t.aciklama || "")}</title></circle>
      <text x="${x(i)}" y="${y(deger(t)) - 12}" text-anchor="middle" class="deger">${birim}${Math.round(deger(t))}</text>
      <text x="${x(i)}" y="${Y - 10}" text-anchor="middle" class="eksen">${kacis(t.tur)}</text></g>`).join("");
  return `<svg class="grafik" viewBox="0 0 ${G} ${Y}" role="img" aria-label="${kacis(baslik)}">${izgara}
    <path d="${yol}" class="cizgi"/>${noktalar}</svg>`;
}

function isiTablo(turlar, olcutler) {
  return `<div class="tablo-kaydir"><table class="isi"><thead><tr><th class="sol">Ölçüt</th>${turlar.map(t => `<th>${kacis(t.tur)}</th>`).join("")}</tr></thead>
    <tbody>${olcutler.map(o => `<tr><th>${kacis(o.ad)}</th>${turlar.map(t => {
      const v = t.olcutler[o.id] ?? 0;
      return `<td style="${yogunluk(v)}" title="${kacis(t.tur)}: %${(v * 100).toFixed(1)}">${Math.round(v * 100)}</td>`;
    }).join("")}</tr>`).join("")}</tbody></table></div>`;
}

const STRATEJI = { atafit: "AtaFit kuralı", sabit: "Ağırlığı hiç değiştirmemek", dogrusal: "Her seans ağırlık eklemek" };
function stratejiTablo(t) {
  const hucre = (v, sinif) => `<td><span class="mini-iz"><i class="${sinif}" style="width:${(v * 100).toFixed(1)}%"></i></span><b>%${Math.round(v * 100)}</b></td>`;
  return `<div class="tablo-kaydir"><table class="strateji"><thead><tr><th>Strateji</th><th>Bütün setler tekrar aralığında</th>
      <th>Bir set aralığın altında</th><th title="Ağırlık artışının gerçek güç artışına oranı; 1 ideal">Ağırlık artışı / güç artışı</th></tr></thead>
    <tbody>${Object.entries(STRATEJI).map(([k, ad]) => {
      const x = t.stratejiler[k];
      return `<tr class="${k === "atafit" ? "biz" : ""}"><th>${ad}</th>${hucre(x.aralik, "iyi")}${hucre(x.alt_alti, "kotu")}
        <td><b>${tr(x.takip_medyan.toFixed(2))}</b></td></tr>`;
    }).join("")}</tbody></table></div>
    <p class="ipucu">Son sütunda 1, ağırlığın gerçek güç kadar arttığı anlamına gelir. Her seans ağırlık eklemek gücün neredeyse iki katı hızla yüklüyor; sporcu setlerin çoğunda aralığın altına düşüyor.</p>`;
}

// 1 yıllık simülasyon (scripts/yillik_simulasyon.py): ilk ve son tur, son turda sabit ve yenilenen program
function yillikKart(y) {
  if (!y || !y.length) return "";
  const ilk = y[0], son = y[y.length - 1], sa = son.senaryo.sabit, ye = son.senaryo.yenile;
  const olcutSayisi = Object.keys(son.olcutler || {}).length;   // ölçüt seti turdan tura değişebilir
  const yuzde = v => v == null ? "–" : `%${tr((v * 100).toFixed(1))}`;
  const desteksiz = o => Object.values(o.desteksiz || {}).reduce((t, x) => t + x, 0);
  const satirlar = [
    ["İstenen öncelikli bölgelerin yıl içinde öncelik alması", sa.oncelik_kapsam, ye.oncelik_kapsam],
    ["Yıl sonunda program seviyesi kaldırışlara göre ölçülen seviyeyle aynı", sa.seviye_son_dogru, ye.seviye_son_dogru],
    ["4+ gün isteyen yeni başlayanın yıl sonunda hâlâ 3 seansta kalması", sa.baslangic_4gun_ustu_kisitli, ye.baslangic_4gun_ustu_kisitli],
    [`Yıl boyunca bütün programlar ${olcutSayisi} ölçütü geçti`, sa.denetim_yil_boyu, ye.denetim_yil_boyu],
    ["Bench press: bir set tekrar aralığının altında kaldı", sa.gogus_alti, ye.gogus_alti],
    ["Barbell row: bir set tekrar aralığının altında kaldı", sa.sirt_alti, ye.sirt_alti],
  ];
  return `<div class="kart"><h3 style="margin-top:0">1 yıllık simülasyon: ${son.n} kişilik veri seti</h3>
    <p class="ipucu">Sihirbazın bütün sorularına verilmiş cevaplar, kan değerleri ve bench press ile barbell row setlerinden oluşan, test için hazırlanmış bir veri seti (gerçek kişiler değil). Her kişiye program kuruldu, sonra 52 hafta boyunca 5 haftalık döngülerle antrenman yapıldı. Bench ve row'da her seans Takip sayfasının ilerleme kuralı ağırlığı önerdi.</p>
    <div class="ozet-sayilar">
      <div><b>${yuzde(son.tamam0)}</b><span>ilk program ${olcutSayisi} ölçütün tamamını geçti (${kacis(ilk.tur)}: ${yuzde(ilk.tamam0)})</span></div>
      <div><b>${desteksiz(son)}</b><span>kişinin seçtiği sınır sitede yoktu (${kacis(ilk.tur)}: ${desteksiz(ilk)}; 14-18-22 set ve 30-75 dk eklendi)</span></div>
    </div>
    <div class="tablo-kaydir"><table class="strateji"><thead><tr><th>${kacis(son.tur)}, 52 hafta</th><th>Program bütün yıl aynı</th><th>Takip her döngüde yeniliyor</th></tr></thead>
      <tbody>${satirlar.map(([ad, a, b]) => `<tr><th>${kacis(ad)}</th><td><b>${yuzde(a)}</b></td><td><b>${yuzde(b)}</b></td></tr>`).join("")}</tbody></table></div>
    <ol class="tur-listesi">${y.map(t => `<li><b>${kacis(t.tur)}</b> ${kacis(t.aciklama)}</li>`).join("")}</ol>
    <p class="ipucu">Takip sayfası bu yüzden her 5 haftalık döngü bitince programı yeniliyor: deneyime yalnızca yapılan seanslar kadar süre eklenir, sıradaki öncelikli bölgeler öne geçer. Kalan az sayıdaki açık çoğunlukla kalçada haftalık hacim farkı ve öncelikli bir kasın en iyi seansında 3 yerine 2 doğrudan set alması. Kuvvet artışı simülasyonda bir varsayım (seviyeye göre haftada %0,15-1); bu bir tahmin değil, kuralların bir yıl boyunca tutarlı kaldığının sınaması. Betik: scripts/yillik_simulasyon.py.</p></div>`;
}

async function dogrulamaYukle() {
  const kutu = $("#dogrulama-icerik");
  if (kutu.dataset.dolu) return;
  try {
    const v = await (await fetch("veri/dogrulama.json", { cache: "no-cache" })).json();
    const m = await yerelHazir;
    const olcutler = m ? m.olcutler() : [];
    const p = v.bolumler.program, k = v.bolumler.kan, s = v.bolumler.seviye, t = v.bolumler.takip || [], q = v.bolumler.soru;
    const pSon = p[p.length - 1], kSon = k[k.length - 1], tSon = t[t.length - 1];
    const qYeni = q ? q.turlar.filter(x => x.yeni !== null) : [];
    const gunler = Object.entries(pSon.gun).map(([g, x]) => `<li><b>%${Math.round(x.tamam * 100)}</b><span>${g} gün seçen ${x.n} kişi</span></li>`).join("");
    const tavanlar = pSon.seans_set ? ["yok", "12", "14", "16", "18", "20"].filter(ad => pSon.seans_set[ad]).map(ad => { const x = pSon.seans_set[ad];
      return `<li><b>%${kacis(Math.round(x.tamam * 100))}</b><span>${kacis(ad === "yok" ? "tavan seçmeyen" : `${ad} set seçen`)} ${kacis(x.n)} kişi</span></li>`; }).join("") : "";
    // Tur 16'dan beri: seçilen seans süresi ve hedef (etiketler sihirbazdakilerle aynı)
    const kirilim = (veri, etiketler) => Object.entries(etiketler).filter(([id]) => veri && veri[id] && veri[id].n).map(([id, ad]) =>
      `<li><b>%${kacis(Math.round(veri[id].tamam * 100))}</b><span>${kacis(ad)} seçen ${kacis(veri[id].n)} kişi</span></li>`).join("");
    const sureler = kirilim(pSon.seans_dk, { 30: "30 dk", 45: "45 dk", 60: "60 dk", 75: "75 dk", yok: "80 dk ve üstü" });
    const hedefler = kirilim(pSon.hedef, { kas_kazanimi: "Kas kazanmak", yag_yakma: "Yağ yakmak", kuvvet: "Güçlenmek", genel_saglik: "Sağlıklı kalmak" });
    const uzayan = Object.entries(pSon.seans_dk || {}).filter(([, x]) => x.uzatilan).map(([dk, x]) =>
      `${dk} dakika seçen yeni başlayan ${x.uzatilan} kişinin programı daha uzun kuruldu: tüm vücut antrenmanı ısınmayla birlikte bu süreye sığmıyor, program bunu notlarında yazıyor. ${dk} dakikada kalan ${x.n - x.uzatilan} programda oran %${Math.round(x.uzatilmayan_tamam * 100)}.`).join(" ");
    const etkiNotu = pSon.etki ? `Aynı kişiler süre ve hedef seçmeden denendiğinde oran %${tr((pSon.etki.onceki_ayarlar * 100).toFixed(1))}; yalnız süre seçince %${tr((pSon.etki.yalniz_sure * 100).toFixed(1))}, yalnız hedef seçince %${tr((pSon.etki.yalniz_hedef * 100).toFixed(1))}.` : "";
    // başarısız programlarda en sık neden: "ölçüt: bölge" anahtarı, ölçüt adı paketteki olcutler listesinden
    const neden = Object.entries(pSon.nedenler || {}).reduce((en, x) => (!en || x[1] > en[1] ? x : en), null);
    const nedenCumle = neden ? (() => { const [id, ...bolge] = neden[0].split(": "), o = olcutler.find(x => x.id === id);
      return ` Başarısız programlarda en sık karşılanamayan ölçüt: "${kacis(o ? o.ad : id)}" (${kacis(bolge.join(": "))}, ${kacis(neden[1])} program).`; })() : "";
    const govde = `
      <div class="ozet-sayilar">
        <div><b>%${Math.round(pSon.genel * 100)}</b><span>programın ${Object.keys(pSon.olcutler || {}).length} ölçütün tamamını geçti (ilk tur %${Math.round(p[0].genel * 100)})</span></div>
        <div><b>%${tr((kSon.rapor_tam * 100).toFixed(1))}</b><span>tahlil raporu hatasız okundu (ilk tur %${tr((k[0].rapor_tam * 100).toFixed(1))})</span></div>
        <div><b>${tr(s.simule_canli_model.macro_f1.toFixed(2))}</b><span>canlı veriyle eğitilen modelin macro F1'i (Kaggle modeli ${tr(s.kaggle_model.macro_f1.toFixed(2))})</span></div>
        ${qYeni.length ? `<div><b>%${Math.round(qYeni[qYeni.length - 1].yeni * 100)}</b><span>soru motorunun ilk kez gördüğü sorularda doğru cevap (ilk ölçüm %${Math.round(qYeni[0].yeni * 100)})</span></div>` : ""}
      </div>
      <div class="kart"><h3 style="margin-top:0">Program kalitesi, tur tur</h3>
        <p class="ipucu">${v.n} simüle profil (yaş, cinsiyet, seviye, haftalık gün, öncelikli bölge rastgele; Tur 11'den beri bir antrenmandaki set tavanı, Tur 16'dan beri seans süresi ve hedef de). Tur 16'ya kadar hepsinin hedefi kas kazanmaktı. Her tur bir düzeltmeden sonraki ölçüm; noktanın üstüne gelince ne değiştiği görünür.</p>
        ${cizgiGrafik(p, t => t.genel * 100, "Tüm ölçütleri geçen program yüzdesi")}
        <ol class="tur-listesi">${p.map(t => `<li><b>${kacis(t.tur)}</b> ${kacis(t.aciklama)}</li>`).join("")}</ol></div>
      <div class="kart"><h3 style="margin-top:0">Ölçüt başına geçme oranı (%)</h3>${isiTablo(p, olcutler)}</div>
      <div class="kart"><h3 style="margin-top:0">Son turda gün sayısına göre</h3><ul class="gun-kirilim">${gunler}</ul>
        <p class="ipucu" style="margin-top:12px">${(() => { const [g, x] = Object.entries(pSon.gun).filter(([, x]) => x.n).sort((a, b) => a[1].tamam - b[1].tamam)[0];
          return `En düşük oran haftada ${kacis(g)} gün seçenlerde (%${kacis(Math.round(x.tamam * 100))}).${nedenCumle}`; })()}</p></div>
      ${tavanlar ? `<div class="kart"><h3 style="margin-top:0">Son turda set tavanına göre</h3><ul class="gun-kirilim">${tavanlar}</ul></div>` : ""}
      ${sureler ? `<div class="kart"><h3 style="margin-top:0">Son turda seans süresine göre</h3><ul class="gun-kirilim">${sureler}</ul>
        ${uzayan ? `<p class="ipucu" style="margin-top:12px">${kacis(uzayan)}</p>` : ""}</div>` : ""}
      ${hedefler ? `<div class="kart"><h3 style="margin-top:0">Son turda hedefe göre</h3><ul class="gun-kirilim">${hedefler}</ul>
        ${etkiNotu ? `<p class="ipucu" style="margin-top:12px">${kacis(etkiNotu)}</p>` : ""}</div>` : ""}
      ${yillikKart(v.bolumler.yillik)}
      <div class="kart"><h3 style="margin-top:0">Tahlil okuyucu</h3>${cizgiGrafik(k, t => t.rapor_tam * 100, "Hatasız okunan rapor yüzdesi", 560)}
        <ol class="tur-listesi">${k.map(t => `<li><b>${kacis(t.tur)}</b> ${kacis(t.aciklama)}</li>`).join("")}</ol>
        <p class="ipucu" style="margin-top:12px">Kalan hata: birimi kaybolmuş D vitamini satırlarında değerin nmol/L mi ng/mL mi olduğu anlaşılamıyor.</p></div>
      ${tSon ? `<div class="kart"><h3 style="margin-top:0">İdman takibi: ilerleme kuralı</h3>
        <p class="ipucu">${v.n} simüle sporcu programından bir hareketi 10 hafta, haftada 2 kez kaydetti. Sporcunun gerçek gücü her hafta seviyesine göre artıyor, günlük formu %3 oynuyor ve tekrar-yük ilişkisi kişiden kişiye %20'ye kadar farklı. Aynı sporcular üç farklı stratejiyle denendi.</p>
        ${stratejiTablo(tSon)}
        <h3>AtaFit kuralı, tur tur</h3>
        ${cizgiGrafik(t, x => x.stratejiler.atafit.aralik * 100, "İlerleme kuralı: bütün setleri tekrar aralığında olan seans yüzdesi")}
        <ol class="tur-listesi">${t.map(x => `<li><b>${kacis(x.tur)}</b> ${kacis(x.aciklama)} Aralığın altında kalan seans: %${Math.round(x.stratejiler.atafit.alt_alti * 100)}.</li>`).join("")}</ol></div>` : ""}
      ${q ? `<div class="kart"><h3 style="margin-top:0">Soru motoru: ${q.cevap_sayisi} hazır cevap</h3>
        <p class="ipucu">Her turda önce o ana kadar hiç denenmemiş yeni bir soru seti yazıldı ve ölçüldü, sonra hataları düzeltildi. Çizgi bu ilk ölçümler: motorun daha önce görmediği sorulardaki başarısı.</p>
        ${cizgiGrafik(qYeni, x => x.yeni * 100, "Soru motoru: ilk kez görülen sorularda doğru cevap yüzdesi")}
        <p class="ipucu">Şu an ${q.n} deneme sorusunun %${Math.round(q.simdi * 100)}'ü doğru cevaba gidiyor. Bu sorular geliştirmede kullanıldığı için oran iyimser; gerçek kullanımda beklenen başarı çizginin son noktasına yakın.</p></div>` : ""}
      <div class="kart"><h3 style="margin-top:0">Seviye tahmini: ${s.n} simüle sporcu</h3>
        <p class="ipucu">Gerçek seviye kaldırış ağırlıklarından (bench, squat, deadlift) hesaplandı. Satır gerçek seviye, sütun tahmin.</p>
        <div class="matrisler">${matrisCiz(s.kaggle_model.karisiklik, `Kaggle modeli: macro F1 ${tr(s.kaggle_model.macro_f1.toFixed(2))}`, true)}
          ${matrisCiz(s.kaggle_model_deneyim_tavani.karisiklik, `Deneyim tavanıyla: ${tr(s.kaggle_model_deneyim_tavani.macro_f1.toFixed(2))}`, true)}
          ${matrisCiz(s.simule_canli_model.karisiklik, `Canlı veriyle eğitilen: ${tr(s.simule_canli_model.macro_f1.toFixed(2))}`, true)}</div>
        <p class="ipucu" style="margin-top:12px">Kaggle verisi kaldırış ağırlığı içermediği için model gerçek kuvvet seviyesini zayıf tahmin ediyor. Kullanıcılar ölçüm girdikçe yeniden eğitim bu açığı kapatıyor; yayındaki model yine de yalnızca gerçek veriyle güncellenir.</p></div>
      <p class="ipucu kaynak-not">Veriler simülasyondur, gerçek kullanıcı değildir. Betik: scripts/simulasyon_testi.py, son güncelleme ${new Date(v.guncelleme).toLocaleDateString("tr-TR")}.</p>`;
    kutu.innerHTML = yontemBolum("y-dogrulama", "Ek · Doğrulama", "900 simüle kullanıcıyla test",
      "Programlar, tahlil okuyucu, seviye modeli ve ilerleme kuralı 900'er sahte kullanıcıyla, soru motoru deneme sorularıyla sınandı. Her düzeltmeden sonra test yeniden çalıştırıldı.", govde);
    kutu.dataset.dolu = "1";
  } catch (err) {
    kutu.innerHTML = `<p class="hata">Doğrulama sonuçları yüklenemedi: ${kacis(err.message)}</p>`;
  }
}

async function guncellemelerYukle() {
  const kutu = $("#guncellemeler-icerik");
  if (kutu.dataset.dolu) return;
  try {
    const v = await (await fetch("veri/guncellemeler.json", { cache: "no-cache" })).json();
    kutu.innerHTML = v.guncellemeler.map(g => `
      <div class="kart"><h3 style="margin-top:0">${kacis(g.baslik)} ${g.etiket ? `<span class="etiket">${kacis(g.etiket)}</span>` : ""}</h3>
        <p class="ipucu" style="margin-top:0">${kacis(new Date(g.tarih).toLocaleDateString("tr-TR", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" }))}</p>
        <ul>${g.maddeler.map(m => `<li>${kacis(m)}</li>`).join("")}</ul></div>`).join("");
    kutu.dataset.dolu = "1";
  } catch (err) {
    kutu.innerHTML = `<p class="hata">Güncellemeler yüklenemedi: ${kacis(err.message)}</p>`;
  }
}

/* ------------------------------------------------ makale grafikleri */
const degerYaz = (v, birim) => birim === "%" ? `%${tr(v)}` : birim ? `${tr(v)} ${birim}` : tr(typeof v === "number" ? v.toFixed(2) : v);

function bulguGrafik(b) {
  const etiket = kacis(`${b.eksen}: ` + b.veri.map(v => `${v[0]} ${v.slice(1).map(x => degerYaz(x, b.birim)).join(" / ")}`).join(", "));
  if (b.tur === "cubuk") {
    const en = Math.max(...b.veri.map(v => v[1]));
    return `<div class="bg-cubuklar" role="img" aria-label="${etiket}">${b.veri.map(([ad, v], i) => `
      <div class="bg-satir${i === b.veri.length - 1 ? " vurgu" : ""}" title="${kacis(ad)}: ${degerYaz(v, b.birim)}">
        <span class="bg-ad">${kacis(ad)}</span>
        <span class="bg-iz"><i style="width:${(v / en * 100).toFixed(1)}%"></i></span>
        <b>${degerYaz(v, b.birim)}</b></div>`).join("")}</div>
      <p class="bg-eksen">${kacis(b.eksen)}</p>`;
  }
  if (b.tur === "cift") {
    const en = Math.max(...b.veri.flatMap(v => v.slice(1)));
    return `<p class="bg-lejant"><span><i class="uzun"></i>${kacis(b.seriler[0])}</span><span><i class="kisa"></i>${kacis(b.seriler[1])}</span></p>
      <div class="bg-cubuklar" role="img" aria-label="${etiket}">${b.veri.map(([ad, a, k]) => `
        <div class="bg-grup"><span class="bg-ad">${kacis(ad)}</span>
          <div class="bg-satir vurgu" title="${kacis(b.seriler[0])}: ${degerYaz(a, b.birim)}"><span class="bg-iz"><i style="width:${(a / en * 100).toFixed(1)}%"></i></span><b>${degerYaz(a, b.birim)}</b></div>
          <div class="bg-satir" title="${kacis(b.seriler[1])}: ${degerYaz(k, b.birim)}"><span class="bg-iz"><i style="width:${(k / en * 100).toFixed(1)}%"></i></span><b>${degerYaz(k, b.birim)}</b></div>
        </div>`).join("")}</div>
      <p class="bg-eksen">${kacis(b.eksen)}</p>`;
  }
  if (b.tur === "esik") {
    const [alt, ust] = b.aralik, x = v => `${((v - alt) / (ust - alt) * 100).toFixed(1)}%`;
    const [[adA, a], [adE, e]] = b.veri;
    let senin = "", seninYazi = "";
    const besin = sonRapor && sonRapor.bilim && sonRapor.bilim.beslenme, kilo = sonProfil && sonProfil.kilo;
    if (besin && kilo) {
      const [p1, p2] = besin.protein_g.map(g => Math.min(g / kilo, ust));
      senin = `<span class="esik-senin" style="left:${x(p1)};width:calc(${x(p2)} - ${x(p1)})"></span>`;
      seninYazi = ` Yeşil: senin hedefin, ${tr(p1.toFixed(1))}-${tr(p2.toFixed(1))} g/kg.`;
    }
    return `<div class="bg-esik" role="img" aria-label="${etiket}">
        <span class="esik-duz" style="left:${x(e)}"></span><span class="esik-iz"></span>
        <span class="esik-isaret" style="left:${x(a)}"></span><span class="esik-isaret ana" style="left:${x(e)}"></span>${senin}
        <span class="esik-yazi" style="left:${x(a)}"><b>${tr(a)}</b>${kacis(adA)}</span>
        <span class="esik-yazi ana" style="left:${x(e)}"><b>${tr(e)}</b>${kacis(adE)}</span>
      </div><p class="bg-eksen">${kacis(b.eksen)}. Taralı bölge: ek kazanç görülmedi.${seninYazi}</p>`;
  }
  if (b.tur === "sayi") {
    return `<div class="bg-sayi" role="img" aria-label="${etiket}"><b>${kacis(b.veri[0][1])}</b><span>${kacis(b.veri[0][0])}</span></div>`;
  }
  if (b.tur === "zaman") {
    const son = 12, x = g => `${(g / son * 100).toFixed(1)}%`;
    return `<div class="bg-zaman" role="img" aria-label="${etiket}">
        <span class="zaman-bant" style="left:0;width:${x(7)}"></span><span class="zaman-iz"></span>
        ${b.veri.map(([g, ad], i) => `<span class="zaman-nokta${i === 1 ? " ana" : ""}" style="left:${x(g)}"></span>
          <span class="zaman-yazi${i === 1 ? " yukari" : ""}${i === b.veri.length - 1 ? " sag" : i === 0 ? " sol" : ""}" style="left:${x(g)}"><b>${g === 11 ? "10-12" : g}. gün</b>${kacis(ad)}</span>`).join("")}
      </div>`;
  }
  return "";
}

// Rapor bloğunun altında, ilgili makalenin sayıları (açılır)
function bulguAc(id) {
  const b = yerel ? yerel.bulgular().find(x => x.id === id) : null;
  return b ? `<details class="kanit-grafik"><summary>Makalenin sayıları</summary>${bulguKart(b, true)}</details>` : "";
}

function bulguKart(b, kisa = false, sira = 0) {
  return `<article class="bulgu"${kisa ? "" : ` id="b-${b.id}" style="animation-delay:${(sira * 0.06).toFixed(2)}s"`}>
    ${kisa ? "" : `<p class="bulgu-konu">${kacis(BULGU_KONU[b.id] || "Bulgu")}</p><h3>${kacis(b.baslik)}</h3>`}
    ${bulguGrafik(b)}
    <p>${kacis(b.sonuc)}</p>
    ${kisa ? "" : `<p class="bulgu-program"><b>Programda:</b> ${kacis(b.programda)}</p>`}
    <p class="kaynaklar-satir">Kaynak: ${atif(b.kaynak)}</p></article>`;
}

/* ------------------------------------------------ hareket gösterimi */
// Hareketin 3B animasyonu (kaslı insan figürü, çalışan kaslar kırmızı, döndürülebilir), nasıl yapılır ipuçları ve sık yapılan hatalar.
const formKutu = $("#form-kutu");
const formDugme = ad => yerel && yerel.form(ad)
  ? `<button type="button" class="form-dugme" data-form="${kacis(ad)}" aria-label="${kacis(ad)} nasıl yapılır">Nasıl yapılır</button>` : "";

// Figürde boyanan kasların adları: kırmızı ana kaslar, turuncu yardımcılar
function kasLejant(v, meta) {
  const adlar = l => l.map(k => (meta.kas_adlari || {})[k] || k).join(", ");
  const satir = (tur, baslik, l) => (l && l.length ? `<span class="kas-${tur}"><b>${baslik}:</b> ${kacis(adlar(l))}</span>` : "");
  return v.kaslar ? `<p class="kas-lejant">${satir("ana", "Çalışan kas", v.kaslar.ana)}${satir("yardimci", "Yardımcı", v.kaslar.yardimci)}</p>` : "";
}

// Bir hareketin oynatıcı, ipuçları, hatalar ve kaynaklarından oluşan içeriği (pencere ve Hareketler sayfası ortak)
function formIcerik(v, meta) {
  return `
    <div class="form-oynatici">
      <div class="form-sahne"><p class="yukleniyor">3B gösterim yükleniyor…</p></div>
      ${kasLejant(v, meta)}
      <div class="uc-dugmeler" role="group" aria-label="Bakış açısı">
        <button type="button" class="uc-gorunus" data-gorunus="yan" aria-label="Yandan bak">Yan</button>
        <button type="button" class="uc-gorunus" data-gorunus="on" aria-label="Önden bak">Ön</button>
        <button type="button" class="uc-gorunus" data-gorunus="arka" aria-label="Arkadan bak">Arka</button>
        <button type="button" class="uc-gorunus" data-gorunus="capraz" aria-label="Çapraz bak">Çapraz</button>
        <button type="button" class="uc-gorunus" data-gorunus="ust" aria-label="Üstten bak">Üst</button>
        <span class="uc-ayrac" aria-hidden="true"></span>
        <button type="button" class="uc-hiz" data-hiz="0.5" aria-pressed="false" aria-label="Yarı hızda oynat">0,5×</button>
        <button type="button" class="uc-hiz" data-hiz="1" aria-pressed="true" aria-label="Normal hızda oynat">1×</button>
      </div>
      <p class="form-gorunus">Sürükleyerek döndür, tekerlek ya da iki parmakla yakınlaştır.</p>
      <div class="form-kontrol">
        <button type="button" class="ikincil-buton kucuk-buton form-oyna" aria-pressed="false">Durdur</button>
        <label class="form-kay-etiket"><span>Başlangıç</span>
          <input type="range" class="form-kay" min="0" max="100" value="0" aria-label="Hareketin evresi: başlangıçtan bitişe"><span>Bitiş</span></label>
      </div>
    </div>
    <div class="form-metin">
      <h3>Nasıl yapılır</h3>
      <ul class="form-ipucu">${v.ipucu.map(([t, k]) => `<li>${kacis(t)} ${atif(k)}</li>`).join("")}</ul>
      <h3>Sık yapılan hatalar</h3>
      <ul class="form-hata">${v.hata.map(t => `<li>${kacis(t)}</li>`).join("")}</ul>
      <p class="ipucu">${kacis(meta.uyari)}</p>
      <p class="ipucu">${kacis(meta.kaynaksiz_not)}</p>
      ${meta.model ? `<p class="ipucu">3B model: <a href="${kacis(meta.model.adres)}" target="_blank" rel="noopener">${kacis(meta.model.ad)}</a> (${kacis(meta.model.lisans)}).</p>` : ""}
    </div>`;
}

// 3B oynatıcı modülü yalnızca gerektiğinde yüklenir; WebGL yoksa yalnızca metin kalır
let uc3dSoz = null;
async function uc3dAc(kutu, v, ad) {
  try {
    uc3dSoz = uc3dSoz || import("./hareket3d.js?v=20261229");
    const M = await uc3dSoz;
    if (!M.destekli()) throw new Error("WebGL yok");
    await M.oynatici(kutu, v, ad, hareketAz);
  } catch (e) {
    console.warn("3B gösterim açılamadı", e);
    kutu.innerHTML = `<p class="uyari-not">Bu tarayıcıda 3B gösterim açılamadı (WebGL gerekli). Hareketin anlatımı aşağıda.</p>`;
  }
}

async function formAc(ad) {
  const m = await yerelHazir, v = m && m.form(ad);
  if (!v) return;
  $("#form-baslik").textContent = ad;
  $("#form-icerik").innerHTML = formIcerik(v, m.formMeta());
  if (typeof formKutu.showModal === "function") formKutu.showModal(); else formKutu.setAttribute("open", "");
  uc3dAc($(".form-oynatici", formKutu), v, ad);
}

/* ------------------------------------------------ hareketler sayfası */
// Programdaki bütün hareketlerin gösterimi tek sayfada: soldan hareketi seç, sağda animasyon ve notlar.
const BOLGE_SIRA = ["göğüs", "omuz", "sırt", "kol", "bacak", "kalça", "baldır", "karın"];
let formSecili = "bench";
async function formSayfaCiz(anahtar) {
  const m = await yerelHazir, kutu = $("#formlar-icerik");
  if (!m) { kutu.innerHTML = `<p class="hata">Hareketler yüklenemedi. Sayfayı yenile.</p>`; return; }
  const liste = m.formListe();
  if (anahtar && liste.some(h => h.anahtar === anahtar)) formSecili = anahtar;
  if (!$(".form-liste", kutu)) {
    const gruplar = BOLGE_SIRA.map(b => [b, liste.filter(h => h.bolge === b)]).filter(([, l]) => l.length);
    kutu.innerHTML = `
      <nav class="form-liste" aria-label="Hareketler">${gruplar.map(([b, l]) => `
        <h3>${kacis(buyukHarf(b))}</h3>
        <ul>${l.map(h => `<li><button type="button" class="form-sec" data-anahtar="${h.anahtar}">${kacis(h.ad)}</button></li>`).join("")}</ul>`).join("")}
      </nav>
      <article class="form-detay" aria-live="polite"></article>`;
    $(".form-liste", kutu).addEventListener("click", e => {
      const b = e.target.closest(".form-sec");
      if (b) formSayfaCiz(b.dataset.anahtar);
    });
  }
  $$(".form-sec", kutu).forEach(b => b.setAttribute("aria-current", b.dataset.anahtar === formSecili ? "true" : "false"));
  const secili = $(".form-sec[aria-current=true]", kutu);
  if (secili && matchMedia("(max-width: 760px)").matches) secili.scrollIntoView({ block: "nearest", inline: "center" });
  const h = liste.find(x => x.anahtar === formSecili), v = m.formAnahtar(formSecili), detay = $(".form-detay", kutu);
  detay.innerHTML = `<h2>${kacis(h.ad)}</h2>` + formIcerik(v, m.formMeta());
  uc3dAc($(".form-oynatici", detay), v, h.ad);
}

document.addEventListener("click", e => {
  const b = e.target.closest("[data-form]");
  if (b) formAc(b.dataset.form);
});
formKutu.addEventListener("click", e => { if (e.target === formKutu) formKutu.close(); });

/* ------------------------------------------------ soru sor */
const soruKutu = $("#soru-kutu");
const ORNEK_SORULAR = ["Günde kaç gram protein almalıyım?", "Neden her harekette 2 set var?",
  "Setler arasında ne kadar dinlenmeliyim?", "Ağırlığı ne zaman artırmalıyım?", "Kreatin kullanmalı mıyım?",
  "Tahlilden önce antrenman yapabilir miyim?"];
$("#soru-ornekler").innerHTML = ORNEK_SORULAR.map(q => `<button type="button" class="ornek" data-soru="${kacis(q)}">${kacis(q)}</button>`).join("");
$("#soru-ac").addEventListener("click", () => {
  if (typeof soruKutu.showModal === "function") soruKutu.showModal(); else soruKutu.setAttribute("open", "");
  $("#soru-girdi").focus();
});
soruKutu.addEventListener("click", e => {
  if (e.target === soruKutu) soruKutu.close();          // arka plana tıklayınca kapan
  const b = e.target.closest("[data-soru], [data-cevap]");
  if (!b) return;
  if (b.dataset.soru) { $("#soru-girdi").value = b.dataset.soru; soruSor(); } else cevapGoster(b.dataset.cevap);
});
$("#soru-form").addEventListener("submit", e => { e.preventDefault(); soruSor(); });

const cevapKart = c => `<article class="cevap"><h3>${kacis(c.soru)}</h3><p>${kacis(c.cevap)}</p>
  ${c.kisisel ? `<p class="cevap-kisisel">${kacis(c.kisisel)}</p>` : ""}
  ${c.kaynak.length ? `<p class="kaynaklar-satir">Kaynak: ${atif(c.kaynak)}</p>` : ""}</article>`;

function konuListesi(m) {
  const gruplar = {};
  m.sss().forEach(g => (gruplar[g.konu] ||= []).push(g));
  return `<details class="konular"><summary>Bütün hazır cevaplar (${m.sss().length})</summary>
    ${Object.entries(gruplar).map(([konu, liste]) => `<h4>${kacis(konu)}</h4><div class="soru-benzer">${liste.map(g =>
      `<button type="button" class="ornek" data-cevap="${g.id}">${kacis(g.soru)}</button>`).join("")}</div>`).join("")}</details>`;
}

async function cevapGoster(id) {
  const m = await yerelHazir;
  const c = m && m.cevap(id, sonRapor);
  if (c) { soruKutu.classList.add("cevapli"); $("#soru-sonuc").innerHTML = cevapKart(c) + konuListesi(m); $("#soru-sonuc").scrollIntoView({ block: "nearest" }); }
}

// Yapay zekâ cevabındaki [kimlik] işaretlerini kaynak bağlantısına, satırları paragraf ve maddeye çevirir
function yzMetin(metin) {
  const satir = kacis(metin).replace(/\[([a-z0-9_,]+)\]/gi, (_, ids) => " " + atif(ids.split(",")));
  const bloklar = satir.split(/\n{2,}/).map(b => {
    const s = b.split("\n").filter(x => x.trim());
    return s.length && s.every(x => /^\s*[-*•]\s/.test(x))
      ? `<ul>${s.map(x => `<li>${x.replace(/^\s*[-*•]\s/, "")}</li>`).join("")}</ul>`
      : `<p>${s.join("<br>")}</p>`;
  });
  return bloklar.join("");
}

// Yapay zekâ AtaFit'in aracısıyla hazır gelir (anahtar sitede tanımlı). Aracı yoksa kullanıcı kendi anahtarını girebilir.
const YZ_GIZLILIK = "Soruların ve rapor özetin (hedef, program, kalori ve protein hedefi; tahlil değerlerin hariç) cevap için Google'a gönderilir. Ücretsiz katmanda Google bu verileri ürünlerini geliştirmek için kullanabilir; adını ya da sağlık bilgini yazma.";
function yzAyarCiz() {
  const kutu = $("#yz-ayar"), var_ = window.AtaFitYZ && AtaFitYZ.anahtarVar();
  if (window.AtaFitYZ && AtaFitYZ.vekilVar() && !AtaFitYZ.kendiAnahtar()) {
    kutu.innerHTML = `<p class="ipucu">Hazır cevabı olmayan soruları yapay zekâ (Gemini) yalnızca sitedeki kaynaklara dayanarak cevaplar. ${YZ_GIZLILIK}</p>`;
    return;
  }
  kutu.innerHTML = var_
    ? `<p class="yz-durum"><span class="yz-nokta" aria-hidden="true"></span>Yapay zekâ cevapları açık (Gemini, yalnızca sitedeki kaynaklara dayanarak yazar).
        <button type="button" class="metin-buton" id="yz-sil">Kapat ve anahtarı sil</button></p>`
    : `<details class="yz-kur"><summary>Gelişmiş: yapay zekâ cevapları (kendi Gemini anahtarınla)</summary>
        <p class="ipucu"><a href="https://aistudio.google.com/apikey" target="_blank" rel="noopener">aistudio.google.com/apikey</a> adresinden ücretsiz bir anahtar alıp buraya yapıştırırsan hazır cevabı olmayan soruları da cevaplar.</p>
        <form id="yz-form" class="soru-form"><label for="yz-anahtar" class="gizli-etiket">Gemini API anahtarı</label>
          <input id="yz-anahtar" type="password" autocomplete="off" spellcheck="false" placeholder="Gemini API anahtarı">
          <button type="submit" class="ikincil-buton">Kaydet</button></form>
        <p class="ipucu">Anahtar yalnızca bu tarayıcıda saklanır. ${YZ_GIZLILIK}</p>
      </details>`;
}
$("#yz-ayar").addEventListener("click", e => {
  if (e.target.id !== "yz-sil") return;
  AtaFitYZ.anahtarSil(); yzAyarCiz();
  const blok = $(".yz-program");
  if (blok && sonProfil && !AtaFitYZ.anahtarVar()) { blok.outerHTML = yzProgramBolumu(); yzProgramBagla(sonProfil); }
});
$("#yz-ayar").addEventListener("submit", e => {
  e.preventDefault();
  const k = $("#yz-anahtar").value.trim();
  if (k.length < 20) { $("#yz-anahtar").setCustomValidity("Anahtar çok kısa görünüyor."); $("#yz-anahtar").reportValidity(); return; }
  AtaFitYZ.anahtarKaydet(k); yzAyarCiz(); $("#soru-girdi").focus();
  const blok = $(".yz-program.kapali");
  if (blok && sonProfil) { blok.outerHTML = yzProgramBolumu(); yzProgramBagla(sonProfil); }
});
yzAyarCiz();

const benzerler = (liste, soru) => {
  const d = liste.filter(x => x.soru !== soru).slice(0, 3);
  return d.length ? `<p class="soru-benzer-bas">İlgili hazır cevaplar</p>
    <div class="soru-benzer">${d.map(x => `<button type="button" class="ornek" data-cevap="${x.id}">${kacis(x.soru)}</button>`).join("")}</div>` : "";
};

async function soruSor() {
  const soru = $("#soru-girdi").value.trim(), kutu = $("#soru-sonuc");
  if (soru.length < 2) { kutu.innerHTML = `<p class="hata">Önce sorunu yaz.</p>`; return; }
  const m = await yerelHazir;
  if (!m) { kutu.innerHTML = `<p class="hata">Cevaplar yüklenemedi. Sayfayı yenile.</p>`; return; }
  const r = m.soruCevapla(soru, sonRapor);
  soruKutu.classList.add("cevapli");
  // Doz ve teşhis soruları yapay zekâya gönderilmez: sitenin sabit güvenlik cevabı gösterilir
  const guvenlik = new Set(m.sss().filter(g => g.guvenlik).map(g => g.id));
  const ilkGuvenlik = r.sonuclar.length && guvenlik.has(r.sonuclar[0].id);
  if (window.AtaFitYZ && AtaFitYZ.anahtarVar() && !ilkGuvenlik) {
    kutu.innerHTML = `<article class="cevap yz yukleniyor"><p>Yapay zekâ cevaplıyor…</p></article>`;
    try {
      const c = await AtaFitYZ.sor(soru, m, sonRapor);
      if ($("#soru-girdi").value.trim() !== soru) return;          // bu arada yeni soru sorulduysa eskisini gösterme
      kutu.innerHTML = `<article class="cevap yz"><p class="yz-etiket">Yapay zekâ cevabı</p><h3>${kacis(soru)}</h3>
          ${yzMetin(c.metin)}
          ${c.kaynaklar.length ? `<p class="kaynaklar-satir">Kaynak: ${atif(c.kaynaklar)}</p>`
                               : `<p class="kaynaklar-satir">Bu cevap sitedeki kaynaklardan birine dayanmıyor; dikkatle değerlendir.</p>`}
          <p class="ipucu">Cevabı ${kacis(c.model)} modeli yazdı ve hata yapabilir. Teşhis koymaz, doz önermez.</p></article>`
        + benzerler(c.yakin, soru) + konuListesi(m);
      return;
    } catch (h) {
      if (h.tur === "anahtar") { AtaFitYZ.anahtarSil(); yzAyarCiz(); }
      kutu.innerHTML = `<p class="hata">${kacis(h.message || "Yapay zekâ cevap veremedi.")} Hazır cevaplardan en yakını aşağıda.</p>`;
      if (r.guven === "yok") { kutu.innerHTML += konuListesi(m); return; }
      const [ilk, ...diger] = r.sonuclar;
      kutu.innerHTML += cevapKart(ilk) + benzerler(diger, ilk.soru) + konuListesi(m);
      return;
    }
  }
  if (r.guven === "yok") {
    const govde = `${soru}\n\n(AtaFit sitesindeki Soru sor kutusundan gönderildi.)`;
    const url = `https://github.com/Atacanow/AtaFit/issues/new?title=${encodeURIComponent("Soru: " + soru.slice(0, 90))}&body=${encodeURIComponent(govde)}`;
    kutu.innerHTML = `<article class="cevap bos"><h3>Bu soruya hazır bir cevabım yok</h3>
        <p>Aşağıdaki listeden benzer bir soru seçebilir ya da soruyu geliştiriciye gönderebilirsin.</p>
        <a class="ikincil-buton kucuk-buton" href="${url}" target="_blank" rel="noopener">Soruyu GitHub'da gönder</a>
        <p class="ipucu" style="margin-top:10px">GitHub hesabı gerekir ve soru herkese açık görünür. Adını, tahlil değerlerini ya da başka kişisel bilgini yazma.</p></article>
      ${konuListesi(m)}`;
    return;
  }
  const [ilk, ...diger] = r.sonuclar;
  kutu.innerHTML = cevapKart(ilk) + (diger.length ? `<p class="soru-benzer-bas">Şunu mu sormak istedin?</p>
    <div class="soru-benzer">${diger.map(d => `<button type="button" class="ornek" data-cevap="${d.id}">${kacis(d.soru)}</button>`).join("")}</div>` : "")
    + konuListesi(m);
}

/* ------------------------------------------------ idman takibi */
// Kayıtlar yalnızca bu tarayıcıda (localStorage) tutulur; sunucuya gitmez.
const TAKIP_ANAHTAR = "atafit_takip_v1";
let takipBellek = null, takipGun = null, takipHareket = null;
const yerelTarih = (d = new Date()) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const tarihTr = t => new Date(t + "T12:00:00").toLocaleDateString("tr-TR", { day: "numeric", month: "short" });

// Yoklamadan önceki kayıtlarda yoklamalar ve mudahaleler yoktur: boş liste sayılır
function takipOku() {
  let v = takipBellek;
  try { const x = localStorage.getItem(TAKIP_ANAHTAR); if (x) v = JSON.parse(x); } catch {}
  v = v || { program: null, seanslar: [] };
  for (const k of ["yoklamalar", "mudahaleler"]) if (!Array.isArray(v[k])) v[k] = [];
  return v;
}
function takipYaz(v) {
  takipBellek = v;
  try { localStorage.setItem(TAKIP_ANAHTAR, JSON.stringify(v)); return true; } catch { return false; }
}

// Takip programı. profil (kan değerleri hariç) ve dongu, 5 haftalık döngü bitince programı yenilemek için saklanır.
function takipProgrami(r, profil, baslangic, dongu) {
  const temiz = profil ? { ...profil } : null;
  if (temiz) delete temiz.kan;
  return {
    hedef: r.program.hedef, seviye: r.seviye.seviye, mezosiklus: r.program.mezosiklus, baslangic,
    seans: r.program.gun_sayisi, profil: temiz, dongu, oncelik: r.program.zayif_bolgeler || [],
    gunler: r.program.gunler.map(g => ({ gun: g.gun, hareketler: g.hareketler.filter(h => h["Bölge"] !== "kardiyo").map(h => ({
      ad: h.Hareket, set: h.Set, tekrar: h.Tekrar, dinlenme: h.Dinlenme, superset: h["Süperset"] || "" })) })),
  };
}
function takibeAl(r) {
  const v = takipOku();
  v.program = takipProgrami(r, sonProfil, yerelTarih(), 1);
  takipYaz(v);
  teshisDurum = null; seansTaslak = null;   // açık kalmış teşhis eski programa aitti
  // açık kalmış kendi programı taslağı yeni programın önüne geçmesin (taslak silinmez, "Kendi programımı gir" sürdürür)
  const t = kendiOku();
  if (t && t.acik) { t.acik = false; kendiYaz(t); }
}

/* ------------------------------------------------ kendi programı */
// Kişi kendi programını girer; site program ölçütleriyle denetler, hareketlerini koruyarak düzeltme önerir, kişi istediğini seçer.
// Taslak ayrı anahtarda durur: sayfa yenilenince editör kaldığı yerden açılır. Alanlar yazıldığı gibi (metin) saklanır.
const KENDI_TASLAK = "atafit_kendi_taslak_v1";
const KENDI_TEKRAR = ["5", "6-8", "8-12", "10-15", "tükenişe kadar"];
const SEVIYE_AD = { 1: "Başlangıç", 2: "Orta", 3: "İleri" };
let kendiBellek = null, kendiSonuc = null;
// ölçüt sayısı paketten (ölçüt eklenince metin eski sayıyı yazmasın)
const olcutSayisi = () => (paketHam ? paketHam.kurallar.denetim.olcutler.length : "");

// Saklanan taslak bu sitenin kendi yazdığı veridir; yine de eski ya da bozuk bir kopya editörü çökertmesin
function kendiDuzgun(t) {
  if (!t || typeof t !== "object" || !Array.isArray(t.gunler) || !t.bilgi || typeof t.bilgi !== "object") return null;
  const b = t.bilgi, m = (x, n = 60) => (typeof x === "string" ? x : x == null ? "" : String(x)).slice(0, n);
  const liste = (x, n = 200) => (Array.isArray(x) ? x.filter(y => typeof y === "string").map(y => y.slice(0, n)).slice(0, 100) : []);
  return {
    acik: !!t.acik, ekran: t.ekran === "sonuc" ? "sonuc" : "editor", kaynak: t.kaynak === "takip" ? "takip" : null,
    kapali: liste(t.kapali, 400), kacin_acik: !!t.kacin_acik, setsiz: !!t.setsiz,
    bilgi: { deneyim: m(b.deneyim, 10), hedef: m(b.hedef, 40) || "kas_kazanimi", seans: Number.isInteger(b.seans) ? b.seans : 3,
             seans_elle: !!b.seans_elle, oncelik: liste(b.oncelik), seans_dk: m(b.seans_dk, 10), seans_set: m(b.seans_set, 10),
             kacinilan: liste(b.kacinilan), seviye: [1, 2, 3].includes(b.seviye) ? b.seviye : null, seviye_yil: m(b.seviye_yil, 10),
             ilerleme: Number.isFinite(b.ilerleme) ? b.ilerleme : 0 },
    gunler: t.gunler.filter(g => g && typeof g === "object").slice(0, 7).map(g => ({
      gun: m(g.gun), kaynak: Number.isInteger(g.kaynak) ? g.kaynak : null,
      hareketler: (Array.isArray(g.hareketler) ? g.hareketler : []).filter(h => h && typeof h === "object").slice(0, 20)
        .map(h => ({ ad: m(h.ad), set: m(h.set, 10), tekrar: m(h.tekrar, 20), dinlenme: m(h.dinlenme, 20), benzer: m(h.benzer) })) })),
  };
}
function kendiOku() {
  if (kendiBellek) return kendiBellek;
  try { const v = localStorage.getItem(KENDI_TASLAK); if (v) kendiBellek = kendiDuzgun(JSON.parse(v)); } catch {}
  return kendiBellek;
}
function kendiYaz(t) {
  kendiBellek = t;
  try { if (t) localStorage.setItem(KENDI_TASLAK, JSON.stringify(t)); else localStorage.removeItem(KENDI_TASLAK); } catch {}
}

const kendiSatirBos = () => ({ ad: "", set: "3", tekrar: "8-12", dinlenme: "2 dk", benzer: "" });
const kendiGunBos = n => ({ gun: `${n}. gün`, kaynak: null, hareketler: [kendiSatirBos()] });
// Haftalık antrenman, elle seçilmediyse gün sayısı (site 2-6 arasını denetleyebiliyor)
const kendiSeans = t => (t.bilgi.seans_elle ? t.bilgi.seans : Math.min(6, Math.max(2, t.gunler.length)));
// Sihirbazdan ya da takipten gelen seviye, deneyim değişmediği sürece geçerli; değişince seviye deneyimden bulunur
const kendiVerilenSeviye = t => (t.bilgi.seviye && t.bilgi.seviye_yil === t.bilgi.deneyim ? t.bilgi.seviye : null);
const kendiSeviye = t => kendiVerilenSeviye(t) || yerel.seviyeBul(Number(t.bilgi.deneyim) || 0);

// Boş taslak; sihirbaz yapıldıysa deneyim, hedef, seviye, öncelik ve kişisel sınırlar oradan gelir
function kendiBos() {
  const p = sonProfil, k = (p && p.kisisel) || {}, yil = p && p.spor_yili != null ? String(p.spor_yili) : "";
  return kendiDuzgun({ acik: true, ekran: "editor", kaynak: null, kapali: [],
    bilgi: { deneyim: yil, hedef: p ? p.hedef : "kas_kazanimi", seans: 3, oncelik: p ? p.zayif_bolgeler : [],
             seans_dk: k.seans_dk ? String(k.seans_dk) : "", seans_set: k.seans_set ? String(k.seans_set) : "",
             kacinilan: k.kacinilan || [], seviye: sonRapor ? sonRapor.seviye.seviye : null, seviye_yil: yil },
    gunler: [kendiGunBos(1)] });
}

// Takipteki kendi programından taslak. Takibe başladığından beri yapılan düzenli antrenman deneyime eklenir
// (döngü yenilemesindeki duzenliHafta kuralı): 0,5 yıl giren kişi düzenli çalıştıkça yeni başlayan kurallarından çıkar.
// Takipteki programla yapılan düzenli antrenman, yıl olarak (deneyime eklenir; program başlangıcından bugüne)
function kendiIlerleme(m, v, bugun) {
  const p = v.program;
  const gecen = Math.max(0, (Date.parse(bugun) - Date.parse(p.baslangic)) / 864e5 / 7);
  const yapilan = v.seanslar.filter(s => s.tarih >= p.baslangic).length;
  return m.duzenliHafta(yapilan, p.seans || p.gunler.length, gecen) / 52;
}
function kendiTakiptenTaslak() {
  const v = takipOku(), p = v.program, b = p.bilgi || {}, m = yerel, sc = m.kendiSecenekler();
  const yil = typeof b.deneyim === "number" ? Math.round((b.deneyim + kendiIlerleme(m, v, yerelTarih())) * 10) / 10 : null;
  const seviye = Math.max(p.seviye || 1, yil === null ? 1 : m.seviyeBul(yil));
  const hedef = b.hedef || (sc.hedefler.find(h => h.ad === p.hedef) || {}).anahtar || "kas_kazanimi";
  return kendiDuzgun({ acik: true, ekran: "editor", kaynak: "takip", kapali: [],
    bilgi: { deneyim: yil === null ? "" : String(yil), hedef, seans: p.seans || p.gunler.length, seans_elle: true, oncelik: p.oncelik || [],
             seans_dk: b.seans_dk ? String(b.seans_dk) : "", seans_set: b.seans_set ? String(b.seans_set) : "",
             kacinilan: b.kacinilan || [], seviye, seviye_yil: yil === null ? "" : String(yil),
             ilerleme: yil === null ? 0 : Math.round((yil - b.deneyim) * 10) / 10 },
    gunler: p.gunler.map((g, i) => ({ gun: g.gun, kaynak: i, hareketler: g.hareketler.map(h => ({
      ad: h.ad, set: String(h.set), tekrar: h.tekrar, dinlenme: sc.dinlenme.includes(h.dinlenme) ? h.dinlenme : "2 dk",
      benzer: h.benzer || "" })) })) });
}

// kaynak: null boş (ya da yarım kalan taslak), "takip" takipteki programla; setsiz: teşhis toparlanma sorunu bulduysa
// öneriler set eklemez
function kendiEditorAc(kaynak, setsiz = false) {
  let t = kaynak === "takip" ? kendiTakiptenTaslak() : kendiOku();
  if (kaynak !== "takip" && (!t || t.kaynak !== null)) t = kendiBos();
  t.acik = true; t.ekran = "editor"; t.setsiz = setsiz;
  kendiYaz(t); kendiSonuc = null;
  kendiEditorCiz("baslik");
  $("#takip").scrollIntoView({ behavior: hareketAz ? "auto" : "smooth" });
}

function kendiSatirHtml(h, gi, hi, n, sc) {
  const yol = `g.${gi}.h.${hi}`, yer = `${gi + 1}. gün, ${hi + 1}. hareket`, ad = h.ad.trim();
  const tanindi = !ad || yerel.kendiTani(ad);
  return `<div class="kendi-satir">
      <label class="k-ad"><span class="kendi-etiket">Hareket</span>
        <input list="kendi-hareketler" maxlength="60" autocomplete="off" data-k="${yol}.ad" value="${kacis(h.ad)}" placeholder="Hareket adı" aria-label="${yer}: adı"></label>
      <label class="k-set"><span class="kendi-etiket">Set</span>
        <input type="number" inputmode="numeric" min="1" max="10" step="1" data-k="${yol}.set" value="${kacis(h.set)}" aria-label="${yer}: set"></label>
      <label class="k-tekrar"><span class="kendi-etiket">Tekrar</span>
        <input list="kendi-tekrarlar" maxlength="20" autocomplete="off" data-k="${yol}.tekrar" value="${kacis(h.tekrar)}" placeholder="8-12" aria-label="${yer}: tekrar"></label>
      <label class="k-dinlenme"><span class="kendi-etiket">Dinlenme</span>
        <select data-k="${yol}.dinlenme" aria-label="${yer}: dinlenme">${sc.dinlenme.includes(h.dinlenme) ? "" : `<option value="" selected>Seç</option>`}${sc.dinlenme.map(d =>
          `<option ${d === h.dinlenme ? "selected" : ""}>${kacis(d)}</option>`).join("")}</select></label>
      <span class="kendi-araclar k-arac">
        <button type="button" class="kendi-ikon" data-is="h-yukari" data-g="${gi}" data-h="${hi}" data-k="h-yukari.${gi}.${hi}" aria-label="${yer}: yukarı taşı" ${hi === 0 ? "disabled" : ""}>↑</button>
        <button type="button" class="kendi-ikon" data-is="h-asagi" data-g="${gi}" data-h="${hi}" data-k="h-asagi.${gi}.${hi}" aria-label="${yer}: aşağı taşı" ${hi === n - 1 ? "disabled" : ""}>↓</button>
        <button type="button" class="kendi-ikon kendi-sil" data-is="h-sil" data-g="${gi}" data-h="${hi}" data-k="h-sil.${gi}.${hi}" aria-label="${yer}: sil" ${n === 1 ? "disabled" : ""}>✕</button>
      </span>
      ${tanindi ? "" : `<div class="kendi-benzer"><span class="kendi-tanima"><b>Tanınmadı</b><button type="button" class="yardim" aria-label="Yardım" data-yardim="Site bu hareketin hangi kasları çalıştırdığını bilmiyor. Benzerini seçersen o hareket gibi sayılır, adı seninki kalır. Seçmezsen sayılmaz ve dokunulmaz.">?</button></span>
        <label><span>Şuna benzer:</span> <select data-k="${yol}.benzer" aria-label="${yer}: şuna benzer"><option value="">Sayma</option>${sc.hareketler.map(a =>
          `<option ${a === h.benzer ? "selected" : ""}>${kacis(a)}</option>`).join("")}</select></label></div>`}
    </div>`;
}

function kendiGunHtml(g, gi, n, sc) {
  const ad = kacis(g.gun.trim() || `${gi + 1}. gün`);
  return `<div class="kendi-gun">
      <div class="kendi-gun-bas">
        <label class="kendi-gun-etiket"><span class="gizli-etiket">${gi + 1}. günün adı</span>
          <input class="kendi-gun-ad" maxlength="60" data-k="g.${gi}.gun" value="${kacis(g.gun)}" placeholder="${gi + 1}. gün"></label>
        <span class="kendi-araclar">
          <button type="button" class="kendi-ikon" data-is="gun-yukari" data-g="${gi}" data-k="gun-yukari.${gi}" aria-label="${ad} gününü yukarı taşı" ${gi === 0 ? "disabled" : ""}>↑</button>
          <button type="button" class="kendi-ikon" data-is="gun-asagi" data-g="${gi}" data-k="gun-asagi.${gi}" aria-label="${ad} gününü aşağı taşı" ${gi === n - 1 ? "disabled" : ""}>↓</button>
          <button type="button" class="ikincil-buton kucuk-buton tehlike" data-gun-sil="${gi}" data-k="gun-sil.${gi}" ${n === 1 ? "disabled" : ""}>Günü sil</button>
        </span>
      </div>
      <div class="kendi-satir-bas" aria-hidden="true"><span>Hareket</span><span>Set</span><span>Tekrar</span><span>Dinlenme</span><span></span></div>
      ${g.hareketler.map((h, hi) => kendiSatirHtml(h, gi, hi, g.hareketler.length, sc)).join("")}
      <button type="button" class="ikincil-buton kucuk-buton kendi-ekle" data-is="h-ekle" data-g="${gi}" data-k="h-ekle.${gi}" ${g.hareketler.length >= sc.hareket_ust ? "disabled" : ""}>+ Hareket</button>
    </div>`;
}

function kendiEditorHtml(t) {
  const m = yerel, sc = m.kendiSecenekler(), b = t.bilgi, D = paketHam.kurallar.denetim;
  const seans = kendiSeans(t), seviye = kendiSeviye(t), sinir = sc.oncelik_siniri[String(seans)] || 0;
  const oncelik = b.oncelik.filter(x => sc.bolgeler.includes(x)).slice(0, sinir);
  const nereden = kendiVerilenSeviye(t) ? (t.kaynak === "takip" ? "takipteki programından" : "sihirbazdan") : "deneyiminden";
  const ilerleme = t.kaynak === "takip" && b.ilerleme > 0 && b.deneyim === b.seviye_yil
    ? ` Takibe başladığından beri yaptığın düzenli antrenman deneyimine eklendi (+${tr(b.ilerleme)} yıl).` : "";
  const gruplar = {};
  m.hareketKatalog().forEach(h => { (gruplar[h.bolge] ||= []).push(h); });
  return `<section class="kart genis-kart kendi-editor">
    <h2 tabindex="-1" data-k="baslik">${t.kaynak === "takip" ? "Programını düzenle" : "Kendi programını gir"}</h2>
    <p class="kucuk">Günlerini yaptığın sırayla yaz. Site programını ${olcutSayisi()} ölçütle denetler ve hareketlerini koruyarak düzeltme önerir; hangisini alacağını sen seçersin.</p>
    <fieldset class="kendi-bilgi"><legend>Bilgilerin</legend>
      <div class="kendi-alanlar">
        <div class="kendi-alan"><label for="kendi-yil">Deneyim (yıl)</label>
          <input id="kendi-yil" type="number" inputmode="decimal" min="0" max="60" step="0.1" data-k="b.deneyim" value="${kacis(b.deneyim)}" placeholder="ör. 1,5"></div>
        <div class="kendi-alan"><label for="kendi-hedef">Hedef</label>
          <select id="kendi-hedef" data-k="b.hedef">${sc.hedefler.map(h => `<option value="${kacis(h.anahtar)}" ${h.anahtar === b.hedef ? "selected" : ""}>${kacis(h.ad)}</option>`).join("")}</select></div>
        <div class="kendi-alan"><span class="kendi-alan-ad"><label for="kendi-seans">Haftada kaç antrenman</label><button type="button" class="yardim" aria-label="Yardım" data-yardim="Gün sayından farklıysa program döngü olarak yapılır: 4 günlük programı haftada 3 kez yaparsan günler haftadan haftaya kayar. Site haftada 2-6 antrenmanlık programları denetleyebiliyor.">?</button></span>
          <select id="kendi-seans" data-k="b.seans">${[2, 3, 4, 5, 6].map(n => `<option value="${n}" ${n === seans ? "selected" : ""}>${n}</option>`).join("")}</select></div>
        <div class="kendi-alan"><span class="kendi-alan-ad"><label for="kendi-dk">Antrenmanda en fazla dk</label><button type="button" class="yardim" aria-label="Yardım" data-yardim="Hakemli bir kaynağı yok; pratik sınır. Daha uzun çalışıyorsan yükselt.">?</button></span>
          <input id="kendi-dk" type="number" inputmode="numeric" min="20" max="180" step="5" data-k="b.seans_dk" value="${kacis(b.seans_dk || D.sure_ust)}"></div>
        <div class="kendi-alan"><label for="kendi-set">Antrenmanda en fazla set</label>
          <input id="kendi-set" type="number" inputmode="numeric" min="6" max="40" step="1" data-k="b.seans_set" value="${kacis(b.seans_set || (seviye === 1 ? D.baslangic_seans_set_ust : D.seans_set_ust))}"></div>
      </div>
      <p class="kendi-seviye">Seviye: <b>${SEVIYE_AD[seviye]}</b> (${nereden}).${ilerleme}</p>
      <div class="kendi-oncelik"><span class="kendi-alan-ad">Öncelikli bölgeler<small>&nbsp;(isteğe bağlı, en çok ${sinir})</small><button type="button" class="yardim" aria-label="Yardım" data-yardim="Geride kalan bölgen. Düzeltme bu bölgeye set ekler ve hareketini seansın başına alır; diğer kaslarının setlerini kesmez.">?</button></span>
        <div class="kendi-secimler">${BOLGELER.map(x => { const on = oncelik.includes(x); return `<button type="button" class="kendi-bolge" aria-pressed="${on}" data-oncelik="${x}" data-k="o.${x}" ${!on && oncelik.length >= sinir ? "disabled" : ""}>${kacis(buyukHarf(x))}</button>`; }).join("")}</div></div>
      <details class="kendi-kacin" ${t.kacin_acik ? "open" : ""}><summary>Yapamadığın hareketler${b.kacinilan.length ? ` (${b.kacinilan.length})` : ""}</summary>
        <p class="ipucu">Düzeltme bunları eklemez, yerine yedeğini önerir.</p>
        ${Object.entries(gruplar).map(([bolge, liste]) => `<div class="kacinilan-grup"><span>${kacis(buyukHarf(bolge))}</span>
          <div>${liste.map(h => `<button type="button" class="hap" aria-pressed="${b.kacinilan.includes(h.anahtar)}" data-kacinma="${kacis(h.anahtar)}" data-k="k.${kacis(h.anahtar)}">${kacis(h.ad)}</button>`).join("")}</div></div>`).join("")}
      </details>
    </fieldset>
    <div class="kendi-gunler">${t.gunler.map((g, gi) => kendiGunHtml(g, gi, t.gunler.length, sc)).join("")}</div>
    <div class="takip-butonlar"><button type="button" class="ikincil-buton kucuk-buton" data-is="gun-ekle" data-k="gun-ekle" ${t.gunler.length >= sc.gun_ust ? "disabled" : ""}>+ Gün ekle</button></div>
    <div class="takip-butonlar">
      <button type="button" class="ana-buton" data-is="denetle" data-k="denetle">Denetle</button>
      <button type="button" class="ikincil-buton" data-is="vazgec" data-k="vazgec">Vazgeç</button>
      <button type="button" class="ikincil-buton kucuk-buton tehlike" id="kendi-bastan" data-k="bastan">${t.kaynak === "takip" ? "Takipteki hâline dön" : "Baştan başla"}</button>
    </div>
    <p class="hata" id="kendi-durum" role="status"></p>
    <datalist id="kendi-hareketler">${sc.hareketler.map(a => `<option value="${kacis(a)}"></option>`).join("")}</datalist>
    <datalist id="kendi-tekrarlar">${KENDI_TEKRAR.map(a => `<option value="${kacis(a)}"></option>`).join("")}</datalist>
  </section>`;
}

// Odak, yeniden çizimden sonra aynı data-k'li öğeye döner (ilk uygun anahtar)
function kendiOdakla(kutu, anahtarlar) {
  for (const k of [].concat(anahtarlar || [])) {
    const el = kutu.querySelector(`[data-k="${CSS.escape(k)}"]`);
    if (el && !el.disabled) { el.focus({ preventScroll: true }); return; }
  }
}
const kendiAktif = kutu => (document.activeElement && kutu.contains(document.activeElement) ? document.activeElement.dataset.k : null);

function kendiEditorCiz(odak = null, durum = "") {
  const kutu = $("#takip-icerik"), t = kendiOku();
  const once = odak || kendiAktif(kutu);
  kutu.innerHTML = kendiEditorHtml(t);
  const sec = $(".kendi-editor", kutu);
  const yaz = (k, d) => { kendiDegerYaz(t, k, d); kendiYaz(t); };
  sec.addEventListener("input", e => { if (e.target.dataset.k) yaz(e.target.dataset.k, e.target.value); });
  sec.addEventListener("change", e => {
    const k = e.target.dataset.k;
    if (!k) return;
    yaz(k, e.target.value);
    // tanınma, seviye ve öncelik sınırı değişebilir: odak yerine oturunca yeniden çiz
    if (/\.ad$|^b\.(deneyim|seans)$/.test(k)) setTimeout(() => kendiEditorCiz(), 0);
  });
  sec.addEventListener("click", e => {
    const b = e.target.closest("[data-is],[data-oncelik],[data-kacinma]");
    if (!b || b.disabled) return;
    const g = Number(b.dataset.g), h = Number(b.dataset.h), gun = t.gunler[g];
    const takas = (l, i, j) => { [l[i], l[j]] = [l[j], l[i]]; };
    let odak = null;
    if (b.dataset.oncelik) {
      const x = b.dataset.oncelik, l = t.bilgi.oncelik;
      t.bilgi.oncelik = l.includes(x) ? l.filter(y => y !== x) : [...l, x];
      odak = `o.${x}`;
    } else if (b.dataset.kacinma) {
      const x = b.dataset.kacinma, l = t.bilgi.kacinilan;
      t.bilgi.kacinilan = l.includes(x) ? l.filter(y => y !== x) : [...l, x];
      odak = `k.${x}`;
    } else switch (b.dataset.is) {
      case "gun-ekle": t.gunler.push(kendiGunBos(t.gunler.length + 1)); odak = `g.${t.gunler.length - 1}.gun`; break;
      case "gun-yukari": takas(t.gunler, g, g - 1); odak = [`gun-yukari.${g - 1}`, `gun-asagi.${g - 1}`]; break;
      case "gun-asagi": takas(t.gunler, g, g + 1); odak = [`gun-asagi.${g + 1}`, `gun-yukari.${g + 1}`]; break;
      case "h-ekle": gun.hareketler.push(kendiSatirBos()); odak = `g.${g}.h.${gun.hareketler.length - 1}.ad`; break;
      case "h-yukari": takas(gun.hareketler, h, h - 1); odak = [`h-yukari.${g}.${h - 1}`, `h-asagi.${g}.${h - 1}`]; break;
      case "h-asagi": takas(gun.hareketler, h, h + 1); odak = [`h-asagi.${g}.${h + 1}`, `h-yukari.${g}.${h + 1}`]; break;
      case "h-sil": gun.hareketler.splice(h, 1); odak = [`g.${g}.h.${Math.min(h, gun.hareketler.length - 1)}.ad`, `h-ekle.${g}`]; break;
      case "denetle": kendiDenetleBas(); return;
      case "vazgec": t.acik = false; kendiYaz(t); takipCiz(); return;
      default: return;
    }
    kendiYaz(t); kendiEditorCiz(odak);
  });
  $(".kendi-kacin", sec).addEventListener("toggle", e => { t.kacin_acik = e.target.open; kendiYaz(t); });
  $$("[data-gun-sil]", sec).forEach(b => ikiAdimli(b, "Emin misin? Sil", () => {
    const g = Number(b.dataset.gunSil);
    t.gunler.splice(g, 1); kendiYaz(t); kendiEditorCiz([`g.${Math.min(g, t.gunler.length - 1)}.gun`, "gun-ekle"]);
  }));
  ikiAdimli($("#kendi-bastan", sec), "Emin misin? Taslak silinir", () => {
    kendiYaz(t.kaynak === "takip" ? kendiTakiptenTaslak() : kendiBos()); kendiEditorCiz("baslik");
  });
  if (durum) $("#kendi-durum", sec).textContent = durum;
  kendiOdakla(kutu, once);
}

// Editör alanı → taslak (anahtar: b.<alan>, g.<gün>.gun, g.<gün>.h.<satır>.<alan>)
function kendiDegerYaz(t, k, deger) {
  const p = k.split("."), d = String(deger);
  if (p[0] === "b") {
    if (p[1] === "seans") { t.bilgi.seans = Number(d); t.bilgi.seans_elle = true; }
    else if (["deneyim", "hedef", "seans_dk", "seans_set"].includes(p[1])) t.bilgi[p[1]] = d.slice(0, 40);
  } else if (p[0] === "g") {
    const g = t.gunler[Number(p[1])];
    if (!g) return;
    if (p[2] === "gun") g.gun = d.slice(0, 60);
    else if (p[2] === "h") {
      const h = g.hareketler[Number(p[3])];
      if (h && ["ad", "set", "tekrar", "dinlenme", "benzer"].includes(p[4])) h[p[4]] = d.slice(0, 60);
    }
  }
}

// Taslak → motor: bilgiler, sitenin program biçimi ve düzeltme önerisi. Hatalı alan mesajla durur.
function kendiHesapla(t) {
  const m = yerel, b = t.bilgi;
  const yil = b.deneyim.trim() === "" ? NaN : Number(b.deneyim);
  if (!Number.isFinite(yil) || yil < 0 || yil > 60) throw new Error("Deneyimini yıl olarak yaz (0-60 arası, ör. 1,5).");
  const tam = (x, a, z, mesaj) => {
    if (x.trim() === "") return null;
    const n = Number(x);
    if (!Number.isInteger(n) || n < a || n > z) throw new Error(mesaj);
    return n;
  };
  const sc = m.kendiSecenekler();
  const seans_dk = tam(b.seans_dk, sc.sure[0], sc.sure[1], `Antrenman süresi ${sc.sure[0]}-${sc.sure[1]} dk arası bir tam sayı olmalı.`);
  const seans_set = tam(b.seans_set, sc.set[0], sc.set[1], `Bir antrenmandaki set ${sc.set[0]}-${sc.set[1]} arası bir tam sayı olmalı.`);
  const bilgi = m.kendiBilgi({ deneyim: yil, seviye: kendiVerilenSeviye(t), hedef: b.hedef, seans: kendiSeans(t), oncelik: b.oncelik,
                               seans_dk, seans_set, kacinilan: b.kacinilan });
  const ham = { gunler: t.gunler.map(g => ({ gun: g.gun, hareketler: g.hareketler.map(h => ({
    ad: h.ad, set: h.set.trim() === "" ? null : Number(h.set), tekrar: h.tekrar, dinlenme: h.dinlenme, benzer: h.benzer || null })) })) };
  const prog = m.kendiCozumle(ham, bilgi);
  return { bilgi, prog, duz: m.kendiDuzelt(prog, bilgi, !t.setsiz) };
}

function kendiDenetleBas() {
  const t = kendiOku();
  try { kendiSonuc = kendiHesapla(t); }
  catch (e) {
    $("#kendi-durum").textContent = e instanceof TypeError ? "Program denetlenemedi. Sayfayı yenileyip yeniden dene." : e.message;
    return;
  }
  t.ekran = "sonuc"; kendiYaz(t);
  kendiDenetleCiz();
  $("#takip").scrollIntoView({ behavior: hareketAz ? "auto" : "smooth" });
}

// Seçimler değişiklik anahtarıyla saklanır: öneriler yeniden hesaplanınca (Bunu yapamıyorum, Şuna benzer) korunur
// Seçimin anahtarı (yeniden hesaplamada ve sayfa yenilemede seçim kalsın): tür + gün + satır + hareket (aynı adlı
// iki satır ayrı seçilir; yeni set sayısı değişse de seçim kalır), değiştirmede yeni ad da; eklemede tür + gün +
// hareket; sırada tür + gün. Aynı anahtar bir daha çıkarsa sıra numarası eklenir.
function kendiAnahtarlar(ds) {
  const say = new Map();
  return ds.map(d => {
    const parca = d.tur === "sira" || d.tur === "gun_sirasi" ? [d.tur, d.gun ?? ""]
      : d.tur === "ekle" ? [d.tur, d.gun ?? "", d.hareket ?? d.yeni.Hareket]
      : [d.tur, d.gun ?? "", d.satir ?? "", d.hareket ?? "", d.tur === "degistir" ? d.yeni : ""];
    const a = parca.join("|"), n = (say.get(a) || 0) + 1;
    say.set(a, n);
    return n > 1 ? `${a}#${n}` : a;
  });
}
function kendiSecimleriKoru(kapali, ds) {
  const a = kendiAnahtarlar(ds);
  return new Set(ds.filter((d, i) => !kapali.includes(a[i])).map(d => d.id));
}

function kendiDegisiklikYazi(d) {
  const yer = d.gun_ad ? `${d.gun_ad} · ` : "";
  switch (d.tur) {
    case "set": return `${yer}${d.hareket}: ${d.eski} → ${d.yeni} set`;
    case "tekrar": case "dinlenme": return `${yer}${d.hareket}: ${d.eski} → ${d.yeni}`;
    case "ekle": return `${yer}${d.hareket} eklendi (${d.yeni.Set} set, ${d.yeni.Tekrar})`;
    case "cikar": return `${yer}${d.hareket} çıkarıldı`;
    case "degistir": return `${yer}${d.eski} → ${d.yeni}`;
    case "sira": return `${yer}hareket sırası: ${d.yeni.join(" · ")}`;
    case "gun_sirasi": return `Günlerin sırası: ${d.yeni.join(" · ")}`;
    default: return "";
  }
}
// Kas başına ölçütlerin ayrıntısı ("arka bacak 6/10, kalça 4/7") satırın hareketinin çalıştırdığı kaslara daraltılır
const KAS_AYRINTILI = ["hacim_alt", "hacim_ust", "frekans", "seans_hacmi"];
function kendiSatirKaslari(d, prog) {
  let ad = d.tur === "ekle" ? d.yeni.Hareket : d.tur === "degistir" ? d.yeni : null;
  if (!ad && d.satir) for (const g of prog.gunler) for (const h of g.hareketler) if (h._id === d.satir && !h._bilinmeyen) ad = h.Hareket;
  const k = ad ? paketHam.kurallar.denetim.kas_katki[ad] : null;
  return k ? Object.keys(k[1]) : [];
}
function kendiGerekce(d, prog) {
  const kaslar = kendiSatirKaslari(d, prog);
  return d.gerekce.map(g => {
    let detay = g.detay || "";
    if (KAS_AYRINTILI.includes(g.olcut) && kaslar.length) {
      const parca = detay.split(", ").filter(x => kaslar.some(k => x.startsWith(`${k} `)));
      if (parca.length) detay = parca.join(", ");
      // hareketin kendi kası eksik değilse set azaltma ya da çıkarma, seans sınırında eksik kaslara yer açmak içindir
      else if (d.tur === "cikar" || (d.tur === "set" && d.yeni < d.eski)) detay = `seans sınırında eksik kaslara yer açar (${detay})`;
    } else if (g.olcut === "teshis") {
      // "göğüs: haftada 5 set (alt sınır 10). kalça: ..." → yalnız bu satırın kası ya da hareketi
      const cumle = detay.split(". ").filter(x => [...kaslar, d.hareket].some(k => x.startsWith(`${k}: `)));
      if (cumle.length) detay = cumle.join(". ");
      detay = detay.replace(/\.$/, "");
    } else if (g.olcut === "siralama" && d.gun_ad) {
      // "Üst 1: Barbell row; Alt 2: Leg press" → yalnız bu günün hareketleri
      const parca = detay.split("; ").filter(x => x.startsWith(`${d.gun_ad}: `)).map(x => x.slice(d.gun_ad.length + 2));
      if (parca.length) detay = parca.join(", ");
    }
    return `${kacis(g.ad)}${detay ? `: ${kacis(detay)}` : ""}${g.kaynak.length ? ` ${atif(g.kaynak)}` : ""}`;
  }).join("; ");
}

function kendiDenetleCiz(durum = "", odak = null) {
  const kutu = $("#takip-icerik"), t = kendiOku(), m = yerel;
  if (!kendiSonuc) {
    try { kendiSonuc = kendiHesapla(t); }
    catch (e) { t.ekran = "editor"; kendiYaz(t); kendiEditorCiz(null, e.message); return; }
  }
  const once = odak || kendiAktif(kutu);
  const { bilgi, prog, duz } = kendiSonuc, ds = duz.degisiklikler, sc = m.kendiSecenekler();
  const secili = kendiSecimleriKoru(t.kapali, ds);
  const uyg = m.kendiUygula(prog, ds, [...secili]);
  const canli = m.kendiDenetle(uyg, bilgi), ilk = duz.once, kalan = canli.olcutler.filter(o => !o.gecti);
  const hacim = m._hacim(uyg.gunler, bilgi.seviye, bilgi.oncelik, uyg.kisisel, bilgi.seans, false);
  const bil = prog.bilinmeyen, takipte = !!takipOku().program;
  const liste = ds.map(d => {
    const s = secili.has(d.id);
    return `<li class="kendi-degisiklik ${s ? "" : "kapali"}">
        <div class="kendi-degisiklik-ust"><label><input type="checkbox" data-d="${d.id}" data-k="d.${d.id}" ${s ? "checked" : ""}>
          <span class="kendi-metin">${kacis(kendiDegisiklikYazi(d))}</span></label>
          ${d.tur === "ekle" && d.anahtar ? `<button type="button" class="ikincil-buton kucuk-buton" data-yapamam="${kacis(d.anahtar)}" data-ad="${kacis(d.hareket)}" data-k="y.${d.id}" aria-label="Bunu yapamıyorum: ${kacis(d.hareket)}">Bunu yapamıyorum</button>` : ""}</div>
        <small class="kendi-gerekce">${kendiGerekce(d, prog)}</small></li>`;
  }).join("");
  kutu.innerHTML = `<section class="kart genis-kart kendi-sonuc">
      <div class="denetim-bas"><div><h2 tabindex="-1" data-k="baslik">Önerilen değişiklikler</h2>
        <p class="kucuk">${ds.length ? "Hepsi seçili geldi; istemediğinin işaretini kaldır. Hareketlerin korunur, yalnız gereken yer değişir." : "Girdiğin program olduğu gibi denetlendi."}</p></div>
        <p class="kendi-skor" aria-live="polite">Şu an <b>${ilk.gecen}/${ilk.toplam}</b><span> · seçtiklerinle </span><b class="${canli.tamam ? "tam" : ""}">${canli.gecen}/${canli.toplam}</b></p></div>
      ${bil.length ? `<div class="kendi-bilinmeyen"><p><b>Tanınmayan ${bil.length} hareket sayılmadı; benzerini seçersen öneriler değişebilir.</b><button type="button" class="yardim" aria-label="Yardım" data-yardim="Site bu hareketlerin hangi kasları çalıştırdığını bilmiyor. Benzerini seçersen o hareket gibi sayılır, adı seninki kalır.">?</button></p>
        <div class="kendi-secimler">${bil.map(a => `<label class="secici">${kacis(a)} · Şuna benzer <select data-benzer-ad="${kacis(a)}" data-k="bz.${kacis(a)}"><option value="">Sayma</option>${sc.hareketler.map(x =>
          `<option>${kacis(x)}</option>`).join("")}</select></label>`).join("")}</div></div>` : ""}
      ${ds.length ? `<ul class="kendi-degisiklikler">${liste}</ul>`
        : ilk.tamam ? `<p class="basari">Programın bütün ölçütleri geçiyor; önerilecek değişiklik yok.</p>` : ""}
      ${t.setsiz ? `<p class="kucuk">Önce toparlanman gerektiği için bu öneriler set eklemez.</p>` : ""}
      ${kalan.length ? `<div class="kendi-kalan"><h3>${secili.size === ds.length ? "Düzeltilemedi" : "Seçtiklerinle geçmeyen ölçütler"}</h3>
        <ul class="notlar">${kalan.map(o => `<li><b>${kacis(o.ad)}</b>${o.detay ? `: ${kacis(o.detay)}` : ""} ${atif(o.kaynak)}</li>`).join("")}</ul></div>` : ""}
      ${canli.notlar.length ? `<ul class="notlar kendi-notlar">${canli.notlar.map(n => `<li>${kacis(n)}</li>`).join("")}</ul>` : ""}
      <div class="takip-butonlar">
        <button type="button" class="ana-buton" id="kendi-basla" data-k="basla">Bu programla takibe başla</button>
        <button type="button" class="ikincil-buton" id="kendi-don" data-k="don">Programa dön</button></div>
      ${takipte ? `<p class="ipucu">Takipteki programın yerine geçer; kayıtların silinmez, aynı adlı hareketlerin geçmişi korunur.</p>` : ""}
      <p class="basari" id="kendi-sonuc-durum" role="status">${kacis(durum)}</p>
    </section>
    <section class="kart genis-kart">${denetimBolumu(ilk)}<p class="ipucu">Girdiğin programın denetimi; seçtiklerinle skor yukarıda.</p></section>
    <section class="kart genis-kart">${hacimBolumu({ hacim, hacim_kaynak: paketHam.kurallar.bilim.hacim_kaynak }, false)}</section>`;
  const sec = $(".kendi-sonuc", kutu);
  // öneriler yeniden hesaplanır; seçimler anahtarla korunur
  const yeniden = mesaj => {
    kendiYaz(t);
    try { kendiSonuc = kendiHesapla(t); } catch (e) { t.ekran = "editor"; kendiYaz(t); kendiSonuc = null; kendiEditorCiz(null, e.message); return; }
    kendiDenetleCiz(mesaj, "baslik");
  };
  sec.addEventListener("change", e => {
    const x = e.target;
    if (x.dataset.d) {
      const a = kendiAnahtarlar(ds)[ds.findIndex(y => y.id === x.dataset.d)];
      t.kapali = x.checked ? t.kapali.filter(y => y !== a) : [...t.kapali, a];
      kendiYaz(t); kendiDenetleCiz();
    } else if (x.dataset.benzerAd !== undefined) {
      // aynı adlı bütün tanınmayan satırlar (prog satır kimliği "gün.satır" editördeki yeri)
      for (const g of prog.gunler) for (const h of g.hareketler) {
        if (!h._bilinmeyen || h.Ad !== x.dataset.benzerAd) continue;
        const [gi, hi] = h._id.split(".").map(Number), satir = (t.gunler[gi] || { hareketler: [] }).hareketler[hi];
        if (satir) satir.benzer = x.value;
      }
      yeniden(x.value ? `${x.dataset.benzerAd}, ${x.value} gibi sayıldı; öneriler yeniden hesaplandı.` : "");
    }
  });
  sec.addEventListener("click", e => {
    const b = e.target.closest("[data-yapamam]");
    if (!b) return;
    if (!t.bilgi.kacinilan.includes(b.dataset.yapamam)) t.bilgi.kacinilan = [...t.bilgi.kacinilan, b.dataset.yapamam];
    yeniden(`${b.dataset.ad} yapamadıklarına eklendi; öneriler yeniden hesaplandı.`);
  });
  $("#kendi-basla", sec).addEventListener("click", kendiTakibeAl);
  $("#kendi-don", sec).addEventListener("click", () => {
    t.ekran = "editor"; kendiYaz(t); kendiSonuc = null;
    kendiEditorCiz("baslik");
    $("#takip").scrollIntoView({ behavior: hareketAz ? "auto" : "smooth" });
  });
  kendiOdakla(kutu, once);
}

// Seçilenler uygulanmış program takip programı olur. "Programımı düzenle"den gelindiyse eski seanslar korunan
// günlerine eşlenir; silinen güne ait seans ve yeni girilen programdan önceki seanslar programda olmayan gün (9) olur.
// Takibe alınacak program ve seansların yeni günleri. Programımı düzenle'de (kaynak takip) başlangıç tarihi ve döngü
// kalır (5 haftalık döngü ve hafif hafta kaymaz); deneyim başlangıçtaki hâliyle saklanır, editörde gösterilen ilerleme
// her açılışta yeniden eklenir (yuvarlama kaybı birikmez). Kişi deneyimi değiştirdiyse yazdığı, bugünkü deneyimidir.
function kendiTakipHazirla(m, v, t, bilgi, uyg, bugun) {
  const eski = v.program, eslesme = {}, duzenle = t.kaynak === "takip" && !!eski && eski.kaynak === "kendi";
  if (t.kaynak === "takip") uyg.gunler.forEach((g, j) => { const k = (t.gunler[g._gun] || {}).kaynak; if (Number.isInteger(k)) eslesme[k] = j; });
  let b = bilgi, baslangic = bugun;
  if (duzenle) {
    baslangic = eski.baslangic;
    const ed = (eski.bilgi || {}).deneyim;
    const deneyim = t.bilgi.deneyim === t.bilgi.seviye_yil && typeof ed === "number" ? ed
      : typeof bilgi.deneyim === "number" ? Math.max(0, bilgi.deneyim - kendiIlerleme(m, v, bugun)) : bilgi.deneyim;
    b = { ...bilgi, deneyim };
  }
  const program = m.kendiTakipProgrami(m.kendiDisari(uyg), b, baslangic);
  if (duzenle && Number.isInteger(eski.dongu) && eski.dongu > 0) program.dongu = eski.dongu;
  return { program, seanslar: m.gunEsle(v.seanslar, eslesme) };
}
function kendiTakibeAl() {
  const t = kendiOku(), m = yerel, { bilgi, prog, duz } = kendiSonuc;
  const uyg = m.kendiUygula(prog, duz.degisiklikler, [...kendiSecimleriKoru(t.kapali, duz.degisiklikler)]);
  const v = takipOku(), yeni = kendiTakipHazirla(m, v, t, bilgi, uyg, yerelTarih());
  v.seanslar = yeni.seanslar;
  v.program = yeni.program;
  const kaydedildi = takipYaz(v);
  kendiYaz(null); kendiSonuc = null; takipGun = null;
  takipCiz(kaydedildi ? "Programın takipte. Her seansta setlerini buraya yaz."
    : "Bu tarayıcı kayıt tutmaya izin vermiyor; sayfa kapanınca kayıt kaybolur. Yedeği indir.");
  $("#takip").scrollIntoView({ behavior: hareketAz ? "auto" : "smooth" });
}

// Döngü bitti: deneyim geçen süre kadar artar, öncelikler sırayla değişir, program aynı kurallarla yeniden kurulur.
function yeniDonguHazirla(m, p, hb, seanslar) {
  if (!p.profil || !p.dongu || hb.dongu <= p.dongu) return null;
  // Yalnızca düzenli antrenman deneyime eklenir: bu programla planlanan seansların yapılanı kadar hafta
  const gecen = (hb.dongu - p.dongu) * 5;
  const yapilan = seanslar.filter(s => (s.dongu || 0) >= p.dongu && (s.dongu || 0) < hb.dongu).length;
  const hafta = m.duzenliHafta(yapilan, p.seans || p.gunler.length, gecen);
  const profil = m.donguProfili(p.profil, hafta, p.oncelik || []);
  const r = m.yardimEt(profil);
  const farklar = [];
  const yeniGunler = r.program.gunler.map(g => g.gun).join(" · ");
  if (yeniGunler !== p.gunler.map(g => g.gun).join(" · ")) farklar.push(`program: ${yeniGunler}`);
  if (r.program.gun_sayisi !== p.seans) farklar.push(`haftada ${p.seans} yerine ${r.program.gun_sayisi} gün`);
  if (r.seviye.seviye !== p.seviye) farklar.push(`seviye: ${({ 1: "Başlangıç", 2: "Orta", 3: "İleri" })[r.seviye.seviye]}`);
  const yeniOncelik = r.program.zayif_bolgeler || [];
  if (yeniOncelik.join() !== (p.oncelik || []).join()) farklar.push(`öncelik: ${yeniOncelik.join(", ") || "yok"}`);
  const eski = new Set(p.gunler.flatMap(g => g.hareketler.map(h => `${g.gun}|${h.ad}|${h.set}|${h.tekrar}`)));
  const yeni = r.program.gunler.flatMap(g => g.hareketler.filter(h => h["Bölge"] !== "kardiyo").map(h => `${g.gun}|${h.Hareket}|${h.Set}|${h.Tekrar}`));
  const degisen = yeni.filter(x => !eski.has(x)).length + [...eski].filter(x => !yeni.includes(x)).length;
  return { r, profil, farklar, degisen, yapilan, planlanan: gecen * (p.seans || p.gunler.length), hafta };
}
function yeniDonguKart(y, hb) {
  const ozet = y.farklar.length ? `Değişenler: ${y.farklar.join("; ")}.` : (y.degisen ? "Set ve hareket dağılımı güncellendi." : "Program aynı kalıyor.");
  return `<section class="kart genis-kart takip-eski takip-dongu">
      <h2>${hb.dongu}. döngü başladı</h2>
      <p>Önceki döngüde ${y.yapilan}/${y.planlanan} seans yaptın; deneyimine ${tr(y.hafta)} hafta eklendi (yalnızca düzenli antrenman sayılır).${y.farklar.some(f => f.startsWith("program")) ? " Tüm vücut döneminin bitti: artık İtiş · Çekiş · Bacak'a geçiyorsun (ACSM 2009: orta seviyede bölünmüş program)." : ""} Yeni döngünün programı deneyimine eklenen süreyle${y.farklar.some(f => f.startsWith("öncelik")) ? " ve sıradaki öncelikli bölgelerle" : ""} yeniden kuruldu. ${kacis(ozet)} Kayıtların silinmez; aynı hareketlerin geçmişi korunur.</p>
      <div class="takip-butonlar"><button type="button" class="ana-buton" id="dongu-yenile">Yeni döngünün programına geç</button>
        <button type="button" class="ikincil-buton" id="dongu-ayni">Aynı programla devam et</button></div></section>`;
}

const haftaNo = (p, tarih) => Math.max(0, Math.floor((Date.parse(tarih) - Date.parse(p.baslangic)) / 864e5 / 7));
function haftaBilgisi(p) {
  const n = haftaNo(p, yerelTarih()), m = p.mezosiklus[n % 5];
  return { no: n, dongu: Math.floor(n / 5) + 1, hafta: n % 5 + 1, rir: m.rir, deload: !!m.deload, ad: m.ad, aciklama: m.aciklama };
}

// Bir hareketin deload dışı seansları, en yeniden eskiye (ilerleme kuralının beklediği biçim)
const hareketGecmisi = (v, ad) => v.seanslar.filter(s => !s.deload).slice().reverse()
  .map(s => { const h = s.hareketler.find(x => x.ad === ad); return h ? { rir: s.rir, setler: h.setler } : null; }).filter(Boolean);

function takipBos() {
  return `<div class="takip-bos kart">
      <h2>Önce programını oluştur</h2>
      <p>Programını hazırla ve raporun altındaki <b>Bu programla takibe başla</b> düğmesine bas. Program buraya gelir; her seansta setlerini yazarsın, bir sonraki ağırlığını biz söyleriz.</p>
      <p>Kendi programın varsa onu gir: site ${olcutSayisi()} ölçütle denetler, hareketlerini koruyarak düzeltme önerir.</p>
      <div class="takip-butonlar"><button type="button" class="ana-buton" id="takip-git">Programımı oluştur</button>
      <button type="button" class="ikincil-buton" id="kendi-gir">Kendi programımı gir</button>
      <label class="ikincil-buton dosya-buton">Yedekten yükle<input type="file" accept="application/json,.json" id="takip-ice"></label></div>
      <p class="hata" id="takip-ice-sonuc" role="status"></p>
    </div>`;
}

function setSatiri(h, i, k, o) {
  return `<div class="set-satir"><span class="set-no">${k + 1}. set</span>
    <label><span class="gizli-etiket">${kacis(h.ad)}, ${k + 1}. set ağırlık (kg)</span>
      <input type="number" inputmode="decimal" min="0" max="1000" step="0.5" data-h="${i}" data-s="${k}" data-alan="kg" value="${o.kg ?? ""}" placeholder="kg"></label>
    <span class="carpi" aria-hidden="true">kg ×</span>
    <label><span class="gizli-etiket">${kacis(h.ad)}, ${k + 1}. set tekrar</span>
      <input type="number" inputmode="numeric" min="0" max="100" step="1" data-h="${i}" data-s="${k}" data-alan="tekrar" placeholder="${kacis(/^\d+(-\d+)?$/.test(h.tekrar) ? h.tekrar : "tekrar")}"></label>
    <span class="carpi" aria-hidden="true">tekrar</span></div>`;
}

function ilerlemeGrafik(noktalar, ad) {
  if (noktalar.length < 2) return `<p class="ipucu">Grafik için bu hareketten en az 2 seans kaydı gerekiyor.</p>`;
  const G = 480, Y = 230, sol = 40, sag = 14, ust = 26, alt = 28;
  const degerler = noktalar.map(n => n.e1), en = Math.max(...degerler), enAz = Math.min(...degerler);
  const pay = Math.max((en - enAz) * 0.15, 2), y0 = Math.max(0, enAz - pay), y1 = en + pay;
  const x = i => sol + i * (G - sol - sag) / (noktalar.length - 1), y = v => ust + (1 - (v - y0) / (y1 - y0)) * (Y - ust - alt);
  const adimlar = [0, 1, 2, 3].map(k => y0 + (y1 - y0) * k / 3);
  const etiketler = new Set([0, Math.floor((noktalar.length - 1) / 2), noktalar.length - 1]);
  return `<svg class="grafik" viewBox="0 0 ${G} ${Y}" role="img" aria-label="${kacis(ad)}: tahmini 1 tekrar maksimum, ${noktalar.length} seans">
    ${adimlar.map(v => `<line x1="${sol}" x2="${G - sag}" y1="${y(v)}" y2="${y(v)}" class="izgara"/><text x="${sol - 8}" y="${y(v) + 4}" text-anchor="end" class="eksen">${Math.round(v)}</text>`).join("")}
    <path d="${noktalar.map((n, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(n.e1).toFixed(1)}`).join("")}" class="cizgi"/>
    ${noktalar.map((n, i) => `<g class="nokta" tabindex="0"><circle cx="${x(i)}" cy="${y(n.e1)}" r="5"/>
      <circle cx="${x(i)}" cy="${y(n.e1)}" r="15" class="vurgu-alan"><title>${kacis(tarihTr(n.tarih))}: ${kacis(n.setler)}\nTahmini 1RM ${tr(n.e1)} kg</title></circle>
      ${etiketler.has(i) ? `<text x="${x(i)}" y="${Y - 8}" text-anchor="middle" class="eksen">${tarihTr(n.tarih)}</text>` : ""}</g>`).join("")}
    <text x="${sol}" y="12" class="eksen">kg (tahmini 1RM)</text></svg>`;
}

/* ------------------------------------------------ haftalık yoklama ve "Neden ilerlemiyorum?" */
// Karar motorda (yerel.js teshis*); burada sorular, uyarı ve sonuç ekranı. Cevaplar yalnız bu tarayıcıda ve yedekte
// durur, yapay zekâya gitmez. teshisDurum açık ekranı tutar: { hareket, sonuc, kapali }.
let teshisDurum = null, yoklamaTaslak = {}, seansTaslak = null;
const teshisHareketleri = p => [...new Set(p.gunler.flatMap(g => g.hareketler.map(h => h.ad)))];
// Haftayı 5. (hafif) haftaya getiren başlangıç: tam hafta kaydırılır, döngü numarası ve hafta günü değişmez
function hafifHaftaBaslangic(baslangic, hafta) {
  return new Date(Date.parse(baslangic) - (5 - hafta) * 7 * 864e5).toISOString().slice(0, 10);
}
// Formdaki seçimler → yoklama kaydı; hiçbir soru cevaplanmadıysa ve hafta sayılmayacak değilse null
function yoklamaKaydi(d, hafta, donem) {
  const tam = x => (x === undefined || x === "" ? null : Number(x)), kg = Number(String(d.kilo ?? "").replace(",", "."));
  const y = { hafta, donem, atlandi: false, haric: d.haric === true, uyku: tam(d.uyku), stres: tam(d.stres), yorgunluk: tam(d.yorgunluk),
              kilo_yon: d.kilo_yon || null, rir: tam(d.rir), kilo: kg >= 30 && kg <= 300 ? Math.round(kg * 10) / 10 : null };
  return y.haric || ["uyku", "stres", "yorgunluk", "kilo_yon", "rir", "kilo"].some(k => y[k] !== null) ? y : null;
}

function yoklamaSorular(donem) {
  const sc = yerel.yoklamaSecenekleri(), hafta = donem === 1 ? "o haftanın" : "bu dönemin";
  const besli = [1, 2, 3, 4, 5].map(n => [String(n), String(n)]);
  const soru = (alan, ad, secenek, yardim, uclar) => `<fieldset class="yk-soru"><legend>${ad}${yardim ? `<button type="button" class="yardim" aria-label="Yardım" data-yardim="${kacis(yardim)}">?</button>` : ""}</legend>
      <div class="yk-secimler">${uclar ? `<small>${uclar[0]}</small>` : ""}${secenek.map(([deger, yazi]) => `<label class="yk-secim"><input type="radio" name="yk-${alan}" data-yk="${alan}" value="${deger}" ${yoklamaTaslak[alan] === deger ? "checked" : ""}><span>${kacis(yazi)}</span></label>`).join("")}${uclar ? `<small>${uclar[1]}</small>` : ""}</div></fieldset>`;
  return `<div class="yk-sorular">
      ${soru("uyku", "Gecelik uyku", sc.uyku.map((x, i) => [String(i), x]), `Gecelerin ortalaması; ${hafta} çoğu nasılsa onu seç.`)}
      ${soru("stres", "Salon dışı stres", besli, "İş, okul, aile, para. Yüksek stres kuvvet kazanımını ve toparlanmayı yavaşlatıyor.", ["az", "çok"])}
      ${soru("yorgunluk", "Yorgunluk ve kas ağrısı", besli, "Antrenmana girerken genelde nasıl hissettiğin.", ["az", "çok"])}
      ${soru("kilo_yon", "Kilo", Object.entries(sc.kilo_yon))}
      ${soru("rir", "Setlerin çoğu nasıl bitti", sc.rir.map((x, i) => [String(i), x]), "Tükendim: bir tekrar daha çıkmazdı. 1-2 kala: bir iki tekrar daha yapabilirdin.")}
      ${donem === 1 ? `<div class="yk-soru yk-alt"><label class="secici">Ortalama kilon (kg, isteğe bağlı) <input type="number" inputmode="decimal" min="30" max="300" step="0.1" data-yk="kilo" value="${kacis(yoklamaTaslak.kilo ?? "")}"></label>
        <label class="yk-haric"><input type="checkbox" data-yk="haric" ${yoklamaTaslak.haric ? "checked" : ""}> Hastaydım ya da seyahatteydim (hafta sayılmaz)</label></div>` : ""}
    </div>`;
}
function yoklamaDinle(kutu) {
  kutu.addEventListener("input", e => {
    const x = e.target, a = x.dataset.yk;
    if (a) yoklamaTaslak[a] = x.type === "checkbox" ? x.checked : x.value;
  });
}

// Takip sayfasının üstündeki kartlar: otomatik uyarı, haftalık yoklama, son değişikliğin sonucu
function yoklamaKartlari(v, m) {
  const p = v.program, bugun = yerelTarih();
  const uyari = m.teshisUyari(p, v.seanslar, v.yoklamalar, v.mudahaleler, bugun, v.uyari_gizle || null);
  const hafta = m.yoklamaSor(v.seanslar, v.yoklamalar, bugun);
  const son = v.mudahaleler[v.mudahaleler.length - 1], sonuc = son && !son.kapali ? m.mudahaleSonuc(son, v.seanslar, v.yoklamalar, bugun) : null;
  let html = "";
  if (uyari) html += `<section class="kart genis-kart takip-eski" id="teshis-uyari"><h2>${uyari.tur === "dusus" ? "Kuvvetin düşüyor" : "İlerleme durmuş görünüyor"}</h2>
      <p>${kacis(uyari.metin)}</p>
      <div class="takip-butonlar"><button type="button" class="ana-buton" data-teshis="ac">Nedenini bul</button>
        <button type="button" class="ikincil-buton" data-teshis="gizle">Şimdi değil</button></div></section>`;
  if (hafta) {
    const pazar = new Date(Date.parse(hafta) + 6 * 864e5).toISOString().slice(0, 10);
    html += `<details class="kart genis-kart yoklama" id="yoklama" data-hafta="${hafta}" ${Object.keys(yoklamaTaslak).length ? "open" : ""}><summary><b>Haftalık yoklama</b> <span>${kacis(tarihTr(hafta))} - ${kacis(tarihTr(pazar))} haftan nasıldı?</span></summary>
      <form id="yoklama-form" novalidate>${yoklamaSorular(1)}
        <div class="takip-butonlar"><button type="submit" class="ana-buton">Yoklamayı kaydet</button>
          <button type="button" class="ikincil-buton" data-teshis="atla">Bu haftayı atla</button><p class="hata" id="yoklama-hata" role="status"></p></div></form></details>`;
  }
  if (sonuc) html += `<section class="kart genis-kart teshis-takip" id="teshis-sonuc"><div><h3>${son.ozet.length ? "Son değişikliğin sonucu" : "Son teşhisten beri"}</h3>
      <p><b>${kacis(m.nedenAdi(son.neden))}</b>${son.hareket ? ` (${kacis(son.hareket)})` : ""}, ${kacis(tarihTr(son.tarih))}. ${kacis(sonuc.metin)}</p>
      ${son.ozet.length ? `<p class="kucuk">${son.ozet.map(kacis).join(" · ")}</p>` : ""}
      ${sonuc.durum === "sonuc" ? `<p class="kucuk">Fark başka nedenlerden de olabilir.</p>` : ""}</div>
      ${sonuc.durum === "bekle" ? "" : `<button type="button" class="ikincil-buton kucuk-buton" data-teshis="kapat">Tamam</button>`}</section>`;
  return html;
}
// Kartların düğmeleri sayfayı yeniden çizmez: seans formuna yazılmış setler kaybolmasın
function yoklamaKartDinle(kutu) {
  const form = $("#yoklama-form", kutu), degis = (sec, yazi) => { $(sec, kutu).outerHTML = yazi ? `<p class="basari genis-kart" role="status">${yazi}</p>` : ""; };
  const ekle = y => { const v = takipOku(); v.yoklamalar.push(y); yoklamaTaslak = {}; return takipYaz(v); };
  if (form) {
    yoklamaDinle(form);
    form.addEventListener("submit", e => {
      e.preventDefault();
      const y = yoklamaKaydi(yoklamaTaslak, $("#yoklama").dataset.hafta, 1);
      if (!y) { $("#yoklama-hata").textContent = "En az bir soruyu cevapla ya da haftayı atla."; return; }
      degis("#yoklama", ekle(y) ? "Yoklama kaydedildi." : "Bu tarayıcı kayıt tutmaya izin vermiyor; yedeği indir.");
    });
  }
  kutu.addEventListener("click", e => {
    const b = e.target.closest("[data-teshis]");
    if (!b) return;
    const v = takipOku();
    switch (b.dataset.teshis) {
      case "ac": teshisAc(); break;
      case "gizle": v.uyari_gizle = yerelTarih(); takipYaz(v); degis("#teshis-uyari", ""); break;
      case "atla": ekle({ hafta: $("#yoklama").dataset.hafta, donem: 1, atlandi: true, haric: false }); degis("#yoklama", ""); break;
      case "kapat": v.mudahaleler[v.mudahaleler.length - 1].kapali = true; takipYaz(v); degis("#teshis-sonuc", ""); break;
    }
  });
}

// Seans formuna yazılmış ama kaydedilmemiş setler: teşhis ekranına girip dönünce yerine konur
function seansYazilanlar() {
  const d = $$("#seans-form input[data-alan]").filter(x => x.value !== x.defaultValue).map(x => [x.dataset.h, x.dataset.s, x.dataset.alan, x.value]);
  return d.length ? { gun: takipGun, d } : null;
}
function teshisAc(hareket = null) {
  seansTaslak = seansYazilanlar();
  teshisDurum = { hareket, sonuc: null, kapali: [] };
  teshisCiz("baslik");
  $("#takip").scrollIntoView({ behavior: hareketAz ? "auto" : "smooth" });
}
async function teshisKapat(durum = "", koru = true) {
  const s = koru ? seansTaslak : null;
  teshisDurum = null; seansTaslak = null; yoklamaTaslak = {};
  if (s) takipGun = s.gun;
  await takipCiz(durum);
  if (s) s.d.forEach(([h, k, alan, deger]) => { const x = $(`#seans-form input[data-h="${h}"][data-s="${k}"][data-alan="${alan}"]`); if (x) x.value = deger; });
  $("#takip").scrollIntoView({ behavior: hareketAz ? "auto" : "smooth" });
}
// Bu nedenlerde yapılacak bir değişiklik yok: kayıt tutulmaz, uyarı susturulmaz
const TESHIS_KAYITSIZ = ["kayit_az", "bekle", "normal"];
function teshisKaydet(v, t, ozet) {
  v.mudahaleler.push({ tarih: yerelTarih(), neden: t.neden, hareket: t.hareket, ozet: ozet.slice(0, 20).map(x => x.slice(0, 200)) });
  v.mudahaleler = v.mudahaleler.slice(-50);
  return takipYaz(v);
}

function teshisCiz(odak = null) {
  const kutu = $("#takip-icerik"), v = takipOku(), m = yerel, p = v.program, d = teshisDurum;
  if (d.sonuc) { teshisSonucCiz(kutu, v, m, d, odak); return; }
  const adlar = teshisHareketleri(p), sor = !m.yoklamaYeter(v.yoklamalar, yerelTarih());
  kutu.innerHTML = `<section class="kart genis-kart teshis">
      <h2 tabindex="-1" data-k="baslik">Neden ilerlemiyorum?</h2>
      <form id="teshis-form" novalidate>
        <label class="secici">Neye bakalım <select id="teshis-hareket"><option value="">Programın geneli</option>${adlar.map(a => `<option ${a === d.hareket ? "selected" : ""}>${kacis(a)}</option>`).join("")}</select></label>
        ${sor ? `<h3>Son 4 haftan nasıldı?</h3><p class="kucuk">Boş bıraktıkların hesaba katılmaz.</p>${yoklamaSorular(4)}` : ""}
        <div class="takip-butonlar"><button type="submit" class="ana-buton">Nedenini bul</button>
          <button type="button" class="ikincil-buton" id="teshis-vazgec">Takibe dön</button><p class="hata" id="teshis-hata" role="status"></p></div></form></section>`;
  const form = $("#teshis-form");
  yoklamaDinle(form);
  $("#teshis-hareket").addEventListener("change", e => { d.hareket = e.target.value || null; });
  $("#teshis-vazgec").addEventListener("click", () => teshisKapat());
  form.addEventListener("submit", e => {
    e.preventDefault();
    const x = takipOku(), bugun = yerelTarih();
    const y = sor ? yoklamaKaydi(yoklamaTaslak, m.haftaBasi(m.haftaNo(bugun) - 1), 4) : null;
    if (y) x.yoklamalar.push(y);
    try { d.sonuc = m.teshis(x.program, x.seanslar, x.yoklamalar, x.mudahaleler, bugun, d.hareket); }
    catch { $("#teshis-hata").textContent = "Kayıtların okunamadı. Sayfayı yenileyip yeniden dene."; return; }
    if (y) { takipYaz(x); yoklamaTaslak = {}; }
    d.kapali = [];
    teshisCiz("baslik");
    $("#takip").scrollIntoView({ behavior: hareketAz ? "auto" : "smooth" });
  });
  kendiOdakla(kutu, odak);
}

function teshisSonucCiz(kutu, v, m, d, odak) {
  const t = d.sonuc, p = v.program, o = m.teshisOneri(p, t), ds = o.degisiklikler, once = odak || kendiAktif(kutu);
  const secili = ds.filter(x => !d.kapali.includes(x.id)), kisi = p.kaynak === "kendi";
  const denetim = kisi ? m.teshisDenetle(p) : null, kalan = denetim ? denetim.olcutler.filter(x => !x.gecti) : [];
  // seans sınırında eklenen setlere yer açmak için azalan satır: ölçütün uzun adı yerine kısa gerekçe
  const yerAcan = x => ({ ...x, gerekce: x.gerekce.map(g => (g.olcut === "sure" ? { ...g, ad: "Eklenen setlere yer açar", detay: "" } : g)) });
  const yersiz = t.duzeltme && t.duzeltme.tur === "az" ? t.duzeltme.kaslar.filter(k => !o.sonuc.some(x => x.startsWith(`${k}: `))) : [];
  const liste = x => `<ul class="notlar">${x.map(y => `<li>${kacis(y)}</li>`).join("")}</ul>`;
  kutu.innerHTML = `<section class="kart genis-kart teshis">
      <p class="teshis-kapsam">${kacis(t.hareket || "Programın geneli")}</p>
      <h2 tabindex="-1" data-k="baslik">${kacis(t.baslik)}</h2>
      ${t.ozet ? `<p>${kacis(t.ozet)} ${atif(t.kaynak)}</p>` : ""}
      ${t.kanit.length ? `<h3>Kayıtlarında görünen</h3>${liste(t.kanit)}` : ""}
      <h3>Ne yapmalı</h3>${liste(t.yapilacak)}
      ${ds.length ? `<h3>Programındaki değişiklik</h3><ul class="kendi-degisiklikler">${ds.map(x => `<li class="kendi-degisiklik ${secili.includes(x) ? "" : "kapali"}">
          <div class="kendi-degisiklik-ust"><label><input type="checkbox" data-d="${kacis(x.id)}" data-k="d.${kacis(x.id)}" ${secili.includes(x) ? "checked" : ""}><span class="kendi-metin">${kacis(kendiDegisiklikYazi(x))}</span></label></div>
          <small class="kendi-gerekce">${kendiGerekce(yerAcan(x), o.prog)}</small></li>`).join("")}</ul>
        ${yersiz.length ? `<p class="kucuk">${kacis(yersiz.join(", "))}: çalıştırdığın günlerde yer yok.</p>` : ""}
        ${o.sonuc.length ? `<p class="kucuk">Hepsini uygularsan ${kacis(o.sonuc.join(", "))}.</p>` : ""}
        ${kisi ? "" : `<p class="kucuk">Yeni döngünün programına geçince program yeniden kurulur; bu değişiklik o zamana kadar geçerli.</p>`}`
        : t.duzeltme && t.bos ? `<p class="teshis-bos">${kacis(t.bos)}</p>` : ""}
      <div class="takip-butonlar">
        ${ds.length ? `<button type="button" class="ana-buton" id="teshis-uygula" data-k="uygula" ${secili.length ? "" : "disabled"}>Seçilenleri uygula</button>` : ""}
        ${t.eylem === "hafif_hafta" ? `<button type="button" class="ana-buton" id="teshis-hafif">Bu haftayı hafif hafta yap</button>` : ""}
        <button type="button" class="${ds.length || t.eylem ? "ikincil-buton" : "ana-buton"}" id="teshis-tamam">${ds.length || t.eylem ? "Değiştirmeden dön" : "Anladım"}</button>
        <button type="button" class="ikincil-buton" id="teshis-baska">Başka harekete bak</button></div>
      ${t.diger.length ? `<div class="kendi-kalan"><h3>Bunlar da görünüyor</h3><ul class="notlar">${t.diger.map(x => `<li><b>${kacis(x.baslik)}</b>${x.kanit.length ? `: ${kacis(x.kanit.join(" "))}` : ""}</li>`).join("")}</ul></div>` : ""}
      ${kalan.length ? `<div class="kendi-kalan"><h3>Programının geçmediği ölçütler (${denetim.gecen}/${denetim.toplam})</h3>
        <ul class="notlar">${kalan.map(x => `<li><b>${kacis(x.ad)}</b>${x.detay ? `: ${kacis(x.detay)}` : ""} ${atif(x.kaynak)}</li>`).join("")}</ul>
        <button type="button" class="ikincil-buton kucuk-buton" id="teshis-duzenle">Programımı düzenle</button></div>` : ""}
      <p class="ipucu">Sınır değerleri (kaç hafta, yüzde kaç) AtaFit'in kararıdır, kaynaklar bulguları destekler. Bu bir tıbbi teşhis değildir; ağrı ya da hastalıkta hekime görün.</p>
    </section>`;
  const bas = $(".teshis", kutu);
  bas.addEventListener("change", e => {
    const id = e.target.dataset.d;
    if (!id) return;
    d.kapali = e.target.checked ? d.kapali.filter(x => x !== id) : [...d.kapali, id];
    teshisCiz();
  });
  const tik = (sec, f) => { const b = $(sec, bas); if (b) b.addEventListener("click", f); };
  tik("#teshis-uygula", () => {
    const x = takipOku();
    x.program.gunler = m.kendiDisari(m.kendiUygula(o.prog, ds, secili.map(y => y.id)));
    const oldu = teshisKaydet(x, t, secili.map(kendiDegisiklikYazi));
    // hareket sırası değişmiş olabilir: yarım yazılmış setler yanlış harekete düşmesin
    teshisKapat(oldu ? `Uygulandı: ${secili.length} değişiklik. Sonucuna 4 hafta sonra bakılır.` : "Bu tarayıcı kayıt tutmaya izin vermiyor; yedeği indir.", false);
  });
  tik("#teshis-hafif", () => {
    const x = takipOku();
    x.program.baslangic = hafifHaftaBaslangic(x.program.baslangic, haftaBilgisi(x.program).hafta);
    teshisKaydet(x, t, ["Hafif haftaya geçildi"]);
    teshisKapat("Bu hafta hafif hafta: setler yarıya indi.", false);
  });
  tik("#teshis-tamam", () => {
    // değişiklik önerildiyse ve alınmadıysa yalnız dönülür; tavsiye okunduysa tarih tutulur, 4 hafta sonra karşılaştırılır
    if (!ds.length && !t.eylem && !TESHIS_KAYITSIZ.includes(t.neden)) teshisKaydet(takipOku(), t, []);
    teshisKapat();
  });
  tik("#teshis-baska", () => { d.sonuc = null; teshisCiz("baslik"); });
  tik("#teshis-duzenle", () => { teshisDurum = null; seansTaslak = null; kendiEditorAc("takip", !t.set_ekleme); });
  kendiOdakla(kutu, once);
}

async function takipCiz(durum = "") {
  const kutu = $("#takip-icerik"), v = takipOku(), m = await yerelHazir;
  if (!m) { kutu.innerHTML = `<p class="hata">Takip motoru yüklenemedi. Sayfayı yenile.</p>`; return; }
  const taslak = kendiOku();
  if (taslak && taslak.acik && (taslak.kaynak !== "takip" || (v.program && v.program.kaynak === "kendi"))) {
    if (taslak.ekran === "sonuc") kendiDenetleCiz(); else kendiEditorCiz();
    return;
  }
  if (!v.program) {
    kutu.innerHTML = takipBos();
    $("#takip-git").addEventListener("click", () => sayfaAc("asistan"));
    $("#kendi-gir").addEventListener("click", () => kendiEditorAc(null));
    $("#takip-ice").addEventListener("change", iceAktar);
    return;
  }
  if (teshisDurum) { teshisCiz(); return; }
  const p = v.program, hb = haftaBilgisi(p), sonSeans = v.seanslar[v.seanslar.length - 1];
  if (takipGun == null || takipGun >= p.gunler.length)
    takipGun = sonSeans && sonSeans.gun < p.gunler.length ? (sonSeans.gun + 1) % p.gunler.length : 0;
  const g = p.gunler[takipGun];
  // kendi programı bölünmüş olabilir: "Program güncellendi" uyarısı yalnızca sitenin eski bölünmüş programlarında
  const eskiProgram = !(p.kaynak === "kendi" || ["İtiş|Çekiş|Bacak", "Tüm vücut"].includes(p.gunler.map(x => x.gun).join("|")));
  let yeniDongu = null;
  if (!eskiProgram) { try { yeniDongu = yeniDonguHazirla(m, p, hb, v.seanslar); } catch { yeniDongu = null; } }
  let ustKartlar = "";
  try { ustKartlar = yoklamaKartlari(v, m); } catch { ustKartlar = ""; }
  const buHafta = v.seanslar.filter(s => s.tarih >= p.baslangic && haftaNo(p, s.tarih) === hb.no).length;
  const kartlar = g.hareketler.map((h, i) => {
    const gecmis = hareketGecmisi(v, h.ad);
    let o = m.ilerlemeOner(h.ad, h.tekrar, gecmis, hb.deload, hb.rir, h.set);
    const ham = v.seanslar.slice().reverse().map(s => s.hareketler.find(x => x.ad === h.ad)).find(Boolean);
    if (o.durum === "ilk" && ham && ham.setler.some(s => s.tekrar > 0)) {
      o = { durum: "tekrar", kg: null, mesaj: "Vücut ağırlığıyla: geçen seferki tekrarlarını birer artırmayı dene." };
    }
    const setSay = hb.deload ? Math.max(1, Math.ceil((Number(h.set) || 2) / 2)) : h.set;   // hafif hafta: setler yarıya
    const sonYazi = ham ? ham.setler.map(s => `${tr(s.kg)} × ${s.tekrar}`).join(", ") : "";
    return `<article class="hareket-kart durum-${o.durum}">
      <header><h3>${kacis(h.ad)}${h.superset ? ` <span class="ss-etiket" title="Süperset: aynı etiketli hareketle dinlenmeden art arda">${kacis(h.superset)}</span>` : ""}</h3>
        <span class="hedef">${Number(setSay) || 0} × ${kacis(h.tekrar)}${h.dinlenme && h.dinlenme !== "–" ? ` · ${kacis(h.dinlenme)}` : ""}</span></header>
      ${formDugme(h.ad)}
      <p class="oneri">${kacis(o.mesaj)}</p>
      ${sonYazi ? `<p class="gecen">Geçen sefer: ${kacis(sonYazi)}</p>` : ""}
      <div class="setler">${Array.from({ length: setSay }, (_, k) => setSatiri(h, i, k, o)).join("")}</div></article>`;
  }).join("");

  const kayitli = [...new Set(v.seanslar.flatMap(s => s.hareketler.map(h => h.ad)))];
  if (!kayitli.includes(takipHareket)) takipHareket = kayitli[0] || null;
  let ilerleme = `<p class="ipucu">İlk seansını kaydedince hareket bazında ilerlemen burada görünür.</p>`;
  if (takipHareket) {
    const noktalar = v.seanslar.filter(s => !s.deload).map(s => {
      const h = s.hareketler.find(x => x.ad === takipHareket);
      if (!h) return null;
      const e1 = Math.max(...h.setler.map(x => m.e1rm(x.kg, x.tekrar)));
      return e1 > 0 ? { tarih: s.tarih, e1, setler: h.setler.map(x => `${tr(x.kg)} × ${x.tekrar}`).join(", ") } : null;
    }).filter(Boolean);
    const degisim = noktalar.length > 1 ? (noktalar[noktalar.length - 1].e1 / noktalar[0].e1 - 1) * 100 : null;
    ilerleme = `<label class="secici">Hareket <select id="takip-hareket">${kayitli.map(a => `<option ${a === takipHareket ? "selected" : ""}>${kacis(a)}</option>`).join("")}</select></label>
      ${degisim !== null ? `<p class="ilerleme-ozet"><b>${degisim >= 0 ? "+" : ""}%${tr(degisim.toFixed(1))}</b> ilk kayda göre tahmini 1 tekrar maksimumda</p>` : ""}
      ${ilerlemeGrafik(noktalar, takipHareket)}
      <p class="ipucu">Tahmini 1RM, en iyi setinden Epley denklemiyle hesaplanır (kg × (1 + tekrar / 30)). Deload seansları grafikte yok.</p>`;
  }
  const gecmisListe = v.seanslar.slice(-6).reverse().map(s => `<li><b>${kacis(tarihTr(s.tarih))}</b> ${kacis(p.gunler[s.gun] ? p.gunler[s.gun].gun : "")}${s.deload ? " (deload)" : ""}
    <span>${s.hareketler.length} hareket, ${s.hareketler.reduce((t, h) => t + h.setler.length, 0)} set</span></li>`).join("");

  kutu.innerHTML = `
    <section class="kart takip-hafta">
      <div><p class="takip-hafta-no">${hb.dongu}. döngü, ${hb.hafta}. hafta: ${kacis(hb.ad)}</p>
        <p>${hb.deload ? "Hafif hafta: setler yarıya iner, ağırlık aynı kalır; setleri tükenişe en az 3 tekrar kala bitir." : `Setleri tükenişe ${Number(hb.rir) || 0} tekrar kala bitir.`} Bu hafta ${Number(buHafta) || 0}/${Number(p.seans) || p.gunler.length} seans. Sıradaki gün: <b>${kacis(g.gun)}</b>.</p></div>
      <label class="secici">Haftayı düzelt <select id="takip-hafta">${[1, 2, 3, 4, 5].map(n => `<option value="${n}" ${n === hb.hafta ? "selected" : ""}>${n}. hafta</option>`).join("")}</select></label>
    </section>
    ${eskiProgram ? `<section class="kart genis-kart takip-eski">
      <h2>Program güncellendi</h2>
      <p>Bu takip eski bölünmüş programına ait. Program artık yeni başlayana tüm vücut, sonra tek bir İtiş · Çekiş · Bacak döngüsü. Programını yeniden oluşturup <b>Bu programla takibe başla</b>'ya bas; kayıtların silinmez, aynı hareketlerin geçmişi korunur.</p>
      <button type="button" class="ana-buton" id="takip-yeni">Programımı yeniden oluştur</button></section>` : ""}
    ${yeniDongu ? yeniDonguKart(yeniDongu, hb) : ""}
    <div class="yoklama-yer">${ustKartlar}</div>
    <section class="kart genis-kart takip-seans">
      <div class="gun-sekmeleri" role="tablist" aria-label="Antrenman günü">${p.gunler.map((x, i) =>
        `<button type="button" class="gun-sekme" role="tab" aria-selected="${i === takipGun}" data-tgun="${i}">${kacis(x.gun)}</button>`).join("")}</div>
      <form id="seans-form" novalidate>
        <div class="hareket-kartlari">${kartlar}</div>
        <div class="takip-butonlar"><button type="submit" class="ana-buton">Seansı kaydet</button>
          <p id="seans-durum" class="${durum ? "basari" : ""}" role="status">${kacis(durum)}</p></div>
      </form>
    </section>
    <section class="kart"><h2>İlerlemen</h2>${ilerleme}
      ${v.seanslar.length ? `<div class="takip-butonlar"><button type="button" class="ikincil-buton" id="teshis-ac">Neden ilerlemiyorum?</button></div>` : ""}</section>
    <section class="kart"><h2>Son seanslar</h2>
      ${gecmisListe ? `<ol class="seans-listesi">${gecmisListe}</ol>
        <button type="button" class="ikincil-buton kucuk-buton" id="son-sil">Son seansı sil</button>` : `<p class="ipucu">Henüz kayıt yok.</p>`}
      <h3>Program</h3>
      <p class="ipucu">${p.kaynak === "kendi" ? "Kendi girdiğin program. Değiştirirsen site yeniden denetler; kayıtların silinmez."
        : `Kendi programın varsa gir: site ${olcutSayisi()} ölçütle denetler, hareketlerini koruyarak düzeltme önerir.`}</p>
      <div class="takip-butonlar">${p.kaynak === "kendi"
        ? `<button type="button" class="ikincil-buton kucuk-buton" id="kendi-duzenle">Programımı düzenle</button>`
        : `<button type="button" class="ikincil-buton kucuk-buton" id="kendi-gir">Kendi programımı gir</button>`}</div>
      <h3>Yedekleme</h3>
      <p class="ipucu">Kayıtlar yalnızca bu tarayıcıda tutulur. Tarayıcı verisini silersen ya da başka cihaza geçersen kaybolur; ara sıra yedek al.</p>
      <div class="takip-butonlar">
        <button type="button" class="ikincil-buton kucuk-buton" id="takip-disa">Yedeği indir</button>
        <label class="ikincil-buton kucuk-buton dosya-buton">Yedekten yükle<input type="file" accept="application/json,.json" id="takip-ice"></label>
        <button type="button" class="ikincil-buton kucuk-buton tehlike" id="takip-sil">Bütün kayıtları sil</button>
      </div>
      <p class="hata" id="takip-ice-sonuc" role="status"></p>
    </section>`;

  $(".takip-seans .gun-sekmeleri").addEventListener("click", e => {
    const b = e.target.closest("[data-tgun]"); if (b) { takipGun = Number(b.dataset.tgun); takipCiz(); }
  });
  $("#seans-form").addEventListener("submit", e => { e.preventDefault(); seansKaydet(hb); });
  yoklamaKartDinle($(".yoklama-yer"));
  if (v.seanslar.length) $("#teshis-ac").addEventListener("click", () => teshisAc(teshisHareketleri(p).includes(takipHareket) ? takipHareket : null));
  if (eskiProgram) $("#takip-yeni").addEventListener("click", () => sayfaAc("asistan"));
  if (yeniDongu) {
    $("#dongu-yenile").addEventListener("click", () => {
      const x = takipOku();
      x.program = takipProgrami(yeniDongu.r, yeniDongu.profil, x.program.baslangic, hb.dongu);
      takipYaz(x); takipGun = null;
      takipCiz(`${hb.dongu}. döngünün programı hazır.`);
    });
    $("#dongu-ayni").addEventListener("click", () => {
      // geçen süre deneyime yine eklenir; öncelik sırası değişmez
      const x = takipOku();
      x.program.profil = { ...yeniDongu.profil, zayif_bolgeler: x.program.profil.zayif_bolgeler };
      x.program.dongu = hb.dongu; takipYaz(x); takipCiz();
    });
  }
  $("#takip-hafta").addEventListener("change", e => {
    const d = new Date(); d.setDate(d.getDate() - (Number(e.target.value) - 1) * 7);
    const x = takipOku(); x.program.baslangic = yerelTarih(d); takipYaz(x); takipCiz();
  });
  const secim = $("#takip-hareket");
  if (secim) secim.addEventListener("change", e => { takipHareket = e.target.value; takipCiz(); });
  if (p.kaynak === "kendi") $("#kendi-duzenle").addEventListener("click", () => kendiEditorAc("takip"));
  else $("#kendi-gir").addEventListener("click", () => kendiEditorAc(null));
  $("#takip-disa").addEventListener("click", disaAktar);
  $("#takip-ice").addEventListener("change", iceAktar);
  ikiAdimli($("#takip-sil"), "Emin misin? Hepsini sil", () => { takipYaz({ program: null, seanslar: [] }); takipGun = null; takipCiz(); });
  const sonSil = $("#son-sil");
  if (sonSil) ikiAdimli(sonSil, "Emin misin? Sil", () => { const x = takipOku(); x.seanslar.pop(); takipYaz(x); takipGun = null; takipCiz("Son seans silindi."); });
}

// Geri alınamayan işlemler için ikinci tıklamada onay
function ikiAdimli(buton, onayYazi, is) {
  const ilk = buton.textContent;
  buton.addEventListener("click", () => {
    if (buton.dataset.onay) { is(); return; }
    buton.dataset.onay = "1"; buton.textContent = onayYazi;
    setTimeout(() => { delete buton.dataset.onay; buton.textContent = ilk; }, 4000);
  });
}

function seansKaydet(hb) {
  const v = takipOku(), g = v.program.gunler[takipGun];
  const hareketler = g.hareketler.map((h, i) => {
    const setler = [];
    $$(`#seans-form input[data-h="${i}"][data-alan="tekrar"]`).forEach(t => {
      const k = t.dataset.s, kg = $(`#seans-form input[data-h="${i}"][data-s="${k}"][data-alan="kg"]`).value;
      const tekrar = Number(t.value);
      if (t.value !== "" && tekrar > 0) setler.push({ kg: kg === "" ? 0 : Math.max(0, Number(kg)), tekrar: Math.round(tekrar) });
    });
    return { ad: h.ad, tekrar: h.tekrar, setler };
  }).filter(h => h.setler.length);
  if (!hareketler.length) {
    $("#seans-durum").className = "hata";
    $("#seans-durum").textContent = "En az bir set için tekrar sayısını yaz.";
    return;
  }
  v.seanslar.push({ id: Date.now(), tarih: yerelTarih(), gun: takipGun, dongu: hb.dongu, hafta: hb.hafta, rir: hb.rir,
                    deload: hb.deload, hareketler });
  const kaydedildi = takipYaz(v);
  const setSay = hareketler.reduce((t, h) => t + h.setler.length, 0);
  takipGun = (takipGun + 1) % v.program.gunler.length;
  takipCiz(kaydedildi ? `Kaydedildi: ${hareketler.length} hareket, ${setSay} set. Sıradaki gün açıldı.`
    : "Bu tarayıcı kayıt tutmaya izin vermiyor; sayfa kapanınca kayıt kaybolur. Yedeği indir.");
  $("#takip").scrollIntoView({ behavior: hareketAz ? "auto" : "smooth" });
}

function disaAktar() {
  const blob = new Blob([JSON.stringify(takipOku(), null, 1)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob); a.download = `atafit-takip-${yerelTarih()}.json`;
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

// Yedek dosyası dışarıdan gelir: yalnızca beklenen alanlar, beklenen türde ve aralıkta alınır, gerisi atılır.
// Böylece hazırlanmış bir dosya sayfaya HTML ya da kod sokamaz.
function yedekTemizle(v) {
  const hata = () => { throw new Error("Bu dosya bir AtaFit takip yedeği değil ya da bozuk"); };
  const nesne = x => (x && typeof x === "object" && !Array.isArray(x) ? x : hata());
  const metin = (x, n = 120) => (typeof x === "string" && x.length <= n ? x : hata());
  const sayi = (x, en, ek, tam = false) =>
    (typeof x === "number" && Number.isFinite(x) && x >= en && x <= ek && (!tam || Number.isInteger(x)) ? x : hata());
  const dizi = (x, n) => (Array.isArray(x) && x.length <= n ? x : hata());
  const tarih = x => (typeof x === "string" && /^\d{4}-\d{2}-\d{2}$/.test(x) && !isNaN(Date.parse(x)) ? x : hata());
  const secimli = (x, f) => (x === undefined || x === null ? undefined : f(x));
  // Profil yalnızca program yenilemede motora girer: sayı, kısa metin, mantıksal değer ve bunlardan oluşan liste/nesne
  const sade = (x, d = 0) => {
    if (x === null || typeof x === "boolean") return x;
    if (typeof x === "number") return Number.isFinite(x) ? x : hata();
    if (typeof x === "string") return metin(x, 200);
    if (d < 3 && Array.isArray(x)) return dizi(x, 50).map(y => sade(y, d + 1));
    if (d < 3 && typeof x === "object") {
      const g = Object.entries(x); if (g.length > 60) hata();
      return Object.fromEntries(g.map(([k, y]) => [metin(k, 40), sade(y, d + 1)]));
    }
    return hata();
  };
  nesne(v);
  const seanslar = dizi(v.seanslar, 5000).map(s => (nesne(s), {
    id: secimli(s.id, x => sayi(x, 0, 1e15, true)), tarih: tarih(s.tarih), gun: sayi(s.gun, 0, 9, true),
    dongu: secimli(s.dongu, x => sayi(x, 1, 1000, true)), hafta: secimli(s.hafta, x => sayi(x, 1, 5, true)),
    rir: secimli(s.rir, x => sayi(x, 0, 5, true)), deload: s.deload === true,
    hareketler: dizi(s.hareketler, 30).map(h => (nesne(h), {
      ad: metin(h.ad), tekrar: secimli(h.tekrar, x => metin(x, 40)),
      setler: dizi(h.setler, 20).map(x => (nesne(x), { kg: sayi(x.kg, 0, 1000), tekrar: sayi(x.tekrar, 0, 100, true) })),
    })),
  }));
  let program = null;
  if (v.program !== null) {
    const p = nesne(v.program);
    program = {
      hedef: secimli(p.hedef, x => metin(x, 40)), seviye: secimli(p.seviye, x => sayi(x, 1, 3, true)),
      mezosiklus: dizi(p.mezosiklus, 5).length === 5 ? p.mezosiklus.map(m => (nesne(m), {
        hafta: secimli(m.hafta, x => sayi(x, 1, 5, true)), ad: metin(m.ad), aciklama: secimli(m.aciklama, x => metin(x, 400)),
        rir: sayi(m.rir, 0, 5, true), deload: m.deload === true,
      })) : hata(),
      baslangic: tarih(p.baslangic), seans: secimli(p.seans, x => sayi(x, 1, 7, true)),
      profil: p.profil === null ? null : secimli(p.profil, x => sade(nesne(x))), dongu: secimli(p.dongu, x => sayi(x, 1, 1000, true)),
      // kendi programı: kişinin girdiği bilgiler (Programımı düzenle'de geri gelir)
      kaynak: secimli(p.kaynak, x => (x === "kendi" ? x : hata())),
      bilgi: secimli(p.bilgi, x => (nesne(x), {
        deneyim: secimli(x.deneyim, y => sayi(y, 0, 60)), hedef: secimli(x.hedef, y => metin(y, 40)),
        seans_dk: secimli(x.seans_dk, y => sayi(y, 20, 180, true)), seans_set: secimli(x.seans_set, y => sayi(y, 6, 40, true)),
        kacinilan: dizi(x.kacinilan ?? [], 60).map(y => metin(y, 40)),
      })),
      oncelik: dizi(p.oncelik ?? [], 10).map(x => metin(x, 40)),
      gunler: (dizi(p.gunler, 7).length ? p.gunler : hata()).map(g => (nesne(g), {
        gun: metin(g.gun, 60),
        hareketler: dizi(g.hareketler, 20).map(h => (nesne(h), {
          ad: metin(h.ad), set: sayi(h.set, 1, 10, true), tekrar: metin(h.tekrar, 40),
          dinlenme: secimli(h.dinlenme, x => metin(x, 40)) ?? "", superset: secimli(h.superset, x => metin(x, 10)) ?? "",
          benzer: secimli(h.benzer, x => metin(x)),
        })),
      })),
    };
  }
  // Haftalık yoklama ve değişiklik kayıtları (eski yedeklerde yok: boş liste)
  const bos = f => x => secimli(x, f) ?? null, biri = (...l) => x => (l.includes(x) ? x : hata());
  const yoklamalar = dizi(v.yoklamalar ?? [], 1000).map(y => (nesne(y), {
    hafta: tarih(y.hafta), donem: biri(1, 4)(y.donem ?? 1), atlandi: y.atlandi === true, haric: y.haric === true,
    uyku: bos(biri(0, 1, 2, 3))(y.uyku), stres: bos(biri(1, 2, 3, 4, 5))(y.stres), yorgunluk: bos(biri(1, 2, 3, 4, 5))(y.yorgunluk),
    kilo_yon: bos(biri("ver", "koru", "al"))(y.kilo_yon), rir: bos(biri(0, 1, 2))(y.rir), kilo: bos(x => sayi(x, 30, 300))(y.kilo),
  }));
  const mudahaleler = dizi(v.mudahaleler ?? [], 50).map(x => (nesne(x), {
    tarih: tarih(x.tarih), neden: /^[a-z_]{1,20}$/.test(metin(x.neden)) ? x.neden : hata(), hareket: bos(y => metin(y))(x.hareket),
    ozet: dizi(x.ozet ?? [], 20).map(y => metin(y, 200)), kapali: x.kapali === true,
  }));
  // program değişince eski seanslar başka güne ait kalabilir (gün 9: programda olmayan gün); yedek yine yüklenir
  return { program, seanslar, yoklamalar, mudahaleler, uyari_gizle: secimli(v.uyari_gizle, tarih) };
}

async function iceAktar(e) {
  const dosya = e.target.files[0], sonuc = $("#takip-ice-sonuc");
  if (!dosya) return;
  try {
    if (dosya.size > 5_000_000) throw new Error("Dosya çok büyük");
    let ham;
    try { ham = JSON.parse(await dosya.text()); } catch { throw new Error("Bu dosya bir AtaFit takip yedeği değil"); }
    const v = yedekTemizle(ham);
    takipYaz(v); takipGun = null; teshisDurum = null; yoklamaTaslak = {};
    takipCiz(`Yedek yüklendi: ${v.seanslar.length} seans.`);
  } catch (err) {
    sonuc.textContent = `Yüklenemedi: ${err.message}.`;
  }
}

/* ------------------------------------------------ uygulama olarak yükleme (PWA) */
if ("serviceWorker" in navigator && location.protocol !== "file:") {
  window.addEventListener("load", () => navigator.serviceWorker.register("sw.js").catch(() => {}));
}
let kurulumIstegi = null;
window.addEventListener("beforeinstallprompt", e => {
  e.preventDefault(); kurulumIstegi = e; $("#kur").hidden = false;
});
$("#kur").addEventListener("click", async () => {
  if (!kurulumIstegi) return;
  kurulumIstegi.prompt();
  await kurulumIstegi.userChoice.catch(() => null);
  kurulumIstegi = null; $("#kur").hidden = true;
});
window.addEventListener("appinstalled", () => { $("#kur").hidden = true; });


yagModu();
ilerlemeCiz(1);
sayfaGoster(location.hash.slice(1) || "asistan", false);
