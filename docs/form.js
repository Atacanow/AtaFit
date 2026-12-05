/* AtaFit hareket gösterimi: yandan görünen çubuk figür.
   Figür iki kemikli ters kinematikle kurulur: ayak ve el hedefleri verilir, diz ve dirsek bu hedeflere
   göre hesaplanır. Böylece ayaklar yerde, eller çubukta kalır ve uzuv boyları hiç değişmez.
   Veri (pozlar, ipuçları, kaynaklar) Python tarafındaki atafit/form.py dosyasından, veri/atafit.json ile gelir.
   Bu dosya yalnızca çizer; tests/test_atafit.py aynı noktaları Python'la karşılaştırır. */
(function (kok) {
  "use strict";

  const L = { govde: 34, uyluk: 29, kaval: 29, ust: 19, on: 18, ayak: 11, bas: 6.5, boyun: 5, el: 7 };
  const rad = d => d * Math.PI / 180;
  const yon = d => [Math.sin(rad(d)), Math.cos(rad(d))];   // 0 derece aşağı, 90 sağ, 180 yukarı, 270 sol

  // İki kemikli uzuv: A'dan B'ye uzanır, ortadaki eklem (diz ya da dirsek) taraf işaretine göre bükülür.
  function ik(A, B, l1, l2, taraf) {
    const dx = B[0] - A[0], dy = B[1] - A[1], d = Math.hypot(dx, dy) || 1e-9;
    const dd = Math.min(l1 + l2 - 0.01, Math.max(Math.abs(l1 - l2) + 0.01, d));
    const ux = dx / d, uy = dy / d;
    const a = (l1 * l1 - l2 * l2 + dd * dd) / (2 * dd), h = Math.sqrt(Math.max(l1 * l1 - a * a, 0));
    return {
      orta: [A[0] + ux * a + taraf * h * uy, A[1] + uy * a - taraf * h * ux],
      uc: [A[0] + ux * dd, A[1] + uy * dd], fark: d - dd,
    };
  }

  // Bir pozdan bütün eklem noktaları. Bacak: ayak hedefi (an) ya da uyluk/kaval açıları (h, s).
  // Kol: el hedefi (w mutlak, wr omuza göre) ya da üst kol/ön kol açıları (a, f); duz=1 ise kol düz ve kısalmış çizilir
  // (yandan bakınca kolun yan düzlemde hareketi). ke verilirse bileğin ucunda 7 birimlik el vardır.
  function iskelet(p) {
    const t = yon(p.t), omuz = [p.p[0] + L.govde * t[0], p.p[1] + L.govde * t[1]];
    const b = yon(p.t + (p.hd || 0));
    let diz, ayak, fark_bacak = 0;
    if (p.h != null) {
      const h = yon(p.h), s = yon(p.s);
      diz = [p.p[0] + L.uyluk * h[0], p.p[1] + L.uyluk * h[1]];
      ayak = [diz[0] + L.kaval * s[0], diz[1] + L.kaval * s[1]];
    } else { const k = ik(p.p, p.an, L.uyluk, L.kaval, p.kb); diz = k.orta; ayak = k.uc; fark_bacak = k.fark; }
    let diz2 = null, ayak2 = null;
    if (p.an2) { const k = ik(p.p, p.an2, L.uyluk, L.kaval, p.kb2 == null ? p.kb : p.kb2); diz2 = k.orta; ayak2 = k.uc; }
    let dirsek, bilek, fark_kol = 0;
    if (p.a != null) {
      const a = yon(p.a), f = yon(p.f);
      dirsek = [omuz[0] + L.ust * a[0], omuz[1] + L.ust * a[1]];
      bilek = [dirsek[0] + L.on * f[0], dirsek[1] + L.on * f[1]];
    } else {
      const hedef = p.w || [omuz[0] + p.wr[0], omuz[1] + p.wr[1]];
      if (p.duz) {
        const o = L.ust / (L.ust + L.on);
        dirsek = [omuz[0] + (hedef[0] - omuz[0]) * o, omuz[1] + (hedef[1] - omuz[1]) * o]; bilek = hedef;
      } else { const k = ik(omuz, hedef, L.ust, L.on, p.eb); dirsek = k.orta; bilek = k.uc; fark_kol = k.fark; }
    }
    const e = p.ke == null ? null : yon(p.ke);
    const el = e ? [bilek[0] + L.el * e[0], bilek[1] + L.el * e[1]] : bilek;
    const ft = yon(p.ft == null ? 90 : p.ft), ft2 = yon(p.ft2 == null ? 90 : p.ft2);
    return {
      kalca: p.p, omuz, boyun: [omuz[0] + L.boyun * b[0], omuz[1] + L.boyun * b[1]],
      bas: [omuz[0] + (L.boyun + L.bas) * b[0], omuz[1] + (L.boyun + L.bas) * b[1]],
      diz, ayak, parmak: [ayak[0] + L.ayak * ft[0], ayak[1] + L.ayak * ft[1]],
      diz2, ayak2, parmak2: ayak2 && [ayak2[0] + L.ayak * ft2[0], ayak2[1] + L.ayak * ft2[1]],
      dirsek, bilek, el, fark_bacak, fark_kol,
    };
  }

  // Önden görünüş: yan düzlemde (yana açma) hareket eden kollar yandan bakınca görünmez, bu yüzden üç hareket önden çizilir.
  // u, f: sağ üst kol ve ön kolun açısı (0 aşağı, 90 yana, 180 yukarı); sol kol aynadaki karşılığıdır.
  function onIskelet(p) {
    const cx = p.cx || 100, sw = p.sw || 11, fw = p.fw == null ? 8 : p.fw;
    const R = [cx + sw, p.ys], Lk = [cx - sw, p.ys], u = yon(p.u), f = yon(p.f);
    const eR = [R[0] + L.ust * u[0], R[1] + L.ust * u[1]], wR = [eR[0] + L.on * f[0], eR[1] + L.on * f[1]];
    const ay = x => [2 * cx - x[0], x[1]], yat = p.tur === "yatay", egik = p.tur === "egik";
    return {
      on: true, yat, bas: egik ? [cx, p.ys + 4] : [cx, p.ys - L.boyun - L.bas - (yat ? 2 : 0)],
      boyun: egik ? [cx, p.ys] : [cx, p.ys - L.boyun],
      omuz: R, omuz2: Lk, kalca: [cx, p.yp],
      ayak: yat ? null : [cx + fw, 146], ayak2: yat ? null : [cx - fw, 146],
      dirsek: eR, dirsek2: ay(eR), bilek: wR, bilek2: ay(wR), el: wR, el2: ay(wR),
    };
  }

  // İki poz arasında ara değer (sayılar ve [x, y] çiftleri); taraf işaretleri sabit kalır
  function karistir(a, b, u) {
    const o = {};
    for (const k of Object.keys(a)) {
      const x = a[k], y = b[k] == null ? x : b[k];
      if (typeof x === "string") { o[k] = x; continue; }
      o[k] = Array.isArray(x) ? [x[0] + (y[0] - x[0]) * u, x[1] + (y[1] - x[1]) * u]
        : ["kb", "eb", "kb2", "duz"].includes(k) ? x : x + (y - x) * u;
    }
    return o;
  }
  const yumusat = u => u * u * (3 - 2 * u);

  /* ------------------------------------------------ çizim */
  const f = v => (Math.round(v * 10) / 10).toString();
  const cizgi = (a, b, sinif) => `<line class="${sinif}" x1="${f(a[0])}" y1="${f(a[1])}" x2="${f(b[0])}" y2="${f(b[1])}"/>`;

  function figur(n, sinif = "f-uzuv") {
    if (n.on) {
      const g = n.yat ? cizgi(n.omuz2, n.omuz, sinif + " f-govde") : cizgi(n.boyun, n.kalca, sinif + " f-govde")
        + cizgi(n.omuz2, n.omuz, sinif) + cizgi([n.kalca[0] - 4, n.kalca[1]], n.ayak2, sinif) + cizgi([n.kalca[0] + 4, n.kalca[1]], n.ayak, sinif);
      return g + `<circle class="${sinif} f-bas" cx="${f(n.bas[0])}" cy="${f(n.bas[1])}" r="${L.bas}"/>`
        + cizgi(n.omuz, n.dirsek, sinif + " f-kol") + cizgi(n.dirsek, n.bilek, sinif + " f-kol")
        + cizgi(n.omuz2, n.dirsek2, sinif + " f-kol") + cizgi(n.dirsek2, n.bilek2, sinif + " f-kol");
    }
    return (n.diz2 ? cizgi(n.kalca, n.diz2, sinif + " f-arka") + cizgi(n.diz2, n.ayak2, sinif + " f-arka") + cizgi(n.ayak2, n.parmak2, sinif + " f-arka") : "")
      + cizgi(n.kalca, n.diz, sinif) + cizgi(n.diz, n.ayak, sinif) + cizgi(n.ayak, n.parmak, sinif)
      + cizgi(n.kalca, n.omuz, sinif + " f-govde") + cizgi(n.omuz, n.boyun, sinif)
      + `<circle class="${sinif} f-bas" cx="${f(n.bas[0])}" cy="${f(n.bas[1])}" r="${L.bas}"/>`
      + cizgi(n.omuz, n.dirsek, sinif + " f-kol") + cizgi(n.dirsek, n.bilek, sinif + " f-kol")
      + (n.el !== n.bilek ? cizgi(n.bilek, n.el, sinif + " f-kol") : "");
  }

  function mobilya(liste) {
    return (liste || []).map(m => {
      if (m[0] === "c") return `<line class="f-mobilya" x1="${m[1]}" y1="${m[2]}" x2="${m[3]}" y2="${m[4]}"/>`;
      if (m[0] === "m") return `<line class="f-minder-cizgi" x1="${m[1]}" y1="${m[2]}" x2="${m[3]}" y2="${m[4]}"/>`;
      if (m[0] === "k") return `<rect class="f-minder" x="${m[1]}" y="${m[2]}" width="${m[3]}" height="${m[4]}" rx="2.5"/>`;
      if (m[0] === "o") return `<circle class="f-mobilya f-bosluk" cx="${m[1]}" cy="${m[2]}" r="${m[3]}"/>`;
      return "";
    }).join("");
  }

  function agirlik(h, n) {
    const ek = h.agirlik;
    let s = "";
    if (h.kablo) s += `<line class="f-kablo" x1="${h.kablo[0]}" y1="${h.kablo[1]}" x2="${f(n.el[0])}" y2="${f(n.el[1])}"/>`;
    if (ek === "halter") s += `<circle class="f-plaka" cx="${f(n.el[0])}" cy="${f(n.el[1])}" r="9"/><circle class="f-bar" cx="${f(n.el[0])}" cy="${f(n.el[1])}" r="2"/>`;
    else if (ek === "ez") s += `<circle class="f-ez" cx="${f(n.el[0])}" cy="${f(n.el[1])}" r="5"/>`;
    else if (ek === "dambil") s += `<circle class="f-dambil" cx="${f(n.el[0])}" cy="${f(n.el[1])}" r="4.6"/>`
      + (n.el2 ? `<circle class="f-dambil" cx="${f(n.el2[0])}" cy="${f(n.el2[1])}" r="4.6"/>` : "");
    else if (ek === "tutamak") s += `<circle class="f-tutamak" cx="${f(n.el[0])}" cy="${f(n.el[1])}" r="3"/>`;
    if (h.ayaklik) {                                           // pres makineleri: ayağın dayandığı plaka
      const dx = n.ayak[0] - n.kalca[0], dy = n.ayak[1] - n.kalca[1], d = Math.hypot(dx, dy) || 1;
      const bx = n.ayak[0] + dx / d * 7, by = n.ayak[1] + dy / d * 7, dik = [-dy / d, dx / d];
      s += `<line class="f-ayaklik" x1="${f(bx + dik[0] * 15)}" y1="${f(by + dik[1] * 15)}" x2="${f(bx - dik[0] * 15)}" y2="${f(by - dik[1] * 15)}"/>`;
    }
    return s;
  }

  // Hareketin u anındaki (0 başlangıç, 1 bitiş) SVG içeriği
  function ciz(h, u, hayalet = true) {
    const A = h.baslangic, B = h.bitis, ik_ = A.on ? onIskelet : iskelet;
    const n = ik_(karistir(A, B, yumusat(Math.min(1, Math.max(0, u)))));
    const hay = hayalet ? `<g class="f-hayalet">${figur(ik_(A), "f-hay")}${figur(ik_(B), "f-hay")}</g>` : "";
    return `<line class="f-zemin" x1="0" y1="150" x2="240" y2="150"/>${mobilya(h.mobilya)}${hay}${figur(n)}${agirlik(h, n)}`;
  }

  const SVG = (icerik, ad) => `<svg class="form-svg" viewBox="0 0 240 160" role="img" aria-label="${ad}">${icerik}</svg>`;

  /* ------------------------------------------------ oynatıcı */
  // Bir bekleme, gidiş, bekleme, dönüş döngüsü; kaydırıcıyla elle de gezilebilir.
  const SURE = { bekle: 0.5, git: 1.7, don: 1.7 };
  const TUR = SURE.bekle * 2 + SURE.git + SURE.don;

  function konum(sn) {
    let t = sn % TUR;
    if (t < SURE.bekle) return 0;
    t -= SURE.bekle;
    if (t < SURE.git) return t / SURE.git;
    t -= SURE.git;
    if (t < SURE.bekle) return 1;
    return 1 - (t - SURE.bekle) / SURE.don;
  }

  function oynatici(kutu, h, ad, azHareket) {
    const svg = kutu.querySelector(".form-sahne"), kay = kutu.querySelector(".form-kay"), dugme = kutu.querySelector(".form-oyna");
    let calisiyor = !azHareket, t0 = null, bekleyen = 0, u = 0;
    const yaz = () => { svg.innerHTML = SVG(ciz(h, u), ad); kay.value = Math.round(u * 100); };
    const kare = zaman => {
      if (!kutu.isConnected || !kutu.getClientRects().length) return;   // pencere kapandıysa döngüyü bırak
      if (calisiyor) {
        if (t0 == null) t0 = zaman - bekleyen;
        u = konum((zaman - t0) / 1000); yaz();
        requestAnimationFrame(kare);
      }
    };
    const oyna = ac => {
      calisiyor = ac;
      dugme.textContent = ac ? "Durdur" : "Oynat";
      dugme.setAttribute("aria-pressed", ac);
      if (ac) { t0 = null; bekleyen = 0; requestAnimationFrame(kare); }
    };
    kay.addEventListener("input", () => { if (calisiyor) oyna(false); u = kay.value / 100; yaz(); });
    dugme.addEventListener("click", () => oyna(!calisiyor));
    yaz(); oyna(calisiyor);
  }

  const disa = { L, ik, iskelet, onIskelet, karistir, ciz, SVG, oynatici, konum };
  if (typeof module !== "undefined" && module.exports) module.exports = disa;
  else kok.AtaFitForm = disa;
})(typeof window !== "undefined" ? window : globalThis);
