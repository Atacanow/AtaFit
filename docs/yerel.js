/* AtaFit tarayıcı motoru: raporu tarayıcıda üretir (site sunucusuzdur).
   Model katsayıları ve kurallar Python tarafında üretilen veri/atafit.json dosyasından gelir
   (python -m atafit.web_paketi). Hesaplar atafit/ paketindeki Python koduyla birebir aynıdır;
   tests/test_atafit.py bunu yüzlerce profil üzerinde karşılaştırır. */
(function (kok) {
  "use strict";

  function motor(paket) {
    const M = paket.model, K = paket.kurallar, D = K.denetim, B = K.bilim;
    const SEVIYE_ADLARI = { 1: "1-Başlangıç", 2: "2-Orta", 3: "3-İleri" };
    const erkekMi = c => /^[em]/i.test(String(c).trim());
    const yuvarla = (x, adim = 1) => Math.floor(x / adim + 0.5) * adim;
    const ondalik = (x, b) => Math.floor(x * 10 ** b + 0.5) / 10 ** b;
    const kacisRe = s => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

    /* ---------- lojistik regresyon (StandardScaler + OneHot + softmax) ---------- */
    function seviyeTahmin(p) {
      const ham = {
        yas: p.yas, cinsiyet: erkekMi(p.cinsiyet) ? "Male" : "Female", kilo: p.kilo, boy: p.boy_cm / 100,
        bmi: p.kilo / (p.boy_cm / 100) ** 2, yag_orani: p.yag_orani, dinlenik_nabiz: p.dinlenik_nabiz,
        haftalik_gun: p.haftalik_gun, su: p.su, spor_yili: p.spor_yili, dinlenme_sn: p.dinlenme_sn,
      };
      const x = M.sayisal.map((ad, i) => (ham[ad] - M.ortalama[i]) / M.olcek[i]);
      M.kategorik.forEach(k => k.kategoriler.forEach(deger => x.push(ham[k.ad] === deger ? 1 : 0)));
      const z = M.katsayi.map((w, i) => w.reduce((t, wi, j) => t + wi * x[j], M.sabit[i]));
      const enBuyuk = Math.max(...z), us = z.map(v => Math.exp(v - enBuyuk)), top = us.reduce((a, b) => a + b, 0);
      const olas = us.map(v => v / top);
      const modelSeviye = M.siniflar[olas.indexOf(Math.max(...olas))];
      const yil = p.spor_yili, tavan = yil < 1 ? 1 : yil < 3 ? 2 : 3;
      const olasiliklar = {};
      M.siniflar.forEach((s, i) => { olasiliklar[SEVIYE_ADLARI[s]] = Math.round(olas[i] * 1e4) / 1e4; });
      return { olasiliklar, model_seviye: modelSeviye, deneyim_tavani: tavan, seviye: Math.min(modelSeviye, tavan),
               model_surumu: M.surum + " (tarayıcı)" };
    }

    /* ---------- kan (atafit/kan.py) ---------- */
    const SAYI = "(\\d+(?:[.,]\\d+)?)";
    const sayi = s => parseFloat(s.replace(",", "."));
    const HARF = { "ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u", "â": "a", "î": "i", "û": "u" };
    const katla = m => m.replace(/İ/g, "i").replace(/I/g, "ı").toLowerCase()
      .replace(/[çğıöşüâîû]/g, c => HARF[c]).replace(/μ/g, "µ");
    const desen = ifade => "(?<![a-z0-9])" + kacisRe(katla(ifade)) + "(?![a-z0-9])";
    const KANONIK = Object.fromEntries(Object.entries(K.kan_referans).map(([k, r]) => [k, new Set([r.birim.toLowerCase(), "%"])]));

    function satirTesti(satir) {
      const k = katla(satir);
      let enIyi = null;
      for (const [anahtar, ref] of Object.entries(K.kan_referans)) {
        if (ref.haric.some(h => new RegExp(desen(h)).test(k))) continue;
        for (const ifade of ref.alias) {
          const re = new RegExp(desen(ifade), "g");
          let m;
          while ((m = re.exec(k)) !== null) {
            const aday = [ifade.length, -m.index, anahtar, m.index + m[0].length];
            if (!enIyi || aday[0] > enIyi[0] || (aday[0] === enIyi[0] && aday[1] > enIyi[1])) enIyi = aday;
          }
        }
      }
      return enIyi ? [enIyi[2], enIyi[3]] : null;
    }

    function kanMetnindenOku(metin, cinsiyet = null) {
      const bulunan = {};
      for (const satir of metin.split(/\r?\n/)) {
        const bulgu = satirTesti(satir);
        if (!bulgu || bulgu[0] in bulunan) continue;
        const [anahtar, son] = bulgu, ref = K.kan_referans[anahtar];
        const kalan = katla(satir).slice(son).replace(/\([^)]*\)/g, " ");
        const d = new RegExp(SAYI).exec(kalan);
        if (!d) continue;
        let deger = sayi(d[1]);
        const sonrasi = kalan.slice(d.index + d[0].length);
        const birim = /^\s*[*hl]?\s*([a-zµ%/0-9^.]+)/.exec(sonrasi);
        const birimAd = birim ? birim[1].replace(/\.+$/, "") : null;
        let carpan = birimAd !== null && birimAd in ref.birimler ? ref.birimler[birimAd] : null;
        if (carpan === null && ref.birimsiz && !(birimAd !== null && KANONIK[anahtar].has(birimAd))) {
          let [yon, esik, c] = ref.birimsiz;
          if (typeof esik === "object") esik = esik[cinsiyet == null ? "null" : (/^[em]/.test(katla(cinsiyet)) ? "erkek" : "kadin")];
          if (yon === "<" ? deger < esik : deger > esik) carpan = c;
        }
        if (carpan === "ifcc") deger = ondalik(deger / 10.929 + 2.15, 1);
        else if (carpan) deger = ondalik(deger * carpan, 3);
        const kayit = { deger };
        const r = new RegExp(SAYI + "\\s*-\\s*" + SAYI).exec(sonrasi);
        if (r && !carpan) kayit.lab_ref = [sayi(r[1]), sayi(r[2])];
        bulunan[anahtar] = kayit;
      }
      return bulunan;
    }

    function kanDegerlendir(degerler, cinsiyet) {
      const cins = /^e/i.test(cinsiyet) ? "erkek" : "kadin";
      const sonuclar = [];
      for (const [anahtar, v0] of Object.entries(degerler)) {
        const ref = K.kan_referans[anahtar];
        if (!ref) continue;
        const v = typeof v0 === "object" ? v0 : { deger: v0 };
        const [alt, ust] = ref.kanit_esik ? ref[cins] : (v.lab_ref || ref[cins]);
        let durum = "✔ Normal", bilgi = null;
        if (alt != null && v.deger < alt) { durum = "⬇ Düşük"; bilgi = ref.dusuk; }
        else if (ust != null && v.deger > ust) { durum = "⬆ Yüksek"; bilgi = ref.yuksek; }
        sonuclar.push({ Test: ref.ad, "Değer": `${v.deger} ${ref.birim}`, Referans: `${alt ?? ""} – ${ust ?? ""}`.trim(),
                        Durum: durum, "Branş": bilgi ? bilgi[0] : "–", Not: bilgi ? bilgi[1] : "",
                        Kaynak: bilgi ? ref.kaynak : [] });
      }
      const eksik = K.onerilen_panel.filter(k => !(k in degerler)).map(k => K.kan_referans[k].ad);
      return { sonuclar, eksik };
    }

    /* ---------- yağ oranı ---------- */
    function yagNavy(cinsiyet, boy, boyun, bel, kalca) {
      if (erkekMi(cinsiyet)) return 495 / (1.0324 - 0.19077 * Math.log10(bel - boyun) + 0.15456 * Math.log10(boy)) - 450;
      if (kalca == null) throw new Error("Kadınlar için kalça ölçüsü gerekli.");
      return 495 / (1.29579 - 0.35004 * Math.log10(bel + kalca - boyun) + 0.221 * Math.log10(boy)) - 450;
    }
    function yagKategorisi(cinsiyet, yag) {
      const s = erkekMi(cinsiyet)
        ? [[5, "Esansiyel yağ"], [13, "Atletik"], [17, "Fitness"], [24, "Ortalama"], [999, "Yüksek"]]
        : [[13, "Esansiyel yağ"], [20, "Atletik"], [24, "Fitness"], [31, "Ortalama"], [999, "Yüksek"]];
      return s.find(([sinir]) => yag <= sinir)[1];
    }

    /* ---------- denetim (atafit/denetim.py) ---------- */
    const sayilar = m => (String(m).match(/\d+(?:[.,]\d+)?/g) || []).map(x => parseFloat(x.replace(",", ".")));
    const sn = m => { const s = sayilar(m); return s.length ? s[0] * (String(m).includes("dk") ? 60 : 1) : null; };
    const ortaSn = m => { const s = sayilar(m); return s.length ? s.reduce((a, b) => a + b, 0) / s.length * (String(m).includes("dk") ? 60 : 1) : 0; };
    const kasListesi = z => (z || []).flatMap(b => D.bolge_kas[b] || []);

    const sureUst = kisisel => (kisisel || {}).seans_dk || D.sure_ust;
    // Kullanıcının seçtiği seans başına en fazla set; seçmediyse yeni başlayanda 22, sonra 17 (denetim.py seans_set_ust)
    const seansSetUst = (kisisel, seviye = null) => (kisisel || {}).seans_set || (seviye === 1 ? D.baslangic_seans_set_ust : D.seans_set_ust);
    // koruma: öncelikli olmayan kaslarda alt hedef en çok koruma_alt olur
    function hedefAraligi(seviye, gunSayisi, zayif, kisisel = null, donguGun = D.dongu_gun, koruma = false) {
      let [alt, ust] = D.hedef_hacim[String(seviye)];
      if (String(gunSayisi) in D.gun_kisiti) alt = Math.min(alt, D.gun_kisiti[String(gunSayisi)]);
      const karinAlt = D.karin_alt[String(gunSayisi)] ?? 5, zayifEkAlt = D.zayif_ek[String(gunSayisi)] ?? 2;
      let karin = karinAlt, zayifEk = zayifEkAlt;
      const dk = (kisisel || {}).seans_dk, tavan = (kisisel || {}).set_tavani;
      if (dk && dk < D.sure_ust) {
        alt = Math.min(alt, Math.trunc(alt * dk / D.sure_ust));
        karin = Math.trunc(karinAlt * dk / D.sure_ust);
        zayifEk = Math.trunc(zayifEkAlt * dk / D.sure_ust);
      }
      // seçilen seans set tavanı, seviyenin varsayılan tavanına (yeni başlayanda 22, sonra 17) oranla küçültür
      const ss = (kisisel || {}).seans_set, taban = seansSetUst(null, seviye);
      if (ss && ss < taban) {
        alt = Math.min(alt, Math.trunc(alt * ss / taban));
        karin = Math.trunc(karin * ss / taban);
        zayifEk = Math.trunc(zayifEk * ss / taban);
      }
      const zk = kasListesi(zayif), sonuc = {};
      const sigan = Math.floor(D.seans_ust * gunSayisi / donguGun);
      for (const k of D.kaslar) {
        let a = k === "karın" ? karin : alt, u = ust;
        if (zk.includes(k)) { a = Math.min(a + zayifEk, Math.max(sigan, a)); u = D.zayif_ust; }
        else if (koruma) a = Math.min(a, D.koruma_alt);
        if (tavan) { u = Math.min(u, tavan); a = Math.min(a, Math.max(tavan - 2, 2)); }
        sonuc[k] = [a, u];
      }
      return sonuc;
    }
    function seansHacmi(hareketler) {
      const seans = Object.fromEntries(D.kaslar.map(k => [k, 0]));
      for (const h of hareketler) {
        const kayit = D.kas_katki[h.Hareket];
        if (!kayit || h["Bölge"] === "kardiyo") continue;
        for (const [kas, katki] of Object.entries(kayit[1])) if (kas in seans) seans[kas] += katki * h.Set;
      }
      return seans;
    }
    function donguAraligi(seviye, seans, donguGun, zayif, kisisel = null, koruma = false) {
      const oran = donguGun / seans, h = hedefAraligi(seviye, seans, zayif, kisisel, donguGun, koruma);
      return Object.fromEntries(Object.entries(h).map(([k, [a, u]]) => [k, [a * oran, u * oran]]));
    }
    function hacimHesapla(gunler, seans = null) {
      const [haftalik, gunSayisi, seansEn, bilinmeyen] = donguHacmi(gunler);
      const oran = (seans || gunler.length) / Math.max(gunler.length, 1);
      const h = {}, g = {};
      for (const k of D.kaslar) { h[k] = haftalik[k] * oran; g[k] = Math.round(gunSayisi[k] * oran * 100) / 100; }
      return [h, g, seansEn, bilinmeyen];
    }
    function donguHacmi(gunler) {
      const haftalik = {}, gunSayisi = {}, seansEn = {};
      D.kaslar.forEach(k => { haftalik[k] = 0; gunSayisi[k] = 0; seansEn[k] = 0; });
      const bilinmeyen = gunler.flatMap(g => g.hareketler.filter(h => h["Bölge"] !== "kardiyo" && !(h.Hareket in D.kas_katki)).map(h => h.Hareket));
      for (const g of gunler) {
        const seans = seansHacmi(g.hareketler);
        for (const k of D.kaslar) {
          haftalik[k] += seans[k];
          if (seans[k] >= 1) gunSayisi[k] += 1;
          seansEn[k] = Math.max(seansEn[k], seans[k]);
        }
      }
      return [haftalik, gunSayisi, seansEn, bilinmeyen];
    }
    const setSuresi = h => (ortaSn(h.Dinlenme) + 40) / 60;
    const seansSeti = hareketler => hareketler.filter(h => h["Bölge"] !== "kardiyo").reduce((t, h) => t + h.Set, 0);
    function seansSuresi(hareketler) {
      let dk = 8.0;
      const isinan = new Set(), gruplar = new Map();
      for (const h of hareketler) {
        if (h["Bölge"] === "kardiyo") continue;
        const kayit = D.kas_katki[h.Hareket];
        if (kayit && kayit[0] === "cok" && ["squat", "itis_yatay", "kalca_mentese"].includes(kayit[2]) && !isinan.has(kayit[2])) {
          isinan.add(kayit[2]);
          dk += 3;
        }
        if (h["Süperset"]) {
          if (!gruplar.has(h["Süperset"])) gruplar.set(h["Süperset"], []);
          gruplar.get(h["Süperset"]).push(h);
        } else dk += h.Set * setSuresi(h);
      }
      for (const cift of gruplar.values()) {
        if (cift.length !== 2) { dk += cift.reduce((t, h) => t + h.Set * setSuresi(h), 0); continue; }
        const [a, b] = cift, ortak = Math.min(a.Set, b.Set);
        const dinlenme = Math.max(ortaSn(a.Dinlenme), ortaSn(b.Dinlenme));
        dk += ortak * (dinlenme + 80) / 60;
        const artan = a.Set > b.Set ? a : b;
        dk += (artan.Set - ortak) * setSuresi(artan);
      }
      return dk;
    }
    const g5 = x => String(yuvarla(x, 0.5));

    // Bir günün ağır kalıpları: makine ve hafif sürümler sayılmaz (denetim.py _agir_kaliplar)
    const agirKaliplar = hareketler => new Set(hareketler.filter(h => h.Hareket in D.kas_katki && h["Bölge"] !== "kardiyo"
      && D.kas_katki[h.Hareket][0] === "cok" && D.agir_kaliplar.includes(D.kas_katki[h.Hareket][2])
      && !D.agir_disi.includes(h.Hareket)).map(h => D.kas_katki[h.Hareket][2]));

    // Aynı ağır kalıp döngünün art arda iki gününde (son gün ilk günle de komşu) ve ağır deadlift haftada birden fazla
    // artArda false: seanslar arasında dinlenme günü var (kendi programı, haftada en çok 3), komşu günler karşılaştırılmaz;
    // tekGun true: tek günlük kendi programı haftada 4+ kez, gün kendisiyle komşu (site programında verilmez)
    function toparlanma(gunler, seans, artArda = true, tekGun = false) {
      const hatalar = [], n = gunler.length;
      if (n === 1 && tekGun)
        [...agirKaliplar(gunler[0].hareketler)].sort().forEach(k => hatalar.push(`${gunler[0].gun} art arda iki günde: ${D.kaliplar[k]}`));
      if (n > 1 && artArda)
        for (let i = 0; i < (n > 2 ? n : 1); i++) {
          const a = gunler[i], b = gunler[(i + 1) % n], kb = agirKaliplar(b.hareketler);
          [...agirKaliplar(a.hareketler)].filter(k => kb.has(k)).sort()
            .forEach(k => hatalar.push(`${a.gun} ve ${b.gun}: ${D.kaliplar[k]}`));
        }
      const deadlift = gunler.filter(g => g.hareketler.some(h => h.Hareket === "Deadlift")).length * seans / Math.max(n, 1);
      if (deadlift > 1 + 1e-9) hatalar.push(`deadlift haftada ${g5(deadlift)} kez`);
      return [!hatalar.length, hatalar.join("; ")];
    }

    function denetle(program, seviye, zayif) {
      const gunler = program.gunler, kisisel = program.kisisel || null, koruma = Boolean(program.koruma);
      const seans = program.gun_sayisi || gunler.length;
      const [haftalik, gunSayisi, seansEn, bilinmeyen] = hacimHesapla(gunler, seans);
      const aralik = hedefAraligi(seviye, seans, zayif, kisisel, gunler.length, koruma);
      const s = {}, eps = 1e-9;
      const eksik = D.kaslar.filter(k => haftalik[k] < aralik[k][0] - eps);
      const zayifKaslar = kasListesi(zayif);
      s.hacim_alt = [!eksik.length, eksik.map(k => `${k} ${g5(haftalik[k])}/${aralik[k][0]}`
        + (koruma && !zayifKaslar.includes(k) ? " (koruma)" : "")).join(", ")];
      const fazla = D.kaslar.filter(k => haftalik[k] > aralik[k][1] + eps);
      s.hacim_ust = [!fazla.length, fazla.map(k => `${k} ${g5(haftalik[k])}`).join(", ")];
      const dongude = donguHacmi(gunler)[1];
      const seyrek = D.kaslar.filter(k => dongude[k] < 1);
      s.frekans = [!seyrek.length, seyrek.map(k => `${k} döngüde yok`).join(", ")];
      const yogun = D.kaslar.filter(k => seansEn[k] > D.seans_ust);
      s.seans_hacmi = [!yogun.length, yogun.map(k => `${k} ${g5(seansEn[k])}`).join(", ")];
      const adlar = new Set(gunler.flatMap(g => g.hareketler.map(h => h.Hareket)));
      const uzunYok = D.uzun_zorunlu.filter(k => !D.uzun_pozisyon[k].some(a => adlar.has(a)));
      s.uzun_pozisyon = [!uzunYok.length, uzunYok.join(", ")];
      s.toparlanma = toparlanma(gunler, seans, program.art_arda !== false, program.art_arda === true);
      const siraHata = [];
      for (const g of gunler) {
        let tek = false;
        for (const h of g.hareketler) {
          const kayit = D.kas_katki[h.Hareket];
          if (!kayit || h["Bölge"] === "kardiyo") continue;
          const oncelikli = h["Bölge"].includes("⭐");
          if (kayit[0] === "tek" && !oncelikli) tek = true;
          else if (kayit[0] === "cok" && tek) siraHata.push(`${g.gun}: ${h.Hareket}`);
        }
      }
      s.siralama = [!siraHata.length, siraHata.slice(0, 3).join("; ")];
      const dinHata = [];
      for (const g of gunler) for (const h of g.hareketler) {
        const kayit = D.kas_katki[h.Hareket], x = sn(h.Dinlenme);
        if (!kayit || x === null) continue;
        if (x < 60 || (kayit[0] === "cok" && x < 120)) dinHata.push(`${h.Hareket} ${h.Dinlenme}`);
      }
      s.dinlenme = [!dinHata.length, [...new Set(dinHata)].sort().slice(0, 3).join("; ")];
      const oncHata = [];
      for (const b of zayif || []) {
        const kaslar = D.bolge_kas[b] || [];
        let basta = false;
        for (const g of gunler) {
          const ilkIki = g.hareketler.filter(h => h["Bölge"] !== "kardiyo").slice(0, 2);
          if (ilkIki.some(h => { const k = D.kas_katki[h.Hareket]; return k && kaslar.some(m => (k[1][m] || 0) >= 1); })) basta = true;
        }
        if (!basta) oncHata.push(`${b} seans başında değil`);
      }
      if (koruma) {
        for (const g of gunler) {
          const satirlar = g.hareketler.filter(h => h["Bölge"] !== "kardiyo");
          const diger = satirlar.filter(h => !h["Bölge"].includes("⭐")).map(h => h.Set);
          for (const h of satirlar)
            if (h["Bölge"].includes("⭐") && diger.length && h.Set < Math.max(...diger)) oncHata.push(`${g.gun}: ${h.Hareket} ${h.Set} set`);
        }
        for (const b of zayif || []) for (const kas of D.bolge_kas[b] || []) {
          const toplamlar = gunler.map(g => g.hareketler.filter(h => h["Bölge"] !== "kardiyo" && h.Hareket in D.kas_katki
            && (D.kas_katki[h.Hareket][1][kas] || 0) >= 1).reduce((t, h) => t + h.Set, 0));
          const enIyi = toplamlar.length ? Math.max(...toplamlar) : 0;
          if (enIyi < 3) oncHata.push(`${kas} en iyi seansta ${enIyi} doğrudan set`);
        }
      }
      s.oncelik = [!oncHata.length, oncHata.join("; ")];
      const kaliplar = new Set([...adlar].filter(a => a in D.kas_katki && D.kas_katki[a][2]).map(a => D.kas_katki[a][2]));
      // yeni başlayan makinede başlar; kalça menteşesi (RDL, deadlift) orta seviyede gelir
      const eksikKalip = Object.keys(D.kaliplar).filter(k => !kaliplar.has(k) && !(seviye === 1 && k === "kalca_mentese")).map(k => D.kaliplar[k]);
      s.temel = [!eksikKalip.length, eksikKalip.join(", ")];
      const sureler = gunler.map(g => [g.gun, seansSuresi(g.hareketler)]);
      const uzun = sureler.filter(([, dk]) => dk > sureUst(kisisel) + 1e-9).map(([ad, dk]) => `${ad} ${yuvarla(dk)} dk`);
      gunler.forEach(g => { if (seansSeti(g.hareketler) > seansSetUst(kisisel, seviye)) uzun.push(`${g.gun} ${seansSeti(g.hareketler)} set`); });
      s.sure = [!uzun.length, uzun.join("; ")];
      const mezo = program.mezosiklus || [];
      s.deload = [mezo.some(h => h.deload), mezo.length ? "" : "mezosiklus yok"];
      if (seviye === 1) {
        const h = [];
        if (seans > 3) h.push(`${seans} gün`);
        if (D.ana_kaslar.some(k => gunSayisi[k] === 0)) h.push("eksik kas");
        if (gunler.some(g => g.hareketler.some(x => x.Tekrar === "tükenişe kadar"))) h.push("tükenişe kadar set");
        s.baslangic = [!h.length, h.join(", ")];
      } else s.baslangic = [true, ""];
      const olcutler = D.olcutler.map(o => ({ id: o.id, ad: o.ad, gecti: Boolean(s[o.id][0]), detay: s[o.id][1], kaynak: o.kaynak }));
      return {
        olcutler, gecen: olcutler.filter(o => o.gecti).length, toplam: olcutler.length, tamam: olcutler.every(o => o.gecti),
        hacim: Object.fromEntries(D.kaslar.map(k => [k, yuvarla(haftalik[k], 0.5)])),
        gun: gunSayisi, hedef: D.hedef_hacim[String(seviye)].slice(),
        sure_dk: sureler.map(([, dk]) => yuvarla(dk)),
        bilinmeyen: [...new Set(bilinmeyen)].sort(),
      };
    }

    /* ---------- program (atafit/program.py) ---------- */
    const oge = o => Array.isArray(o) ? [o[0], o[1]] : [o, null];
    const cokMu = anahtar => K.cok_eklemli.includes(K.hareketler[anahtar][2]);

    // Yeni başlayanda 3 set alan hareket: kol, baldır ve karın dışındaki bölgeler (program.py _baslangic_ana)
    const baslangicAna = h => !K.baslangic_kucuk.includes(h["Bölge"].split(" ")[0]) && h["Bölge"] !== "kardiyo";

    function satir(anahtar, seviye, hedef, zayif, setSayisi = null, koruma = false) {
      let [ad, bolge, rol, kolay] = K.hareketler[anahtar];
      if (rol === "kardiyo") return { "Bölge": "kardiyo", Hareket: ad, Set: 1, Tekrar: "30 dk", Dinlenme: "–", "Süperset": "" };
      if (seviye === 1 && kolay) ad = kolay;
      // koruma açıkken öncelikli olmayan baldır ve karın da 2 set; yeni başlayan kol, baldır, karın dışındaki bölgelerde 3 set
      const ucSet = (K.uc_setlik.includes(anahtar) && (zayif.includes(bolge) || !koruma)) || (seviye === 1 && !K.baslangic_kucuk.includes(bolge));
      let setler = setSayisi || (ucSet ? 3 : 2);
      setler += zayif.includes(bolge) ? 1 : 0;
      const tekrar = K.tukenise_kadar.includes(anahtar) && seviye >= 2 ? "tükenişe kadar"
        : (seviye === 1 ? K.tekrar_baslangic : K.tekrar[hedef])[rol];
      return { "Bölge": bolge + (zayif.includes(bolge) ? " ⭐" : ""), Hareket: ad, Set: setler,
               Tekrar: tekrar, Dinlenme: K.dinlenme[hedef][rol], "Süperset": "" };
    }

    function dogrudan(anahtar, bolge) {
      const kayit = D.kas_katki[K.hareketler[anahtar][0]] || ["", {}, null];
      return (D.bolge_kas[bolge] || []).some(k => (kayit[1][k] || 0) >= 1);
    }

    // itertools.permutations ile aynı sıra
    function siralar(dizi) {
      if (dizi.length <= 1) return [dizi.slice()];
      const out = [];
      dizi.forEach((x, i) => siralar([...dizi.slice(0, i), ...dizi.slice(i + 1)]).forEach(p => out.push([x, ...p])));
      return out;
    }
    function oncelikSirasi(gunler, zayif) {
      // seçilme sırası bir bölgeyi açıkta bırakıyorsa bütün bölgeleri yerleştiren ilk sıra kullanılır
      const paylastir = sira => {
        const tasinan = gunler.map(() => []);
        let yerlesen = 0;
        for (const b of sira) {
          const adaylar = gunler.map((g, i) => i).filter(i =>
            gunler[i][1].some(o => K.hareketler[oge(o)[0]][1] === b) && tasinan[i].length < 2);
          if (!adaylar.length) continue;
          const i = adaylar.reduce((en, j) => (tasinan[j].length < tasinan[en].length ? j : en));
          const bolgede = gunler[i][1].filter(o => K.hareketler[oge(o)[0]][1] === b);
          const o = bolgede.find(x => dogrudan(oge(x)[0], b)) ?? bolgede[0];
          yerlesen += 1;
          if (!tasinan[i].includes(o)) tasinan[i].push(o);
        }
        return [yerlesen, tasinan];
      };
      let enIyi = null;
      for (const sira of siralar(zayif)) {
        const sonuc = paylastir(sira);
        if (enIyi === null || sonuc[0] > enIyi[0]) enIyi = sonuc;
      }
      const yer = o => zayif.indexOf(K.hareketler[oge(o)[0]][1]);
      const tasinan = enIyi[1].map(t => t.slice().sort((x, y) => yer(x) - yer(y)));
      return gunler.map(([ad, liste], i) => {
        const onde = tasinan[i];
        if (!onde.length) return [ad, liste];
        const cok = onde.filter(o => cokMu(oge(o)[0]));
        const tek = onde.filter(o => !cok.includes(o));
        const kalan = liste.filter(o => !onde.includes(o));
        if (!cok.length && tek.length === 1 && kalan.length && cokMu(oge(kalan[0])[0]))
          return [ad, [kalan[0], ...tek, ...kalan.slice(1)]];
        return [ad, [...cok, ...tek, ...kalan]];
      });
    }

    function anaKas(h) {
      const kayit = D.kas_katki[h.Hareket];
      if (!kayit) return null;
      const e = Object.entries(kayit[1]).find(([, c]) => c >= 1);
      return e ? e[0] : null;
    }
    function supersetAta(liste) {
      liste.forEach(h => { h["Süperset"] = ""; });
      let no = 0, i = 0;
      while (i < liste.length - 1) {
        const a = liste[i], b = liste[i + 1];
        const uygun = [a, b].every(h => (D.kas_katki[h.Hareket] || ["cok"])[0] === "tek" && !h["Bölge"].includes("⭐") && h["Bölge"] !== "kardiyo");
        if (uygun && anaKas(a) !== anaKas(b)) {
          no += 1;
          a["Süperset"] = b["Süperset"] = `S${no}`;
          i += 2;
        } else i += 1;
      }
      return liste;
    }

    // Sinir sistemi yükü: öncelikli (⭐) hareketler yerinde kalır, diğerleri yükü yüksekten düşüğe dizilir
    function yuk(h) {
      const ad = Object.keys(K.hareketler).find(a => K.hareketler[a][0] === h.Hareket)
        ?? Object.keys(K.hareketler).find(a => K.hareketler[a][3] === h.Hareket);
      return K.sinir_yuku[ad] ?? 2;
    }
    function yukeGore(liste, sabit) {
      const yerler = liste.map((h, i) => i).filter(i => !sabit(liste[i]));
      const sirali = yerler.map(i => liste[i]).map((h, i) => [-yuk(h), i, h]).sort((a, b) => a[0] - b[0] || a[1] - b[1]).map(x => x[2]);
      yerler.forEach((i, j) => { liste[i] = sirali[j]; });
    }
    // Yeniden eşleme bir süperseti bozup seansı süre sınırının (sinir, dk) üstüne taşıyorsa süperset çiftleri yerinde
    // kalır, yalnızca süpersetsiz hareketler sıralanır, çiftin içinde yükü yüksek olan öne geçer (program.py sinir_sirala)
    function sinirSirala(liste, sinir = null) {
      const once = [...liste], etiket = liste.map(h => h["Süperset"]);
      const onceSure = sinir === null ? null : seansSuresi(liste);
      yukeGore(liste, h => h["Bölge"].includes("⭐"));
      supersetAta(liste);
      if (sinir === null) return liste;
      const sure = seansSuresi(liste);
      if (sure <= sinir + 1e-9 || sure <= onceSure + 1e-9) return liste;
      once.forEach((h, i) => { liste[i] = h; h["Süperset"] = etiket[i]; });
      yukeGore(liste, h => h["Bölge"].includes("⭐") || Boolean(h["Süperset"]));
      for (let i = 0; i < liste.length - 1; i++) {
        const a = liste[i], b = liste[i + 1];
        if (a["Süperset"] && a["Süperset"] === b["Süperset"] && yuk(b) > yuk(a)) { liste[i] = b; liste[i + 1] = a; }
      }
      return liste;
    }

    // Hareket çıkarılırsa bir kas döngüde hiç doğrudan çalışmıyor ya da uzun pozisyon hareketi kalmıyorsa true
    function vazgecilmez(gunler, h) {
      const kayit = D.kas_katki[h.Hareket];
      if (!kayit) return false;
      const digerleri = gunler.flatMap(([, l]) => l).filter(x => x !== h);
      for (const [kas, c] of Object.entries(kayit[1])) {
        if (c >= 1 && !digerleri.some(x => ((D.kas_katki[x.Hareket] || ["", {}])[1][kas] || 0) >= 1)) return true;
      }
      return Object.values(D.uzun_pozisyon).some(adlar => adlar.includes(h.Hareket) && !digerleri.some(x => adlar.includes(x.Hareket)));
    }

    function durum(gunler) {
      const haftalik = Object.fromEntries(D.kaslar.map(k => [k, 0]));
      const seanslar = gunler.map(([, l]) => seansHacmi(l));
      for (const s of seanslar) for (const k of D.kaslar) haftalik[k] += s[k];
      return [haftalik, seanslar, gunler.map(([, l]) => seansSuresi(l))];
    }
    const kucukMu = (a, b) => { for (let i = 0; i < a.length; i++) { if (a[i] < b[i]) return true; if (a[i] > b[i]) return false; } return false; };

    /* Koruma açıkken hareketin set kesme aşaması (küçük olan önce kesilir); kesilemiyorsa null (program.py _koruma_asamasi).
       Öncelikli olmayan: 0 = 2'nin üstü, 1 = 2 → 1, 2 = 1 setlik tek eklemli çıkar.
       Öncelikli (⭐): 3 = 3'ün üstü, 4 = 3 → 2, 5 = 2 → 1, 6 = 1 setlik tek eklemli çıkar. 2, 5 ve 6 yalnızca zorunluyken. */
    function korumaAsamasi(gunler, h, kayit, zorunlu) {
      const s = h.Set;
      const asama = !h["Bölge"].includes("⭐") ? (s > 2 ? 0 : s === 2 ? 1 : 2) : (s > 3 ? 3 : s === 3 ? 4 : s === 2 ? 5 : 6);
      if ([2, 5, 6].includes(asama) && !zorunlu) return null;
      if ((asama === 2 || asama === 6) && (kayit[0] !== "tek" || vazgecilmez(gunler, h))) return null;
      return asama;
    }
    /* tasmaDuzelt'in son çaresi: kesilecek başka set kalmadığı halde seans süreyi ya da seans set tavanını aşıyorsa 1 setlik
       çok eklemli hareket çıkar. 7 = öncelikli olmayan, 8 = öncelikli (⭐); çıkarılamıyorsa null. Kasın tek hareketi, uzun
       pozisyon hareketi ve haftada hareket kalıbının tek hareketi korunur (program.py _son_care). */
    function sonCare(gunler, h, kayit) {
      if (h.Set !== 1 || kayit[0] !== "cok" || vazgecilmez(gunler, h)) return null;
      if (kayit[2] && !gunler.some(([, l]) => l.some(x => x !== h && (D.kas_katki[x.Hareket] || ["", {}, null])[2] === kayit[2]))) return null;
      return h["Bölge"].includes("⭐") ? 8 : 7;
    }
    // Programın ana kaldırışı mı (squat, deadlift, bench: rolü "ana")
    const anaKaldiris = h => Object.values(K.hareketler).some(v => v[2] === "ana" && v[0] === h.Hareket);
    // Kasın en iyi seansındaki doğrudan seti (denetimin öncelik ölçütündeki gibi); haric hareketi sayılmaz
    const enIyiSeans = (gunler, kas, haric = null) => Math.max(0, ...gunler.map(([, l]) => l
      .filter(x => x !== haric && x["Bölge"] !== "kardiyo" && ((D.kas_katki[x.Hareket] || ["", {}])[1][kas] || 0) >= 1)
      .reduce((t, x) => t + x.Set, 0)));
    // h çıkarılınca hiçbir öncelikli kasın en iyi seanstaki doğrudan seti oncelikli_set'in altına inmiyorsa (zaten altındaysa azalmıyorsa) true
    const oncelikKorunur = (gunler, h, oncelikli) =>
      [...oncelikli].every(kas => enIyiSeans(gunler, kas, h) >= Math.min(K.oncelikli_set, enIyiSeans(gunler, kas)));
    // Hareketten bir set alınırsa öncelikli bir kasın bu seanstaki doğrudan seti oncelikli_set'in altına iniyorsa true
    function ucunAltina(liste, kayit, oncelikli) {
      for (const kas of oncelikli) {
        if ((kayit[1][kas] || 0) < 1) continue;
        const dogrudanSet = liste.filter(x => ((D.kas_katki[x.Hareket] || ["", {}])[1][kas] || 0) >= 1).reduce((t, x) => t + x.Set, 0);
        if (dogrudanSet - 1 < K.oncelikli_set && K.oncelikli_set <= dogrudanSet) return true;
      }
      return false;
    }

    // aralik verilirse döngü hedefi o (kendi programı); supersetler false ise hareket çıkınca süperset atanmaz
    function tasmaDuzelt(gunler, seviye, zayif, kisisel = {}, seans = null, koruma = false, hedef = null, aralik = null, supersetler = true) {
      aralik = aralik || donguAraligi(seviye, seans || gunler.length, gunler.length, zayif, kisisel, koruma);
      const sinir = sureUst(kisisel), setUst = seansSetUst(kisisel, seviye);
      const kisiselVar = Boolean(kisisel.set_tavani || kisisel.seans_dk || kisisel.seans_set);
      const oncelikli = new Set(kasListesi(zayif));
      for (;;) {
        const [haftalik, seanslar, sureler] = durum(gunler);
        let en = null;
        const adaylar = [];
        gunler.forEach(([, liste], gi) => {
          const asan = D.kaslar.filter(k => seanslar[gi][k] > D.seans_ust || haftalik[k] > aralik[k][1]);
          const cokSet = seansSeti(liste) > setUst;
          const uzun = sureler[gi] > sinir + 1e-9 || cokSet, zorunlu = kisiselVar || cokSet;
          if (!asan.length && !uzun) return;
          liste.forEach((h, hi) => {
            const kayit = D.kas_katki[h.Hareket];
            if (!kayit || !(uzun || asan.some(k => (kayit[1][k] || 0) > 0))) return;
            if (koruma) {
              let asama = korumaAsamasi(gunler, h, kayit, zorunlu);
              if (asama === null && uzun && zorunlu) asama = sonCare(gunler, h, kayit);
              if (asama === null) return;
              const aday = [asama, ucunAltina(liste, kayit, oncelikli) ? 1 : 0, kayit[0] === "cok" ? 1 : 0, -h.Set, -hi, gi, hi];
              adaylar.push(aday);
              if (!en || kucukMu(aday, en)) en = aday;
              return;
            }
            let asama;
            // yeni başlayanda ana hareketler izole hareketler 1 sete indikten sonra kesilir: önce hepsinin 3. seti, sonra 2. seti
            if (seviye === 1 && baslangicAna(h) && (h.Set > 2 || (zorunlu && h.Set === 2))) asama = h.Set > 2 ? 1.5 : 1.75;
            else if (h.Set > 2) asama = 0;
            else if (zorunlu && h.Set === 2) asama = 1;
            else if (zorunlu && kayit[0] === "tek" && !vazgecilmez(gunler, h)) asama = 2;
            else {
              asama = uzun && zorunlu ? sonCare(gunler, h, kayit) : null;
              if (asama === null) return;
            }
            const aday = [asama, h["Bölge"].includes("⭐") ? 1 : 0, kayit[0] === "cok" ? 1 : 0, -h.Set, -hi, gi, hi];
            adaylar.push(aday);
            if (!en || kucukMu(aday, en)) en = aday;
          });
        });
        if (!en) return gunler;
        // Kuvvette sıra ana kaldırışa gelirse aynı aşamadaki yardımcı çok eklemli çıkar (koruma açıkken oncelikKorunur şartıyla)
        if (hedef === "kuvvet" && (en[0] === 7 || en[0] === 8) && anaKaldiris(gunler[en[5]][1][en[6]])) {
          let yedek = null;
          for (const a of adaylar) {
            const h = gunler[a[5]][1][a[6]];
            if (a[0] === en[0] && !anaKaldiris(h) && (!koruma || oncelikKorunur(gunler, h, oncelikli)) && (!yedek || kucukMu(a, yedek))) yedek = a;
          }
          if (yedek) en = yedek;
        }
        // çıkarma aşamaları (koruma kapalıyken 2, 7 ve 8)
        if ([2, 6, 7, 8].includes(en[0])) { gunler[en[5]][1].splice(en[6], 1); if (supersetler) supersetAta(gunler[en[5]][1]); }
        else gunler[en[5]][1][en[6]].Set -= 1;
      }
    }

    // Koruma açıkken eklenen hareket seanstaki öncelik düzenini bozmasın (program.py _koruma_uygun)
    function korumaUygun(liste, yeni, n) {
      const diger = liste.filter(h => h["Bölge"] !== "kardiyo" && !h["Bölge"].includes("⭐")).map(h => h.Set);
      const yildiz = liste.filter(h => h["Bölge"].includes("⭐")).map(h => h.Set);
      if (yeni["Bölge"].includes("⭐")) return !diger.length || n >= Math.max(...diger);
      return !yildiz.length || n <= Math.min(...yildiz);
    }

    // Eklenecek hareket ağır bir kalıpsa ve döngüde komşu günde aynı ağır kalıp varsa true (program.py _komsu_agir)
    function komsuAgir(gunAdlari, gi, ad, artArda = true) {
      const n = gunAdlari.length, kalip = agirKaliplar([{ Hareket: ad, "Bölge": "" }]);
      if (n < 2 || !kalip.size || !artArda) return false;
      return [(gi - 1 + n) % n, (gi + 1) % n].filter(j => j !== gi).some(j => {
        const k = agirKaliplar(gunAdlari[j].map(a => ({ Hareket: a, "Bölge": "" })));
        return [...kalip].some(x => k.has(x));
      });
    }

    // yerSirasi(gi, kas): günün sırası (küçük önce) ya da null (bu güne eklenmez); verilmezse kasın kendi günü önce
    function hareketEkle(gunler, kas, yap, haftalik, aralik, seanslar, kisisel = {}, koruma = false, seviye = null,
      yerSirasi = null, artArda = true, supersetler = true) {
      // koruma açıkken her güne eklenebilen kas (baldır, karın) önce açığı olan başka bir kasın gününe girmeyen seansa
      const baskaEksik = koruma && K.her_gune.includes(kas)
        ? D.kaslar.filter(k => k !== kas && !K.her_gune.includes(k) && haftalik[k] < aralik[k][0]) : [];
      const anahtar = yerine(K.ek_hareket[kas], new Set(kisisel.kacinilan || []), []);
      if (!anahtar) return false;
      const yeni = yap(anahtar);
      const katki = Object.entries(D.kas_katki[yeni.Hareket][1]).filter(([m]) => m in haftalik);
      const adlar = gunler.map(([, l]) => l.map(h => h.Hareket));
      let en = null;
      gunler.forEach(([ad, liste], gi) => {
        if (ad.startsWith("Kardiyo") || liste.some(h => h.Hareket === yeni.Hareket)) return;
        let sira;
        if (yerSirasi === null) {
          const yabanci = !(K.gun_kaslari[ad] || [kas]).includes(kas);
          sira = yabanci && !K.her_gune.includes(kas) ? null : (yabanci ? 1 : 0);
        } else sira = yerSirasi(gi, kas);
        if (sira === null || sira === undefined || komsuAgir(adlar, gi, yeni.Hareket, artArda)) return;
        const cakisma = (K.gun_kaslari[ad] || []).some(k => baskaEksik.includes(k));
        // Varsayılan set sayısı haftalık ya da seans sınırını aşıyorsa daha az setle dene (en az 1)
        for (let n = yeni.Set; n > 0; n--) {
          if (katki.some(([m, c]) => haftalik[m] + c * n > aralik[m][1] || seanslar[gi][m] + c * n > D.seans_ust)) continue;
          if (koruma && !korumaUygun(liste, yeni, n)) continue;
          const deneme = [...liste.map(h => ({ ...h })), { ...yeni, Set: n }];
          if (seansSeti(deneme) > seansSetUst(kisisel, seviye)) continue;
          if (supersetler) supersetAta(deneme);
          const sure = seansSuresi(deneme);
          if (sure <= sureUst(kisisel) + 1e-9) {
            const a = [sira, cakisma ? 1 : 0, sure, gi, n];
            if (!en || kucukMu(a, en)) en = a;
            break;
          }
        }
      });
      if (!en) return false;
      yeni.Set = en[4];
      const liste = gunler[en[3]][1];
      liste.splice(eklemeYeri(liste, anahtar), 0, yeni);
      if (supersetler) supersetAta(liste);
      return true;
    }

    // Eklenen hareketin yeri: çok eklemli öncelikli olmayan ilk tek eklemliden önce, tek eklemli sona (program.py _ekleme_yeri)
    function eklemeYeri(liste, anahtar) {
      if (!cokMu(anahtar)) return liste.length;
      const yer = liste.findIndex(h => (D.kas_katki[h.Hareket] || ["cok"])[0] === "tek" && !h["Bölge"].includes("⭐"));
      return yer < 0 ? liste.length : yer;
    }

    /* Koruma açıkken büyüme alt hedefinin altında kalan öncelikli kasa yer açar (program.py _oncelik_takasi): yeni
       hareket eklenemiyorsa o seansta öncelikli olmayan 2 setlik hareketler 1 sete iner (önce tek eklemli, sonra
       sondaki) ve öncelikli hareket 3 setle (oncelikli_set), sığmıyorsa seanstaki öncelikli olmayan en çok set kadar
       setle eklenir; kesilen set sayısı eklenen seti geçmez. Kesilen hareket o kası çalıştırmaz, vazgeçilmez değildir,
       hiçbir kası alt hedefinin altına indirmez, bir kası döngüde doğrudan çalışmaz hale getirmez ve öncelikli kasın
       3 doğrudan setini bozmaz. */
    function oncelikTakasi(gunler, kas, yap, haftalik, aralik, seanslar, kisisel, oncelikli) {
      const eps = 1e-9;
      const anahtar = yerine(K.ek_hareket[kas], new Set(kisisel.kacinilan || []), []);
      if (!anahtar) return false;
      const yeni = yap(anahtar);
      if (!yeni["Bölge"].includes("⭐")) return false;
      const katki = Object.entries(D.kas_katki[yeni.Hareket][1]).filter(([m]) => m in haftalik);
      const baskaEksik = K.her_gune.includes(kas)
        ? D.kaslar.filter(k => k !== kas && !K.her_gune.includes(k) && haftalik[k] < aralik[k][0]) : [];
      const sinir = sureUst(kisisel), setUst = seansSetUst(kisisel);
      const hedefSet = Math.min(K.oncelikli_set, yeni.Set);
      const adlar = gunler.map(([, l]) => l.map(h => h.Hareket));
      let en = null;
      gunler.forEach(([ad, liste], gi) => {
        if (ad.startsWith("Kardiyo") || liste.some(h => h.Hareket === yeni.Hareket)) return;
        const yabanci = !(K.gun_kaslari[ad] || [kas]).includes(kas);
        if (yabanci && !K.her_gune.includes(kas) || komsuAgir(adlar, gi, yeni.Hareket)) return;
        const cakisma = (K.gun_kaslari[ad] || []).some(k => baskaEksik.includes(k));
        const deneme = liste.map(h => ({ ...h }));
        const hafta = { ...haftalik }, seans = { ...seanslar[gi] }, kesilen = [];
        let yedek = null;
        while (kesilen.length < hedefSet) {
          let sec = null;
          deneme.forEach((h, hi) => {
            const kayit = D.kas_katki[h.Hareket];
            if (!kayit || h["Bölge"] === "kardiyo" || h["Bölge"].includes("⭐") || h.Set !== K.koruma_set
              || (kayit[1][kas] || 0) > 0 || vazgecilmez(gunler, liste[hi])) return;
            const verir = Object.entries(kayit[1]).filter(([m]) => m in hafta);
            if (verir.some(([m, c]) => hafta[m] - c < aralik[m][0] - eps)) return;
            // kas bu seansta doğrudan çalışmaz hale geliyorsa döngüde başka bir seansta çalışmalı (frekans)
            if (verir.some(([m, c]) => seans[m] >= 1 && 1 > seans[m] - c && !seanslar.some((s, gj) => gj !== gi && s[m] >= 1))) return;
            if (ucunAltina(deneme, kayit, oncelikli)) return;
            const sira = [kayit[0] === "cok" ? 1 : 0, -hi];
            if (!sec || kucukMu(sira, sec[0])) sec = [sira, hi, verir];
          });
          if (!sec) break;
          const [, hi, verir] = sec;
          deneme[hi].Set -= 1;
          for (const [m, c] of verir) { hafta[m] -= c; seans[m] -= c; }
          kesilen.push(hi);
          const enCok = Math.max(...deneme.filter(h => h["Bölge"] !== "kardiyo" && !h["Bölge"].includes("⭐")).map(h => h.Set));
          let sigan = null;
          for (const n of [...new Set([hedefSet, enCok])].sort((a, b) => b - a)) {
            if (n < enCok || kesilen.length > n
              || katki.some(([m, c]) => hafta[m] + c * n > aralik[m][1] || seans[m] + c * n > D.seans_ust)) continue;
            const sonuc = deneme.map(h => ({ ...h }));
            sonuc.splice(eklemeYeri(sonuc, anahtar), 0, { ...yeni, Set: n });
            supersetAta(sonuc);
            const sure = seansSuresi(sonuc);
            if (seansSeti(sonuc) <= setUst && sure <= sinir + 1e-9) {
              sigan = [[yabanci ? 1 : 0, cakisma ? 1 : 0, -n, kesilen.length, sure, gi], gi, n, [...kesilen]];
              break;
            }
          }
          if (sigan && sigan[2] === hedefSet) { yedek = sigan; break; }
          yedek = yedek || sigan;
        }
        if (yedek && (!en || kucukMu(yedek[0], en[0]))) en = yedek;
      });
      if (!en) return false;
      const [, gi, n, kesilen] = en, liste = gunler[gi][1];
      for (const hi of kesilen) liste[hi].Set -= 1;
      yeni.Set = n;
      liste.splice(eklemeYeri(liste, anahtar), 0, yeni);
      supersetAta(liste);
      return true;
    }

    // Hacim dengelemede harekete verilebilecek en fazla set: koruma açıkken öncelikli olmayan hareket koruma_set'i geçmez
    const setSiniri = (h, koruma) => koruma && !h["Bölge"].includes("⭐") ? K.koruma_set : K.en_fazla_set;

    // aralik verilirse döngü hedefi o; yerSirasi, artArda ve supersetler kendi programı için (program.py hacim_dengele)
    function hacimDengele(gunler, seviye, zayif, yap, kisisel = {}, seans = null, koruma = false, aralik = null,
      yerSirasi = null, artArda = true, supersetler = true) {
      aralik = aralik || donguAraligi(seviye, seans || gunler.length, gunler.length, zayif, kisisel, koruma);
      const sinir = sureUst(kisisel);
      const setUst = seansSetUst(kisisel, seviye);
      // koruma açıkken önce öncelikli kasların açığı kapatılır, sonra koruma hacmi
      const oncelikli = new Set(koruma ? kasListesi(zayif) : []);
      for (;;) {
        const [haftalik, seanslar, sureler] = durum(gunler);
        const eksikler = D.kaslar.filter(k => haftalik[k] < aralik[k][0])
          .sort((a, b) => (oncelikli.has(a) ? 0 : 1) - (oncelikli.has(b) ? 0 : 1)
            || (aralik[b][0] - haftalik[b]) - (aralik[a][0] - haftalik[a]) || D.kaslar.indexOf(a) - D.kaslar.indexOf(b));
        let eklendi = false;
        for (const kas of eksikler) {
          let aday = null;
          gunler.forEach(([, liste], gi) => liste.forEach((h, hi) => {
            const kayit = D.kas_katki[h.Hareket];
            if (!kayit || (kayit[1][kas] || 0) < 1 || h.Set >= setSiniri(h, koruma)) return;
            const katki = Object.entries(kayit[1]).filter(([m]) => m in haftalik);
            if (katki.some(([m, c]) => haftalik[m] + c > aralik[m][1] || seanslar[gi][m] + c > D.seans_ust)) return;
            if (sureler[gi] + setSuresi(h) > sinir + 1e-9 || seansSeti(liste) + 1 > setUst) return;
            const a = [h.Set, sureler[gi], gi, hi];
            if (!aday || kucukMu(a, aday)) aday = a;
          }));
          if (aday) { gunler[aday[2]][1][aday[3]].Set += 1; eklendi = true; break; }
          if (yap && hareketEkle(gunler, kas, yap, haftalik, aralik, seanslar, kisisel, koruma, seviye, yerSirasi, artArda, supersetler)) { eklendi = true; break; }
          // yeni başlayanda ana hareketin 3. seti korunur; kişi seans süresini ya da set tavanını sınırladıysa ya da öncelikli bölge seçtiyse önce haftalık hedefler
          const anaKoru = seviye === 1 && !(kisisel.seans_set || kisisel.seans_dk || (zayif || []).length);
          if (setAktar(gunler, kas, haftalik, aralik, seanslar, sinir, koruma, anaKoru, supersetler)) { eklendi = true; break; }
          // öncelikli kasa başka yoldan set eklenemiyorsa öncelikli olmayan setlerden yer açılır
          if (oncelikli.has(kas) && oncelikTakasi(gunler, kas, yap, haftalik, aralik, seanslar, kisisel, oncelikli)) { eklendi = true; break; }
        }
        if (!eklendi) return gunler;
      }
    }

    // Süre dolduğu için eksik kasa set eklenemiyorsa aynı seansta hedefinin üstünde kalan kastan set alır (program.py _set_aktar)
    function setAktar(gunler, kas, haftalik, aralik, seanslar, sinir, koruma = false, anaKoru = false, supersetler = true) {
      const eps = 1e-9, acik = aralik[kas][0] - haftalik[kas];
      let en = null;
      // önce kası doğrudan çalıştıran hareketler alır; bulunmazsa yarım setle çalıştıranlar açığı adım adım kapatır
      for (const esik of [Math.min(1, acik), ...(acik > 0.5 + eps ? [0.5] : [])]) {
        if (en) break;
        gunler.forEach(([, liste], gi) => liste.forEach((h, hi) => {
          const kayit = D.kas_katki[h.Hareket];
          const k = kayit ? (kayit[1][kas] || 0) : 0;
          if (!kayit || k < esik - eps || k === 0 || h.Set >= setSiniri(h, koruma)) return;
          const katki = Object.entries(kayit[1]).filter(([m]) => m in haftalik);
          if (katki.some(([m, c]) => haftalik[m] + c > aralik[m][1] || seanslar[gi][m] + c > D.seans_ust)) return;
          liste.forEach((d, di) => {
            const dk = D.kas_katki[d.Hareket];
            // öncelikli (⭐) hareket yalnız öncelikli harekete verir ve öncelikli olmayanların altına inmez
            if (d["Bölge"].includes("⭐")) {
              const diger = liste.filter(x => !x["Bölge"].includes("⭐") && x["Bölge"] !== "kardiyo").map(x => x.Set);
              if (!h["Bölge"].includes("⭐") || d.Set - 1 < Math.max(...(diger.length ? diger : [1]))) return;
            }
            if (di === hi || !dk || (dk[1][kas] || 0) > 0) return;
            if (d.Set < 2 && (dk[0] !== "tek" || vazgecilmez(gunler, d))) return;
            if (anaKoru && baslangicAna(d) && d.Set <= 3) return;   // yeni başlayanda ana hareketin 3. seti verilmez
            const verir = Object.entries(dk[1]).filter(([m]) => m in haftalik);
            if (verir.some(([m, c]) => haftalik[m] - c < aralik[m][0] - eps)) return;
            let deneme = liste.map(x => ({ ...x }));
            deneme[hi].Set += 1; deneme[di].Set -= 1;
            if (deneme[di].Set === 0) { deneme.splice(di, 1); if (supersetler) supersetAta(deneme); }
            if (seansSuresi(deneme) > sinir + 1e-9) return;
            const fazla = verir.length ? Math.min(...verir.map(([m]) => haftalik[m] - aralik[m][0])) : 0;
            const a = [-fazla, h.Set, gi, hi, di];
            if (!en || kucukMu(a, en)) en = a;
          });
        }));
      }
      if (!en) return false;
      const [, , gi, hi, di] = en, liste = gunler[gi][1];
      liste[hi].Set += 1; liste[di].Set -= 1;
      if (liste[di].Set === 0) { liste.splice(di, 1); if (supersetler) supersetAta(liste); }
      return true;
    }

    const toplamSet = hareketler => hareketler.filter(h => h["Bölge"] !== "kardiyo").reduce((t, h) => t + h.Set, 0);

    function kisiselDuzenle(k) {
      k = k || {};
      const tavan = Number(k.set_tavani), dk = Number(k.seans_dk), ss = Number(k.seans_set);
      return {
        set_tavani: K.set_tavanlari.includes(tavan) ? tavan : null,
        seans_dk: K.seans_sureleri.includes(dk) ? dk : null,
        seans_set: K.seans_set_secenekleri.includes(ss) ? ss : null,
        kacinilan: [...new Set((k.kacinilan || []).filter(a => a in K.hareketler && a !== "kardiyo"))].sort(),
      };
    }
    // Bacak günü haftada en çok bir kez geliyorsa (İtiş-Çekiş-Bacak, haftada en çok 3 seans) true (program.py bacak_deadlift)
    const bacakDeadlift = seans => seans != null && seans <= K.deadlift_seans_ust;
    // Güne özgü yedekler: tüm vücutta RDL'nin yerine deadlift; Bacak gününde de, Bacak günü haftada en çok bir kez geliyorsa
    function gunAlternatif(gun, seans = null) {
      if (K.tam_vucut.includes(gun)) return K.tam_vucut_alternatif;
      if (gun === "Bacak" && bacakDeadlift(seans)) return K.bacak_alternatif;
      return {};
    }
    function yerine(anahtar, kacinilan, gunde, gun = null, seans = null) {
      if (!kacinilan.has(anahtar)) return anahtar;
      const secenek = gunAlternatif(gun, seans)[anahtar] || K.alternatif[anahtar] || [];
      return secenek.find(a => !kacinilan.has(a) && !gunde.includes(a)) ?? null;
    }
    function hareketDegistir(gunler, kacinilan, seans = null) {
      return gunler.map(([ad, liste]) => {
        const anahtarlar = liste.map(o => oge(o)[0]), cikti = [];
        for (const o of liste) {
          const [a, s] = oge(o);
          const b = yerine(a, kacinilan, [...anahtarlar, ...cikti.map(x => oge(x)[0])], ad, seans);
          if (b) cikti.push(s ? [b, s] : b);
          const mevcut = [...anahtarlar, ...cikti.map(x => oge(x)[0])];
          let ek = K.tam_vucut.includes(ad) && kacinilan.has(a) ? K.tam_vucut_ek[a] : null;
          ek = ek ? yerine(ek, kacinilan, mevcut) : null;    // ek de yapılamıyorsa onun alternatifi
          if (ek && ek !== b && !mevcut.includes(ek)) cikti.push(ek);
        }
        if (liste.some(o => kacinilan.has(oge(o)[0]))) {
          // sabit sıralama: çok eklemliler önce (Python list.sort ile aynı)
          const sirali = cikti.map((o, i) => [cokMu(oge(o)[0]) ? 0 : 1, i, o]).sort((x, y) => x[0] - y[0] || x[1] - y[1]);
          return [ad, sirali.map(x => x[2])];
        }
        return [ad, cikti];
      });
    }

    const gorunenAd = (anahtar, seviye) => { const [ad, , , kolay] = K.hareketler[anahtar]; return seviye === 1 && kolay ? kolay : ad; };
    // Kaçınılan hareketler, başlangıçtaki kolay adlarıyla birlikte (program.py gorunen_kacinilan): barbell row
    // yeni başlayana "Oturarak kablo row" diye gösterilir; kullanıcı kablo row'u işaretlediyse o da programa girmez.
    function gorunenKacinilan(kacinilan, seviye) {
      const k = new Set(kacinilan);
      if (seviye === 1) {
        const adlar = new Set([...k].map(a => K.hareketler[a][0]));
        for (const a of Object.keys(K.hareketler)) if (adlar.has(gorunenAd(a, 1))) k.add(a);
      }
      return k;
    }
    // Aynı gün aynı hareket iki kez çıkmasın (program.py tekrarsiz)
    function tekrarsiz(gunler, seviye, kacinilan) {
      return gunler.map(([ad, liste]) => {
        const cikti = [], adlar = [];
        for (const o of liste) {
          const [a, s] = oge(o);
          if (!adlar.includes(gorunenAd(a, seviye))) { cikti.push(o); adlar.push(gorunenAd(a, seviye)); continue; }
          const b = (K.alternatif[a] || []).find(x => !kacinilan.has(x) && !adlar.includes(gorunenAd(x, seviye)));
          if (b) { cikti.push(s ? [b, s] : b); adlar.push(gorunenAd(b, seviye)); }
        }
        return [ad, cikti];
      });
    }
    // Deneyime eklenecek hafta: yalnızca düzenli antrenman sayılır (program.py duzenli_hafta)
    function duzenliHafta(yapilanSeans, haftalikSeans, gecenHafta) {
      if (!haftalikSeans || gecenHafta <= 0) return 0;
      return Math.min(gecenHafta, Math.floor(yapilanSeans / haftalikSeans * 10 + 0.5) / 10);
    }
    // 5 haftalık döngü bitince bir sonraki döngünün profili (program.py dongu_profili)
    function donguProfili(profil, gecenHafta, oncelikVerilen) {
      const p = { ...profil };
      p.spor_yili = Math.floor((Number(profil.spor_yili || 0) + gecenHafta / 52) * 100 + 0.5) / 100;
      const istenen = [...(profil.zayif_bolgeler || [])];
      const verilen = istenen.filter(b => oncelikVerilen.includes(b));
      if (verilen.length && verilen.length < istenen.length) p.zayif_bolgeler = [...istenen.filter(b => !verilen.includes(b)), ...verilen];
      return p;
    }
    function programNotu(seviye, seans) {
      if (seviye === 1)
        return `Yeni başladığın için program tek bir tüm vücut antrenmanı: haftada ${seans} gün, aralarında en az bir gün dinlenerek. Düzenli çalışıp orta seviyeye geçince (yaklaşık 6 ay düzenli antrenman) Takip sayfası seni İtiş-Çekiş-Bacak programına geçirir (ACSM 2009).`;
      return `Program İtiş, Çekiş ve Bacak günlerinden oluşan tek bir döngü. Haftada ${seans} gün çalış ve her seansta sıradaki günü yap.`;
    }
    function seansNotu(istenen, verilen, seviye) {
      if (istenen === verilen) return null;
      if (istenen < verilen && seviye === 1)
        return `Haftada ${istenen} gün seçtin; program haftada ${verilen} gün. Yeni başlayana haftada 2-3 gün tüm vücut öneriliyor (ACSM 2009). 2 gün ayıramadığın haftada 1 gün de kazanç sağlar (Schoenfeld 2016); önemli olan düzenli olman.`;
      if (istenen < verilen)
        return `Haftada ${istenen} gün seçtin; program haftada ${verilen} gün. İtiş-Çekiş-Bacak döngüsünde haftada ${istenen} günle bir kas ancak ${Math.floor(3 / istenen)} haftada bir çalışırdı. ${verilen} gün ayıramadığın haftalarda da günleri sırayla sürdür, atlama.`;
      if (seviye === 1)
        return `Haftada ${istenen} gün seçtin; yeni başlayan için program haftada ${verilen} gün (ACSM 2009: yeni başlayanlara haftada 2-3 gün). Deneyimin arttıkça Takip sayfası yeni döngüde gün sayısını artırır.`;
      return `Haftada ${istenen} gün seçtin; program haftada ${verilen} gün, en az bir gün dinlen.`;
    }

    // Orta ve ileri seviyede öncelik verilen bölge varsa diğer bölgeler koruma hacminde kalır; 60 yaş ve üstünde ve
    // yağ yakmada uygulanmaz. Yaş bilinmiyorsa uygulanır (program.py koruma_acik).
    function korumaAcik(seviye, hedef, oncelik, yas) {
      return Boolean(seviye >= 2 && (oncelik || []).length && hedef !== K.koruma_disi_hedef && (yas == null || yas < K.koruma_yas));
    }

    function programOlustur(seviye, hedef, haftalikGun, zayifBolgeler, kisiselHam = null, yas = null) {
      let kisisel = kisiselDuzenle(kisiselHam);
      if (seviye === 1 && kisisel.seans_dk && kisisel.seans_dk < K.tam_vucut_en_kisa)
        kisisel = { ...kisisel, seans_dk: K.tam_vucut_en_kisa };
      const kacinilan = gorunenKacinilan(kisisel.kacinilan, seviye);
      const ic = { ...kisisel, kacinilan: [...kacinilan].sort() };    // hacim dengelemenin ekleyeceği hareketler için
      const gun = haftalikSeans(seviye, haftalikGun);
      const gecerli = (zayifBolgeler || []).filter(b => K.bolgeler.includes(b));
      const sinir = K.oncelik_siniri[String(gun)];
      const zayif = gecerli.slice(0, sinir), ertelenen = gecerli.slice(sinir);
      const koruma = korumaAcik(seviye, hedef, zayif, yas);
      let gunler = (seviye === 1 ? K.tam_vucut : K.dongu).map(ad => [ad, [...K.gunler[ad]]]);
      // kuvvet hedefinde deadlift programda kalır (haftada bir kez, Bacak gününde RDL'nin yerinde)
      if (hedef === "kuvvet" && seviye >= 2 && bacakDeadlift(gun) && !kacinilan.has("deadlift"))
        gunler = gunler.map(([ad, liste]) => [ad, liste.map(o => (ad === "Bacak" && o === "rdl" ? "deadlift" : o))]);
      gunler = hareketDegistir(gunler, kacinilan, gun);
      for (const b of zayif) {
        if (!gunler.some(([, l]) => l.some(o => K.hareketler[oge(o)[0]][1] === b))) {
          const sirali = gunler.map((g, i) => [i, g]).filter(([, g]) => D.bolge_kas[b].some(k => (K.gun_kaslari[g[0]] || D.kaslar).includes(k)));
          const adlar = gunler.map(([, l]) => l.map(o => gorunenAd(oge(o)[0], seviye)));
          // en az hareketli gün; eklenecek ağır kalıp komşu günde varsa sıradaki gün (Toparlanma)
          let ek = null, hedefGun = null;
          for (const [i, g] of (sirali.length ? sirali : gunler.map((x, j) => [j, x])).sort((x, y) => x[1][1].length - y[1][1].length)) {
            hedefGun = g[1];
            ek = yerine(K.zayif_ek[b], kacinilan, hedefGun.map(o => oge(o)[0]));
            if (!(ek && komsuAgir(adlar, i, gorunenAd(ek, seviye)))) break;
            ek = null;
          }
          if (ek && ek !== K.zayif_ek[b] && cokMu(ek)) {
            let yer = hedefGun.findIndex(o => !cokMu(oge(o)[0]));
            if (yer < 0) yer = hedefGun.length;
            hedefGun.splice(yer, 0, ek);
          } else if (ek) hedefGun.push(ek);
        }
      }
      gunler = oncelikSirasi(tekrarsiz(gunler, seviye, kacinilan), zayif);
      const yap = (anahtar, setSayisi = null) => satir(anahtar, seviye, hedef, zayif, setSayisi, koruma);
      const satirlar = gunler.map(([ad, liste]) => [ad, liste.map(o => yap(...oge(o)))]);
      satirlar.forEach(([, l]) => supersetAta(l));
      tasmaDuzelt(satirlar, seviye, zayif, ic, gun, koruma, hedef);
      hacimDengele(satirlar, seviye, zayif, yap, ic, gun, koruma);
      satirlar.forEach(([, l]) => sinirSirala(l, sureUst(kisisel)));
      const program = satirlar.map(([ad, liste]) => ({
        gun: ad, toplam_set: toplamSet(liste), sure_dk: yuvarla(seansSuresi(liste), 5), hareketler: liste,
      }));
      return { program, ayar: { ...K.hedef_ayar[hedef], oncelik: zayif, ertelenen, kisisel, seans: gun, koruma } };
    }
    function haftalikSeans(seviye, haftalikGun) {
      const [alt, ust] = K.seans_araligi[seviye === 1 ? "1" : "2"];
      return Math.trunc(Math.min(Math.max(haftalikGun, alt), ust));
    }

    function mezosiklus(seviye) {
      return K.mezosiklus.map(h0 => {
        const h = { ...h0 };
        if (seviye === 1 && !h.deload) {
          h.rir = Math.max(h.rir, 2);
          if (h.hafta >= 3) h.aciklama = "Setleri tükenişe 2 tekrar kala bitir; her hafta tekrar ya da ağırlık ekle.";
        }
        return h;
      });
    }

    const sureYazi = s => s < 120 ? `${s} sn` : `${s / 60} dk`;
    function dinlenmeYorumu(s, hedef) {
      const [alt, ust] = K.dinlenme_aralik[hedef], oneri = `${sureYazi(alt)} – ${sureYazi(ust)}`;
      if (s == null) return { senin: null, onerilen: oneri, yorum: `Hedefin için setler arasında ${oneri} dinlen.` };
      let yorum;
      if (s < alt) yorum = `Setler arasında ${sureYazi(s)} dinleniyorsun; hedefin için bu kısa. ${oneri} dinlenirsen sonraki sette daha fazla tekrar ve ağırlıkla çalışırsın.`;
      else if (s > ust) yorum = `Setler arasında ${sureYazi(s)} dinleniyorsun; hedefin için bu uzun. ${oneri} yeterli, antrenmanın da kısalır.`;
      else yorum = `Setler arası ${sureYazi(s)} dinlenmen hedefine uygun (${oneri}).`;
      return { senin: s, onerilen: oneri, yorum };
    }

    /* ---------- kanıta dayalı katman (atafit/bilim.py) ---------- */
    const kgYaz = x => yuvarla(x, 0.05).toFixed(2).replace(".", ",");

    function haftalikHacim(gunler, seviye, zayif, kisisel = null, seans = null, koruma = false) {
      seans = seans || gunler.length;
      const [haftalik, gunSayisi] = hacimHesapla(gunler, seans);
      const aralik = hedefAraligi(seviye, seans, zayif, kisisel, gunler.length || D.dongu_gun, koruma);
      return D.kaslar.map(k => {
        const s = yuvarla(haftalik[k], 0.5), [alt, ust] = aralik[k];
        let durum, yorum;
        if (s < alt) { durum = "dusuk"; yorum = `Haftada ${s} set, hedefin ${alt}. Bu kasta ${alt - s} set eksik.`; }
        else if (s <= ust) { durum = "uygun"; yorum = `Haftada ${s} set, hedef aralığı ${alt}-${ust}.`; }
        else { durum = "yuksek"; yorum = `Haftada ${s} set, ${ust} setin üstü. Toparlanmanı izle.`; }
        return { kas: k, set: s, siklik: gunSayisi[k], alt, ust, durum, yorum };
      });
    }

    function beslenme(cinsiyet, yas, kilo, boyCm, yag, hedef, haftalikGun, seviye) {
      const erkek = erkekMi(cinsiyet) ? 1 : 0;
      const ree = 11.936 * kilo + 587.728 * (boyCm / 100) - 8.129 * yas + 191.027 * erkek + 29.279;
      const mifflin = 10 * kilo + 6.25 * boyCm - 5 * yas + (erkek ? 5 : -161);
      const gun = Math.trunc(Math.min(Math.max(haftalikGun, 2), 6));
      const katsayi = B.aktivite[gun], idame = ree * katsayi, h = B.hedef[hedef];
      let alt, ust, degisim;
      if (h.tur === "acik") {
        const [a, b] = h.haftalik;
        alt = idame - kilo * b / 100 * B.kcal_kg / 7; ust = idame - kilo * a / 100 * B.kcal_kg / 7;
        degisim = `Haftada ${kgYaz(kilo * a / 100)}–${kgYaz(kilo * b / 100)} kg kayıp`;
      } else if (h.tur === "fazla") {
        const [fa, fb] = h.fazla[String(seviye)];
        alt = idame * (1 + fa / 100); ust = idame * (1 + fb / 100);
        const [a, b] = h.haftalik;
        degisim = `Haftada ${kgYaz(kilo * a / 100)}–${kgYaz(kilo * b / 100)} kg artış`;
      } else {
        alt = idame * 0.95; ust = idame * 1.05;
        degisim = "Kilonu koru (haftalık ortalaman ±0,2 kg içinde kalsın)";
      }
      const taban = h.protein_taban === "yagsiz" ? kilo * (1 - yag / 100) : kilo;
      const [pAlt, pUst] = h.protein;
      const pr = [yuvarla(taban * pAlt), yuvarla(taban * pUst)];
      const orta = (alt + ust) / 2, [yo1, yo2] = B.yag_kalori_oran;
      const yagG = [yuvarla(orta * yo1 / 100 / 9), yuvarla(orta * yo2 / 100 / 9)];
      const karb = [yuvarla(Math.max(orta - pr[1] * 4 - yagG[1] * 9, 0) / 4), yuvarla(Math.max(orta - pr[0] * 4 - yagG[0] * 9, 0) / 4)];
      const birim = h.protein_taban === "yagsiz" ? "yağsız kütlenin kg'ı başına" : "vücut ağırlığının kg'ı başına";
      return {
        dinlenik: yuvarla(ree, 10), mifflin: yuvarla(mifflin, 10), aktivite_katsayisi: katsayi,
        idame: yuvarla(idame, 10), kalori: [yuvarla(alt, 10), yuvarla(ust, 10)], degisim,
        protein_g: pr, protein_kural: `${pAlt}–${pUst} g, ${birim}`,
        yag_g: yagG, karbonhidrat_g: karb,
        ogun: `Günde en az 4 öğün, her öğünde yaklaşık ${yuvarla(kilo * 0.4)} g protein (0,4 g/kg)`,
        kaynak: [...h.kaynak, "schoenfeld_aragon2018", "tenhaaf2014", "oneill2023"],
        not: "Enerji ihtiyacı tahminidir; 2-3 hafta tartılıp haftalık ortalamaya göre kaloriyi 100-200 kcal ayarla. " +
             "İdame kalori ten Haaf denklemi ile hesaplandı; genel nüfus denklemi (Mifflin-St Jeor) " +
             `dinlenik enerjiyi ${yuvarla(mifflin, 10)} kcal veriyor.`,
      };
    }

    function kanitlar(p, seviye, hacim, yagKaynagi, kanSonuclari, program) {
      const hedef = p.hedef, k = [];
      const gunler = (program || {}).gunler || [];
      const adlar = new Set(gunler.flatMap(g => g.hareketler.map(h => h.Hareket)));
      // uzun pozisyon hareketleri: yalnızca programda olanlar (overhead yalnız skull crusher yapamayanın programında)
      const uzun = [["Oturarak leg curl", "maeo2021"], ["Overhead triceps extension", "maeo2023"], ["Ayakta calf raise", "kinoshita2023"]]
        .filter(([a]) => adlar.has(a));
      if (uzun.length) {
        const ad = uzun.map(([a]) => a[0].toLowerCase() + a.slice(1));
        const liste = ad.length === 1 ? ad[0] : `${ad.slice(0, -1).join(", ")} ve ${ad[ad.length - 1]}`;
        k.push({ metin: `${liste[0].toUpperCase() + liste.slice(1)} programda bilerek var: kas uzun boydayken yüklenince daha çok büyüyor.`, kaynak: uzun.map(([, i]) => i) });
      }
      if (seviye >= 2 && gunler.length && !adlar.has("Deadlift") && (adlar.has("Romanian deadlift") || adlar.has("Dumbbell romanian deadlift")))
        k.push({ metin: "Programda deadlift yok, kalça menteşesini Romanian deadlift çalıştırıyor. Deadlift yapacaksan haftada en fazla bir kez, Bacak gününde Romanian deadlift'in yerine yap. İki haftada bir yapmak da bir seçenek ama bu sıklık araştırmada sınanmadı.", kaynak: ["grgic2018", "belcher2019"] });
      if (K.makine_adlari.some(a => adlar.has(a)))
        k.push({ metin: "Makine ve serbest ağırlık arasında kas büyümesinde fark bulunmadı (az sayıda çalışma, çoğu yeni başlayanlarda). Bir serbest ağırlık hareketinde güçlenmek istiyorsan onu programda tut: serbest ağırlıkla çalışanlar serbest ağırlık testinde daha çok güçlendi.", kaynak: ["haugen2023"] });
      if (adlar.has("Squat") || adlar.has("Hack squat"))
        k.push({ metin: "Squat ve hack squat'ı tam derinlikte yap: derin squat iç bacağı ve kalçayı da büyütüyor, bu yüzden programda ayrıca adductor makinesi yok.", kaynak: ["kubo2019", "plotkin2023_kalca"] });
      if (gunler.some(g => g.hareketler.some(h => h["Süperset"])))
        k.push({ metin: "Aynı harfle eşlenen iki hareket süperset: birini bitirip dinlenmeden diğerine geç, sonra dinlen. Hacim düşmeden seans kısalıyor.", kaynak: ["zhang2025"] });
      if (((program || {}).kisisel || {}).set_tavani)
        k.push({ metin: "Haftalık set sayısı senin söylediğin tavanla sınırlandı. Hacme verilen yanıt kişiden kişiye değişiyor; hacmi kişinin kendi toparlanmasına göre ayarlamak herkese aynı hacmi vermekten daha iyi sonuç veriyor.", kaynak: ["scarpelli2022", "hammarstrom2020"] });
      k.push({ metin: `Ağır ve toparlanması uzun süren çok eklemli hareketler önce, sonra makine ve tek eklemliler, en son baldır ve karın; seansın başındaki hareket kuvvette daha çok gelişiyor. Bir seans en fazla ${seansSetUst((program || {}).kisisel, seviye)} çalışma seti (pratik sınır).`, kaynak: ["simao2012", "nunes2021"] });
      if ((program || {}).koruma) {
        k.push({ metin: "Öncelik vermediğin bölgeler bu döngüde koruma hacminde: hareket başına 1-2 set. Set az olsa da ağırlığı düşürme; kası korumanın anahtarı yükü korumak. 20-35 yaşlarında haftada 3 set, yük korunduğunda kas lifi büyümesini 32 hafta (yaklaşık 7 ay) korudu; 60 yaş üstünde korumadı, bu yüzden 60 yaşından sonra bu yöntem uygulanmıyor. Bir bölgeyi 7 aydan uzun koruma hacminde bırakma: döngü yenilenirken öncelik verdiğin bölgeleri değiştir. İleri seviye sporcularda bu konuda yeterli veri yok.", kaynak: ["bickel2011", "spiering2021"] });
        k.push({ metin: "Öncelikli bölgeye hareket başına 3 set: set arttıkça kas daha çok büyüyor, ama her ek setin katkısı azalıyor. Seanstaki toplam set sınırı ve \"zayıf bölgeye yüklen, diğerlerini koru\" yöntemi bir bütün olarak test edilmedi; program bu iki bulguyu birleştiriyor.", kaynak: ["krieger2010", "schoenfeld2019_hacim", "bickel2011"] });
      }
      if (((program || {}).zayif_bolgeler || []).length)
        k.push({ metin: "Öncelikli bölgenin hareketi seansın başında: seansın ilk hareketleri en iyi uyarıyı alıyor.", kaynak: ["simao2012", "nunes2021"] });
      k.push({ metin: "Çift ilerleme: tekrar aralığının üstüne iki sette ulaşınca ağırlığı artır. Tekrar artırmak da ağırlık artırmak kadar kas büyütüyor.", kaynak: ["plotkin2022"] });
      k.push({ metin: "İnişi kontrol et ve hareketi tam açıklıkta yap, özellikle kasın gerildiği alt bölümü kesme. Tekrarı yapay biçimde yavaşlatmanın ek faydası yok.", kaynak: ["schoenfeld2015_tempo", "wolf2023"] });
      if (p.dinlenme_sn != null && p.dinlenme_sn < 60)
        k.push({ metin: "60 saniyeden kısa dinlenme, kas büyümesinde biraz daha az kazançla ilişkili; 90 saniyenin üstünde ise fark kalmıyor. Ağır hareketlerde 2-3 dk dinlen.", kaynak: ["singer2024"] });
      if (["kas_kazanimi", "yag_yakma", "genel_saglik"].includes(hedef))
        k.push({ metin: "Kas büyümesi için ağır ya da hafif yük benzer sonuç verir, yeter ki setler tükenişe yakın bitsin. Bu yüzden programda tekrar aralığı hareketin rolüne göre değişiyor.", kaynak: ["schoenfeld2017_yuk"] });
      else
        k.push({ metin: "Maksimal kuvvet ağır yükle (düşük tekrar) daha çok artar; temel hareketlerde 3-5 tekrar bu yüzden.", kaynak: ["schoenfeld2017_yuk", "acsm2009"] });
      k.push({ metin: "Tam tükenişe gitmek, 1-2 tekrar kala bitirmekten daha fazla büyüme sağlamıyor ama daha çok yorgunluk biriktiriyor; ağır çok eklemli harekette toparlanma 1-2 gün uzuyor. Tükenişi izole hareketlerin son setine sakla.", kaynak: ["refalo2023", "robinson2024", "morannavarro2017"] });
      const seans = (program || {}).gun_sayisi;
      if (seans && seviye === 1)
        k.push({ metin: `Yeni başlayana haftada 2-3 gün tüm vücut öneriliyor; bölünmüş programa yaklaşık 6 ay düzenli antrenmandan sonra, orta seviyede geçiliyor. Bu yüzden programın tek bir tüm vücut antrenmanı: haftada ${seans} gün, her kas her seansta çalışıyor.`, kaynak: ["acsm2009"] });
      else if (seans) {
        const siklik = String(Number((seans / 3).toPrecision(2))).replace(".", ",");
        k.push({ metin: `Program tek bir İtiş-Çekiş-Bacak döngüsü: üç günü sırayla yap, bir gün atlarsan kaldığın günden devam et. Haftada ${seans} gün çalıştığın için her kas haftada ortalama ${siklik} kez çalışıyor. Haftalık set sayısı eşitken bölünmüş program ile tüm vücut arasında büyüme ve kuvvet farkı yok; bu yüzden hedef haftalık sete göre ayarlandı.`, kaynak: ["ramos_campo2024", "pelland2026"] });
        if (seans <= 3)
          k.push({ metin: "Her kas haftada bir kez çalıştığı için bir seansta kasa düşen set sınırlı (en fazla ~11): daha fazla set kaldırabiliyorsan gün ekleyip döngüyü haftada iki kez döndürmek hacmi seanslara yayar.", kaynak: ["remmert2026", "schoenfeld2016_frekans"] });
      }
      if (seviye === 1) {
        k.push({ metin: "Başlangıçta haftada en fazla 3 seans, makinelerde 8-12 tekrarla başlıyorsun: önce formu koruyarak set yapmayı öğren. Romanian deadlift ve squat gibi serbest ağırlık hareketleri orta seviyede gelir.", kaynak: ["acsm2009"] });
        k.push({ metin: "Yeni başlayana ana hareketlerde 3 set: 2-3 set tek setten daha çok kuvvet kazandırıyor.", kaynak: ["krieger2009", "hammarstrom2020"] });
      }
      if (seviye >= 2)
        k.push({ metin: "Her 4-6 haftada bir, yaklaşık 1 haftalık hafif hafta (deload) yap: setleri yarıya indir (sınanmış bir sayı değil, pratik kural), ağırlığı koru, antrenman günlerini koru. Bir hafta tamamen ara vermek kası daha çok büyütmedi, kuvvet artışını azalttı.", kaynak: ["bell2023", "rogerson2024", "coleman2024"] });
      if (hedef === "yag_yakma")
        k.push({ metin: "Kardiyoda bisiklet, yürüyüş veya eliptik seç ve bacak gününden ayrı yap. Koşu ve uzun kardiyo kuvvet kazanımını daha çok baltalıyor.", kaynak: ["wilson2012", "schumann2022"] });
      k.push({ metin: "Uykusuz geçen tek bir gece bile ertesi gün kas protein sentezini düşürüyor. Düzenli 7-9 saat uyku programın parçası.", kaynak: ["lamon2021"] });
      const su = p.su, suAlt = erkekMi(p.cinsiyet || "") ? 2.0 : 1.6;
      if (su != null && su < suAlt)
        k.push({ metin: `Günde ${su} L su içiyorsun. Yiyeceklerden gelenle birlikte önerilen toplam su ${suAlt === 2.0 ? "2,5" : "2,0"} L; antrenman günlerinde terle kaybettiğini de ekle.`, kaynak: ["efsa2010_su"] });
      if (yagKaynagi.startsWith("US Navy"))
        k.push({ metin: "Mezura yöntemi pratik ama yaklaşık ±3-4 puan hata payı taşır. Değişimi izlemek için her ay aynı koşullarda ölç; mutlak değeri kesin sayma.", kaynak: ["potter2022"] });
      for (const r of kanSonuclari || []) {
        if (r.Test === "Ferritin") {
          const deger = parseFloat(String(r["Değer"]).split(" ")[0]);
          if (deger < 35) k.push({ metin: `Ferritinin ${deger} ng/mL. Sporcularda 35'in altı, hemoglobin normal olsa da demir deposu azalması olarak değerlendiriliyor. Bunu doktorunla konuş.`, kaynak: ["ais_demir"] });
        }
      }
      return k;
    }

    /* Koruma açıkken bir öncelikli (⭐) hareket 3 setten az aldıysa üçüncü seti neyin engellediğini söyleyen not; yoksa
       null (asistan.py yetmedi_notu). Sırayla: kullanıcının sınırı bağlayıcı, set tavanı seçilmedi ve seans 17 sette,
       yoksa programın kendi kas sınırı. */
    function yetmediNotu(program, kisisel, seans) {
      const eksik = program.flatMap(g => g.hareketler.filter(h => h["Bölge"].includes("⭐") && h.Set < 3).map(h => [g.hareketler, h]));
      if (!eksik.length) return null;
      const ss = kisisel.seans_set, dk = kisisel.seans_dk, tavan = kisisel.set_tavani;
      const [haftalik] = hacimHesapla(program, seans);
      const oran = seans / program.length;
      const sinirda = (liste, h) => {
        if (ss && seansSeti(liste) >= ss) return true;
        if (dk && seansSuresi(liste.map(x => x === h ? { ...x, Set: x.Set + 1 } : x)) > dk) return true;
        const katki = (D.kas_katki[h.Hareket] || ["", {}])[1];
        return Boolean(tavan) && Object.entries(katki).some(([m, c]) => m in haftalik && haftalik[m] + c * oran > tavan + 1e-9);
      };
      if (eksik.some(([liste, h]) => sinirda(liste, h)))
        return "Seçtiğin sınırlar (seans set tavanı, haftalık set tavanı ya da seans süresi) öncelikli bölgelerin her hareketine 3 set vermeye yetmedi. Daha az bölge seç ya da sınırı yükselt.";
      if (!ss && eksik.some(([liste]) => seansSeti(liste) >= D.seans_set_ust))
        return `Bir antrenman en fazla ${D.seans_set_ust} çalışma setiyle sınırlı; bu sınır öncelikli bölgelerin her hareketine 3 set vermeye yetmedi. Daha az bölge seçmeyi dene.`;
      return "Öncelikli bir kas, programın haftalık ya da seans başına set üst sınırına ulaştığı için bazı öncelikli hareketler 3 yerine 2 set aldı.";
    }

    /* ---------- BANA YARDIM ET (atafit/asistan.py) ---------- */
    function yardimEt(profil) {
      const p = { ...profil }, rapor = { uyari: K.uyari };
      const kan = p.kan && Object.keys(p.kan).length ? p.kan : null;
      if (kan) {
        const { sonuclar, eksik } = kanDegerlendir(kan, p.cinsiyet);
        const branslar = {};
        sonuclar.filter(s => s.Durum !== "✔ Normal").forEach(s => { (branslar[s["Branş"]] ||= []).push(s.Test); });
        const sirali = Object.fromEntries(Object.keys(branslar).sort().map(k => [k, branslar[k]]));
        rapor.kan = { sonuclar, gidilecek_branslar: sirali, eksik_testler: eksik,
                      ipucu: "Ağır ağırlık antrenmanı AST, ALT ve CK'yı 7 gün kadar yükseltebilir. Tahlilden önceki hafta ağır antrenman yapma." };
      } else {
        rapor.kan = { onerilen_panel: K.onerilen_panel.map(k => K.kan_referans[k].ad) };
      }

      let kaynak = "kullanıcı girişi";
      if (p.yag_orani == null) {
        if (p.boyun_cm && p.bel_cm) {
          p.yag_orani = Math.round(yagNavy(p.cinsiyet, p.boy_cm, p.boyun_cm, p.bel_cm, p.kalca_cm || null) * 10) / 10;
          kaynak = "US Navy formülü (mezura ölçüleri)";
        } else {
          p.yag_orani = erkekMi(p.cinsiyet) ? 25 : 30;
          kaynak = "varsayılan (ölçü girilmedi; boyun, bel ve kadınlarda kalça ölçüsü girin)";
        }
      }
      rapor.yag = { oran: p.yag_orani, kaynak, kategori: yagKategorisi(p.cinsiyet, p.yag_orani) };

      const s = seviyeTahmin(p);
      rapor.seviye = s;

      const { program, ayar } = programOlustur(s.seviye, p.hedef, p.haftalik_gun, p.zayif_bolgeler || [], p.kisisel, p.yas);
      const kisisel = ayar.kisisel;
      const dinlenme = dinlenmeYorumu(p.dinlenme_sn, p.hedef);
      const notlar = [dinlenme.yorum,
        programNotu(s.seviye, ayar.seans),
        "Set sayıları çalışma setleridir; her harekete 1-2 hafif ısınma setiyle başla.",
        "Tekrar aralığının üst sınırına iki sette de ulaştığında ağırlığı artır (ör. 4-6'da iki set 6 tekrar olunca)."];
      const gunNotu = seansNotu(p.haftalik_gun, ayar.seans, s.seviye);
      if (gunNotu) notlar.push(gunNotu);
      const istenenDk = Number((p.kisisel || {}).seans_dk);
      if (K.seans_sureleri.includes(istenenDk) && istenenDk < kisisel.seans_dk)
        notlar.push(`${istenenDk} dakika seçtin; tüm vücut antrenmanı ısınmayla birlikte en az ${kisisel.seans_dk} dakika sürer, programın buna göre hazırlandı.`);
      if (s.seviye >= 2) notlar.push("Çok eklemli hareketlerde setleri tükenişe 1-2 tekrar kala bitir, tükenişe yalnızca izole hareketlerin son setinde git; her 4-6 haftada bir hafif hafta (deload) yap.");
      else notlar.push("Tükenişe gitme, 2 tekrar kala bitir: önce formu oturt.");
      if (ayar.ertelenen.length)
        notlar.push(`Haftada ${ayar.seans} gün antrenmanda aynı anda en fazla ${ayar.oncelik.length} bölgeye öncelik verilir. Şimdilik ${ayar.oncelik.join(", ")}; ${ayar.ertelenen.join(", ")} sırada: Takip sayfası 5 haftalık döngü bitince öncelikleri sırayla değiştirerek programını yeniler.`);
      if (kisisel.set_tavani)
        notlar.push(`Bir kas için haftada en fazla ${kisisel.set_tavani} set kaldırabildiğini söyledin; program bu sınırı aşmıyor. Toparlanman iyiyse bir sonraki döngüde tavanı 2 set artırmayı dene.`);
      if (kisisel.seans_set)
        notlar.push(`Bir antrenmanda en fazla ${kisisel.seans_set} set yapmak istediğini söyledin; program bu sınırı aşmıyor.`);
      if (ayar.koruma) {
        const yetmedi = yetmediNotu(program, kisisel, ayar.seans);
        if (yetmedi) notlar.push(yetmedi);
      }
      if (kisisel.kacinilan.length)
        notlar.push("Yapamadığını işaretlediğin hareketler aynı kası çalıştıran alternatifleriyle değiştirildi. Ağrı yüzünden kaçınıyorsan bir hekime ya da fizyoterapiste danış.");
      if (kan && rapor.kan.sonuclar.some(r => ["Hemoglobin", "Ferritin"].includes(r.Test) && r.Durum.includes("Düşük")))
        notlar.push("Demir/hemoglobin değerin düşük görünüyor. Doktor kontrolüne kadar yorgunluk hissedersen yoğunluğu azalt.");
      rapor.program = { hedef: ayar.ad, gun_sayisi: ayar.seans, zayif_bolgeler: ayar.oncelik, gunler: program,
                        kardiyo: ayar.kardiyo, dinlenme, notlar, mezosiklus: mezosiklus(s.seviye), kisisel, koruma: ayar.koruma };
      const hacim = haftalikHacim(program, s.seviye, ayar.oncelik, kisisel, ayar.seans, ayar.koruma);
      rapor.bilim = {
        hacim, hacim_kaynak: B.hacim_kaynak,
        beslenme: beslenme(p.cinsiyet, p.yas, p.kilo, p.boy_cm, p.yag_orani, p.hedef, p.haftalik_gun, s.seviye),
        kanitlar: kanitlar(p, s.seviye, hacim, kaynak, rapor.kan.sonuclar, rapor.program),
        denetim: denetle(rapor.program, s.seviye, ayar.oncelik),
      };
      return rapor;
    }

    /* ---------- soru sor (atafit/sss.py) ---------- */
    const SSS = K.sss || [];
    const normal = m => katla(String(m)).replace(/[^a-z0-9]/g, " ").replace(/\s+/g, " ").trim();
    const KOKLER = SSS.map(g => g.anahtar.map(a => a.split(" ").map(k => normal(k) + (k.endsWith("$") ? "$" : ""))));
    const uyar = (kelime, kok) => kok.endsWith("$") ? kelime === kok.slice(0, -1)
      : kok.length >= 3 ? kelime.startsWith(kok) : kelime === kok;
    function puanla(kelimeler, kokler) {
      let puan = 0;
      for (const kalip of kokler) {
        const n = kalip.length;
        for (let i = 0; i <= kelimeler.length - n; i++) {
          if (kalip.every((kok, j) => uyar(kelimeler[i + j], kok))) { puan += n === 1 ? 2 : 3 * n; break; }
        }
      }
      return puan;
    }
    const sayiYaz = x => x.toFixed(2).replace(/0+$/, "").replace(/\.$/, "").replace(".", ",");
    const SEVIYE_AD = { 1: "Başlangıç", 2: "Orta", 3: "İleri" };
    function kisisel(tur, r) {
      if (!r || !tur) return "";
      try {
        if (tur === "hacim") {
          const h = r.bilim.hacim, dusuk = h.filter(x => x.durum === "dusuk");
          if (dusuk.length) return "Senin programında hedefin altında kalan: " +
            dusuk.map(x => `${x.kas} (${sayiYaz(x.set)}/${x.alt})`).join(", ") + ".";
          return `Senin programında bütün kaslar hedef aralığında; kas başına haftada ` +
            `${sayiYaz(Math.min(...h.map(x => x.set)))}-${sayiYaz(Math.max(...h.map(x => x.set)))} set.`;
        }
        if (tur === "mezo") {
          const m = r.program.mezosiklus.filter(x => !x.deload);
          return `Senin döngün ${m[0].rir} tekrar kala başlıyor, ${Math.min(...m.map(x => x.rir))} tekrar kalaya kadar iniyor; 5. hafta deload.`;
        }
        if (tur === "dinlenme") return r.program.dinlenme.yorum;
        if (tur === "gun") return `Senin programın haftada ${r.program.gun_sayisi} gün; ${r.program.gunler.map(g => g.gun).join(", ")} günleri sırayla döner.`;
        if (tur === "protein") {
          const [a, b] = r.bilim.beslenme.protein_g;
          return `Senin hedefin günde ${sayiYaz(a)}-${sayiYaz(b)} g protein.`;
        }
        if (tur === "kalori") {
          const n = r.bilim.beslenme;
          return `Senin hedefin günde ${sayiYaz(n.kalori[0])}-${sayiYaz(n.kalori[1])} kcal. ${n.degisim}.`;
        }
        if (tur === "kilo_hizi") return r.bilim.beslenme.degisim + ".";
        if (tur === "seviye") {
          const s = r.seviye;
          const olas = Object.entries(s.olasiliklar).find(([k]) => k.startsWith(String(s.model_seviye)))[1];
          let metin = `Model seni %${Math.floor(olas * 100 + 0.5)} olasılıkla ${SEVIYE_AD[s.model_seviye]} seviyede buldu`;
          if (s.seviye !== s.model_seviye) metin += `; deneyimine göre program ${SEVIYE_AD[s.seviye]} seviyesine göre hazırlandı`;
          return metin + ".";
        }
      } catch { return ""; }
      return "";
    }
    function soruCevapla(soru, r = null, adet = 3) {
      const kelimeler = normal(soru).split(" ").filter(Boolean);
      const adaylar = [];
      SSS.forEach((g, i) => {
        let puan = puanla(kelimeler, KOKLER[i]);
        if (puan && g.guvenlik) puan += 10;
        if (puan) adaylar.push([puan, i]);
      });
      adaylar.sort((a, b) => b[0] - a[0] || a[1] - b[1]);
      const sonuclar = adaylar.slice(0, adet).map(([puan, i]) => {
        const g = SSS[i];
        return { id: g.id, konu: g.konu, soru: g.soru, cevap: g.cevap, kaynak: g.kaynak, kisisel: kisisel(g.kisisel, r), puan };
      });
      const enIyi = sonuclar.length ? sonuclar[0].puan : 0;
      return { sonuclar, guven: enIyi >= 4 ? "yuksek" : enIyi >= 2 ? "orta" : "yok" };
    }

    /* ---------- idman takibi (atafit/takip.py) ---------- */
    const ond = (x, b = 2) => Math.floor(x * 10 ** b + 0.5) / 10 ** b;
    const agirlikYaz = x => ond(x).toFixed(2).replace(/0+$/, "").replace(/\.$/, "").replace(".", ",");
    // "8-12" -> [8, 12]; tek sayı "5" -> [5, 5] (kendi programında 5x5 gibi)
    const aralikCoz = t => { const m = /^\s*(\d+)\s*(?:-\s*(\d+)\s*)?$/.exec(String(t)); return m ? [Number(m[1]), Number(m[2] ?? m[1])] : null; };
    const aralikMetni = (a, u) => a === u ? `${a}` : `${a}-${u}`;
    const e1rm = (kg, tekrar) => kg > 0 && tekrar > 0 ? ond(kg * (1 + tekrar / 30), 1) : 0;
    function artis(hareket, kg) {
      if (kg < 20) return 1;
      if (kg < 40) return 2;
      const k = D.kas_katki[hareket];
      return kg >= 60 && k && k[0] === "cok" && ["ön bacak", "arka bacak", "kalça"].some(m => (k[1][m] || 0) >= 1) ? 5 : 2.5;
    }
    function ilerlemeOner(hareket, tekrar, gecmis, deload = false, rir = 2, setSayisi = null) {
      const aralik = aralikCoz(tekrar);
      const seanslar = [];
      for (const x of gecmis || []) {
        const setler = (x.setler || []).filter(s => (s.kg || 0) > 0 && (s.tekrar || 0) > 0);
        if (setler.length) seanslar.push([x.rir ?? rir, setler]);
      }
      if (!seanslar.length) {
        const hedef = aralik ? `${aralikMetni(...aralik)} tekrar` : "tükenişe kadar";
        return { durum: "ilk", kg: null, set: null, mesaj: `İlk kayıt: ${hedef} yapıp tükenişe ${rir} tekrar kalacağın bir ağırlık seç.` };
      }
      const [rirSon, son] = seanslar[0], kgSon = Math.max(...son.map(s => s.kg));
      const calisan = son.filter(s => s.kg === kgSon), enCok = Math.max(...calisan.map(s => s.tekrar));
      if (deload) {
        // hafif hafta: setler yarıya, ağırlık aynı, tükenişe en az 3 tekrar kalacak kadar tekrar
        const setD = Math.max(1, Math.ceil((Math.trunc(Number(setSayisi)) || 2) / 2));
        let alt = Math.max(1, enCok + rirSon - 3);
        if (aralik) alt = Math.min(aralik[0], alt);
        return { durum: "deload", kg: ond(kgSon), set: setD, mesaj: `Hafif hafta: ${setD} set, ${agirlikYaz(kgSon)} kg ile ${alt} tekrar. Ağırlık aynı, tükenişe en az 3 tekrar kala bitir.` };
      }
      if (!aralik) return { durum: "tukenis", kg: ond(kgSon), set: null, mesaj: `${agirlikYaz(kgSon)} kg ile geçen seferki ${enCok} tekrarı geçmeyi dene.` };
      const [alt, ust] = aralik;
      const tahmin = Math.min(...calisan.map(s => s.tekrar)) + (rirSon - rir);
      const e1 = Math.min(...calisan.map(s => s.kg * (1 + (s.tekrar + rirSon) / 30)));
      const adim = artis(hareket, kgSon);
      if (tahmin >= ust) {
        const kg = ond(kgSon + adim);
        if (30 * (e1 / kg - 1) - rir >= alt) return { durum: "artir", kg, set: null,
          mesaj: `Geçen sefer ${agirlikYaz(kgSon)} kg ile bütün setlerde ${ust} tekrara ulaştın. Bugün ${agirlikYaz(kg)} kg dene; ${alt} tekrardan başlaman normal.` };
        return { durum: "tekrar", kg: ond(kgSon), set: null,
          mesaj: `${agirlikYaz(kg)} kg bu harekette büyük bir sıçrama. ${agirlikYaz(kgSon)} kg ile bütün setlerde ${ust + 2} tekrara çık, sonra ağırlığı artır.` };
      }
      if (tahmin < alt) {
        const hedef = ond(Math.max(Math.floor(e1 / (1 + (alt + rir) / 30) / adim) * adim, adim));
        const onceki = seanslar.length > 1 ? seanslar[1][1].filter(s => s.kg === kgSon) : [];
        const tekrarlayan = onceki.length > 0 && Math.min(...onceki.map(s => s.tekrar)) + seanslar[1][0] - rir < alt;
        if (hedef < kgSon && (tahmin <= alt - 2 || tekrarlayan)) return { durum: "azalt", kg: hedef, set: null,
          mesaj: `Bu hafta hedefin tükenişe ${rir} tekrar kala; ${agirlikYaz(kgSon)} kg ile ${alt} tekrara ulaşman zor görünüyor. ${agirlikYaz(hedef)} kg ile ${aralikMetni(alt, ust)} tekrar yap.` };
        return { durum: "koru", kg: ond(kgSon), set: null, mesaj: `${agirlikYaz(kgSon)} kg'da kal; bu sefer bütün setlerde en az ${alt} tekrar hedefle.` };
      }
      return { durum: "tekrar", kg: ond(kgSon), set: null, mesaj: `${agirlikYaz(kgSon)} kg ile bir tekrar daha ekle. Bütün setler ${ust} tekrara gelince ağırlığı artırırsın.` };
    }

    /* ---------- kendi programı (atafit/kendi.py): girilen programı denetler, hareketlerini koruyarak düzeltir ---------- */
    const KD = K.kendi;
    const al = (o, k) => Object.prototype.hasOwnProperty.call(o, k) ? o[k] : undefined;
    const kopya = x => JSON.parse(JSON.stringify(x));
    // Python sorted() gibi: kod noktasına göre
    const kodSirala = dizi => dizi.sort((a, b) => {
      const x = Array.from(a, c => c.codePointAt(0)), y = Array.from(b, c => c.codePointAt(0));
      for (let i = 0; i < Math.min(x.length, y.length); i++) if (x[i] !== y[i]) return x[i] - y[i];
      return x.length - y.length;
    });
    // str.casefold; Türkçe İ küçülünce i + birleşen nokta (U+0307) olur ("İncline"): nokta atılır (kendi.py _katla)
    const katlaAd = m => m.toLowerCase().replace(/ß/g, "ss").replace(/ς/g, "σ").replace(/\u0307/g, "");
    const adTemiz = m => String(m || "").split(/\s+/).filter(Boolean).join(" ");
    const kisalt = m => Array.from(m).slice(0, KD.ad_ust).join("");
    const tamMi = x => typeof x === "number" && Number.isInteger(x);
    const sayiMi = x => typeof x === "number" && !Number.isNaN(x);
    const dizi = x => Array.isArray(x) ? x : typeof x === "string" ? Array.from(x) : [];
    const KAS_BOLGE = {};
    for (const [b, kaslar] of Object.entries(D.bolge_kas)) for (const k of kaslar) KAS_BOLGE[k] = b;
    const KUCUK = {};
    for (const ad of Object.keys(D.kas_katki)) KUCUK[katlaAd(ad)] = ad;

    function kendiTani(ad) {
      const a = katlaAd(adTemiz(ad));
      return al(KUCUK, a) || al(KD.es_ad, a) || null;
    }
    const seviyeBul = yil => yil < 1 ? 1 : yil < 3 ? 2 : 3;
    function bolgeBul(hareket) {
      for (const i of [0, 3]) for (const v of Object.values(K.hareketler)) if (v[i] === hareket && v[1] !== "kardiyo") return v[1];
      const katki = D.kas_katki[hareket][1];
      const ana = Object.keys(katki).filter(k => k in KAS_BOLGE);
      if (!ana.length) {
        const k = Object.keys(katki).find(k => al(KD.ek_kas_bolge, k) !== undefined);
        return k === undefined ? "" : KD.ek_kas_bolge[k];
      }
      let kas = ana.find(k => katki[k] >= 1);
      if (kas === undefined) kas = ana.reduce((a, b) => katki[b] > katki[a] ? b : a);
      return KAS_BOLGE[kas];
    }

    function kendiBilgi(bilgi) {
      const b = bilgi || {};
      const seans = b.seans;
      if (!tamMi(seans) || !(KD.seans_araligi[0] <= seans && seans <= KD.seans_araligi[1]))
        throw new Error("Site haftada 2-6 antrenmanlık programları denetleyebiliyor.");
      let deneyim = b.deneyim;
      deneyim = sayiMi(deneyim) && KD.deneyim_sinir[0] <= deneyim && deneyim <= KD.deneyim_sinir[1] ? deneyim : null;
      let seviye = b.seviye;
      seviye = tamMi(seviye) && 1 <= seviye && seviye <= 3 ? seviye : seviyeBul(deneyim || 0);
      const hedef = typeof b.hedef === "string" && al(K.hedef_ayar, b.hedef) ? b.hedef : "kas_kazanimi";
      const oncelik = [];
      for (const x of dizi(b.oncelik)) if (K.bolgeler.includes(x) && !oncelik.includes(x)) oncelik.push(x);
      let dk = b.seans_dk, ss = b.seans_set;
      dk = tamMi(dk) && KD.sure_sinir[0] <= dk && dk <= KD.sure_sinir[1] && dk !== D.sure_ust ? dk : null;
      ss = tamMi(ss) && KD.set_sinir[0] <= ss && ss <= KD.set_sinir[1] && ss !== seansSetUst(null, seviye) ? ss : null;
      const kacinilan = kodSirala([...new Set(dizi(b.kacinilan).filter(a => typeof a === "string" && al(K.hareketler, a) && a !== "kardiyo"))]);
      return { seviye, deneyim, hedef, seans, oncelik: oncelik.slice(0, K.oncelik_siniri[String(seans)]),
               seans_dk: dk, seans_set: ss, kacinilan };
    }

    function tekrarTemiz(metin) {
      const t = String(metin || "").trim().replace(/\s*-\s*/g, "-");
      if (t === "tükenişe kadar") return t;
      const m = /^(\d{1,2})(?:-(\d{1,2}))?$/.exec(t);
      if (!m || Number(m[1]) === 0 || (m[2] !== undefined && Number(m[2]) < Number(m[1]))) return null;
      return t;
    }

    // Girilen programı sitenin program biçimine çevirir; tanınmayan satır sayılmaz, dokunulmaz (kendi.py cozumle)
    function kendiCozumle(ham, bilgi, superset = false) {
      const gunlerHam = (ham || {}).gunler || [];
      if (!gunlerHam.length) throw new Error("En az bir gün gir.");
      if (gunlerHam.length > KD.gun_ust) throw new Error("En çok 7 gün girebilirsin.");
      const oncelikli = new Set(bilgi.oncelik), gunler = [], bilinmeyen = new Set();
      gunlerHam.forEach((g, gi) => {
        const gun = kisalt(adTemiz(g.gun)) || `${gi + 1}. gün`;
        const hareketler = g.hareketler || [];
        if (!hareketler.length) throw new Error(`${gun} gününe en az bir hareket ekle.`);
        if (hareketler.length > KD.hareket_ust) throw new Error(`${gun}: bir günde en çok 20 hareket.`);
        const satirlar = [];
        hareketler.forEach((h, hi) => {
          const yazilan = kisalt(adTemiz(h.ad));
          if (!yazilan) throw new Error(`${gun}: hareket adı boş.`);
          const s = h.set;
          if (!tamMi(s) || !(KD.set_araligi[0] <= s && s <= KD.set_araligi[1])) throw new Error(`${gun} · ${yazilan}: set 1-10 arası olmalı.`);
          const tekrar = tekrarTemiz(h.tekrar);
          if (tekrar === null) throw new Error(`${gun} · ${yazilan}: tekrarı 8-12 gibi yaz.`);
          const dinlenme = h.dinlenme;
          if (!KD.dinlenme_secenekleri.includes(dinlenme)) throw new Error(`${gun} · ${yazilan}: dinlenmeyi listeden seç.`);
          const tani = kendiTani(yazilan);
          const benzer = !tani && typeof h.benzer === "string" && al(D.kas_katki, h.benzer) ? h.benzer : null;
          const kanonik = tani || benzer;
          const satir = { "Bölge": "", Hareket: kanonik || yazilan, Set: s, Tekrar: tekrar, Dinlenme: dinlenme,
                          "Süperset": superset ? String(h.superset || "").slice(0, 10) : "", Ad: yazilan, _id: `${gi}.${hi}` };
          if (kanonik) {
            const bolge = bolgeBul(kanonik);
            satir["Bölge"] = bolge + (oncelikli.has(bolge) ? " ⭐" : "");
            if (al(KUCUK, katlaAd(yazilan)) === kanonik) satir.Ad = kanonik;
            else satir._kilit = true;
            if (benzer) satir.benzer = benzer;
          } else {
            satir._bilinmeyen = true;
            bilinmeyen.add(yazilan);
          }
          satirlar.push(satir);
        });
        gunler.push({ gun, hareketler: satirlar, _gun: gi });
      });
      return { gunler, gun_sayisi: bilgi.seans,
               kisisel: { seans_dk: bilgi.seans_dk, seans_set: bilgi.seans_set, kacinilan: [...bilgi.kacinilan] },
               koruma: false, mezosiklus: mezosiklus(bilgi.seviye), art_arda: bilgi.seans >= 4, bilinmeyen: kodSirala([...bilinmeyen]) };
    }

    function kendiDenetle(prog, bilgi) {
      const d = denetle(prog, bilgi.seviye, bilgi.oncelik);
      d.bilinmeyen = kodSirala([...new Set(d.bilinmeyen)]);
      const notlar = ["Hafif hafta Takip'in 5 haftalık döngüsünden gelir: 5. hafta setler yarıya iner."];
      const gunler = prog.gunler;
      const dl = gunler.filter(g => g.hareketler.some(h => h.Hareket === "Deadlift")).length;
      const haftada = dl * bilgi.seans / Math.max(gunler.length, 1);
      if (dl === 1 && haftada > 1 + 1e-9)
        notlar.push(`Deadlift tek günde ama döngü yüzünden haftada ${String(yuvarla(haftada, 0.5)).replace(".", ",")} kez geliyor; iki haftada bir yap.`);
      if (bilgi.seviye === 1 && bilgi.seans > 3) notlar.push("Yeni başlayana haftada en çok 3 antrenman öneriliyor.");
      d.notlar = notlar;
      return d;
    }

    function kendiDisari(prog) {
      // çifti kalmayan süperset etiketi düşer
      return prog.gunler.map(g => ({ gun: g.gun, hareketler: g.hareketler.map(h => {
        const s = { ad: h.Ad, set: h.Set, tekrar: h.Tekrar, dinlenme: h.Dinlenme,
                    superset: g.hareketler.filter(x => x["Süperset"] === h["Süperset"]).length === 2 ? h["Süperset"] : "" };
        if (h.benzer) s.benzer = h.benzer;
        return s;
      }) }));
    }

    const ALANLAR = [["Set", "set"], ["Tekrar", "tekrar"], ["Dinlenme", "dinlenme"]];
    const OLCUT = Object.fromEntries(D.olcutler.map(o => [o.id, o]));
    const OLCUT_SIRA = ["teshis", ...D.olcutler.map(o => o.id), "hacim_koru"];
    const gecenler = d => new Set(d.olcutler.filter(o => o.gecti).map(o => o.id));
    const imza = p => JSON.stringify(p.gunler.map(g => [g._gun, g.hareketler.map(h => [h._id, h.Hareket, h.Set, h.Tekrar, h.Dinlenme])]));
    const kayit = h => h._bilinmeyen ? null : (al(D.kas_katki, h.Hareket) || null);
    const agirMi = (h, kalip) => { const k = kayit(h); return Boolean(k) && k[0] === "cok" && k[2] === kalip && !D.agir_disi.includes(h.Hareket); };
    const listeler = q => q.gunler.map(g => [g.gun, g.hareketler]);
    function* permutasyonlar(d) {
      if (d.length <= 1) { yield d.slice(); return; }
      for (let i = 0; i < d.length; i++) for (const p of permutasyonlar([...d.slice(0, i), ...d.slice(i + 1)])) yield [d[i], ...p];
    }

    // Programın kopyası üzerinde birimleri sırayla dener; önce geçen bir ölçütü düşüren birim atılır (kendi.py _Duzeltici)
    // ekleme=false: set ya da hareket ekleyen adım yok; teshis: hedefli değişikliğin gerekçesi
    class Duzeltici {
      constructor(prog, bilgi, ekleme = true, teshis = null) {
        this.b = bilgi; this.ekleme = ekleme; this.teshis = teshis;
        this.p = kopya(prog);
        this.kisisel = prog.kisisel;
        this.artArda = prog.art_arda !== false;
        const site = donguAraligi(bilgi.seviye, bilgi.seans, prog.gunler.length, bilgi.oncelik, this.kisisel, false);
        this.site = site;
        const [hacim, , seansEn] = donguHacmi(prog.gunler);
        this.aralik = {};
        for (const [k, [a, u]] of Object.entries(site)) this.aralik[k] = [seansEn[k] > D.seans_ust ? Math.max(a, Math.min(hacim[k], u)) : a, u];
        this.koru = D.kaslar.some(k => this.aralik[k][0] > site[k][0] + 1e-9);
        this.d = this.denetle(this.p);
        this.dokunan = new Map();
        this.no = 0;
        const k = bilgi.kacinilan;
        this.kacAd = new Set([...k.map(a => K.hareketler[a][0]), ...[...gorunenKacinilan(k, bilgi.seviye)].map(a => gorunenAd(a, bilgi.seviye))]);
      }
      denetle(q) { return denetle(q, this.b.seviye, this.b.oncelik); }
      gecti(olcut) { return gecenler(this.d).has(olcut); }

      dene(islem, etiketler, basari = null, satirEtiketi = null) {
        const q = kopya(this.p);
        if (islem(q) === false) return false;
        let no = this.no;
        for (const g of q.gunler) for (const h of g.hareketler) if (!("_id" in h)) { no += 1; h._id = `y${no}`; }
        if (imza(q) === imza(this.p)) return false;
        const d = this.denetle(q), onceki = gecenler(this.d), sonra = gecenler(d);
        if (![...onceki].every(x => sonra.has(x)) || (basari && !basari(q))) return false;
        let gerekce = etiketler.filter(e => e !== "hacim_koru" && !onceki.has(e));
        if (etiketler.includes("hacim_koru") && this.koru) gerekce.push("hacim_koru");
        if (!gerekce.length) gerekce = etiketler.filter(e => e !== "hacim_koru").slice(0, 1);
        this.isaretle(this.p, q, gerekce, satirEtiketi && ((alan, e, h) => satirEtiketi(alan, e, h, gerekce)));
        this.p = q; this.d = d; this.no = no;
        return true;
      }

      // Olmazsa aynı birimde sitenin alt hedeflerine hacim dengesiyle bir daha dener (kendi.py _dene_telafili)
      deneTelafili(islem, etiketler, basari = null, anaEtiketi = null) {
        if (this.dene(islem, etiketler, basari, anaEtiketi)) return true;
        if (!this.ekleme) return false;
        const ana = {};
        const telafi = q => {
          if (islem(q) === false) return false;
          ana.id = new Map(); ana.yeni = new Set();
          for (const g of q.gunler) for (const h of g.hareketler) { if ("_id" in h) ana.id.set(h._id, { ...h }); else ana.yeni.add(h); }
          this.denge(q, this.site);
        };
        const eksik = this.eksikEtiketi();
        const acik = ["hacim_alt", "frekans"].filter(x => !this.gecti(x));
        const etiket = (alan, e, h, gerekce) => {
          let bu;
          if (alan === "ekle") bu = ana.yeni.has(h);
          else if (alan === "cikar") bu = !ana.id.has(e._id);
          else bu = (ana.id.get(h._id) || e)[alan] !== e[alan];
          if (bu) return anaEtiketi ? anaEtiketi(alan, e, h, gerekce) : gerekce;
          const r = eksik(h || e, acik);
          return r.length ? r : ["hacim_koru"];
        };
        return this.dene(telafi, etiketler, basari, etiket);
      }

      isaretle(eski, yeni, etiket, satirEtiketi = null) {
        const ekle = (anahtar, alan, e = null, h = null) => {
          const r = satirEtiketi && (e || h) ? satirEtiketi(alan, e, h) : etiket;
          if (!this.dokunan.has(anahtar)) this.dokunan.set(anahtar, []);
          this.dokunan.get(anahtar).push(...r);
        };
        if (JSON.stringify(eski.gunler.map(g => g._gun)) !== JSON.stringify(yeni.gunler.map(g => g._gun))) ekle("gun_sirasi", null);
        const eg = new Map(eski.gunler.map(g => [g._gun, g]));
        for (const g of yeni.gunler) {
          const er = new Map(eg.get(g._gun).hareketler.map(h => [h._id, h]));
          const yr = new Map(g.hareketler.map(h => [h._id, h]));
          for (const h of g.hareketler) {
            const e = er.get(h._id);
            if (e === undefined) { ekle(`${h._id}|ekle`, "ekle", null, h); continue; }
            for (const alan of ["Hareket", "Set", "Tekrar", "Dinlenme"]) if (e[alan] !== h[alan]) ekle(`${h._id}|${alan}`, alan, e, h);
          }
          for (const [i, e] of er) if (!yr.has(i)) ekle(`${i}|cikar`, "cikar", e, null);
          const a = [...er.keys()].filter(i => yr.has(i)), b = g.hareketler.map(h => h._id).filter(i => er.has(i));
          if (JSON.stringify(a) !== JSON.stringify(b)) ekle(`${g._gun}|sira`, null);
        }
      }

      yeniSatir(anahtar, setSayisi = null) {
        const r = satir(anahtar, this.b.seviye, this.b.hedef, this.b.oncelik, setSayisi);
        r.Ad = r.Hareket;
        r._anahtar = anahtar;
        return r;
      }
      static yerSirasi(liste, kas) {
        const seans = seansHacmi(liste);
        return K.her_gune.includes(kas) || seans[kas] >= 1 ? 0 : KD.komsu_kas[kas].some(k => seans[k] >= 1) ? 1 : 2;
      }
      // Eklenecek hareket için günün sırası: kasın günü, sonra komşu kasın günü; aynı sırada az hareketli gün önce.
      // Programda kası ya da komşu kasını çalıştıran gün varken diğer günler en sona kalır; siki'de hiç eklenmez (null)
      static yer(listeler, gi, kas, siki = false) {
        const sira = listeler.map(l => Duzeltici.yerSirasi(l, kas));
        if (sira[gi] === 2 && Math.min(...sira) < 2) return siki ? null : 300 + listeler[gi].length;
        return sira[gi] * 100 + listeler[gi].length;
      }
      bolge(ad) { const b = bolgeBul(ad); return b + (this.b.oncelik.includes(b) ? " ⭐" : ""); }

      ekle(q, anahtar, kas, sinirsiz = false) {
        const yeni = this.yeniSatir(anahtar);
        if (this.kacAd.has(yeni.Hareket)) return false;
        const gunler = q.gunler;
        const katki = Object.entries(D.kas_katki[yeni.Hareket][1]).filter(([m]) => D.kaslar.includes(m));
        const hacim = donguHacmi(gunler)[0];
        const adlar = gunler.map(g => g.hareketler.map(h => h.Hareket)), ls = gunler.map(g => g.hareketler);
        let en = null;
        gunler.forEach((g, gi) => {
          const liste = g.hareketler, yer = Duzeltici.yer(ls, gi, kas);
          if (yer === null || liste.some(h => h.Hareket === yeni.Hareket) || komsuAgir(adlar, gi, yeni.Hareket, this.artArda)) return;
          const seans = seansHacmi(liste);
          for (let n = yeni.Set; n > 0; n--) {
            if (!sinirsiz && katki.some(([m, c]) => seans[m] + c * n > D.seans_ust || hacim[m] + c * n > this.aralik[m][1])) continue;
            const a = [yer, seansSuresi([...liste, { ...yeni, Set: n }]), gi, n];
            if (!en || kucukMu(a, en)) en = a;
            break;
          }
        });
        if (!en) return false;
        yeni.Set = en[3];
        const liste = gunler[en[2]].hareketler;
        liste.splice(eklemeYeri(liste, anahtar), 0, yeni);
        return true;
      }
      tasma(q) {
        const b = this.b;
        tasmaDuzelt(listeler(q), b.seviye, b.oncelik, this.kisisel, b.seans, false, b.hedef, this.aralik, false);
      }
      denge(q, aralik, yeniSet = null, kendiGunu = false) {
        const b = this.b, l = listeler(q);
        const satirYap = a => { const r = this.yeniSatir(a); if (yeniSet) r.Set = Math.min(r.Set, yeniSet); return r; };
        const dengele = siki => hacimDengele(l, b.seviye, b.oncelik, satirYap, this.kisisel, b.seans, false, aralik,
          (gi, kas) => Duzeltici.yer(l.map(x => x[1]), gi, kas, siki), this.artArda, false);
        // önce kasın kendi günleri (yeni hareket, sonra kası yarım çalıştıran harekete set), açık kalırsa diğer günler
        dengele(true);
        this.yarim(l, aralik);
        if (!kendiGunu) dengele(false);
      }
      // Kasın günlerinde açık kaldıysa kası yarım çalıştıran harekete set (kendi.py _yarim)
      yarim(l, aralik) {
        const sinir = sureUst(this.kisisel), setUst = seansSetUst(this.kisisel, this.b.seviye);
        for (;;) {
          const seanslar = l.map(([, liste]) => seansHacmi(liste));
          const haftalik = Object.fromEntries(D.kaslar.map(k => [k, seanslar.reduce((t, x) => t + x[k], 0)]));
          const eksikler = D.kaslar.filter(k => haftalik[k] < aralik[k][0] - 1e-9)
            .sort((a, b) => (aralik[b][0] - haftalik[b]) - (aralik[a][0] - haftalik[a]) || D.kaslar.indexOf(a) - D.kaslar.indexOf(b));
          let aday = null;
          for (const kas of eksikler) {
            l.forEach(([, liste], gi) => {
              const sure = seansSuresi(liste);
              liste.forEach((h, hi) => {
                const kayit = al(D.kas_katki, h.Hareket), c = kayit ? kayit[1][kas] || 0 : 0;
                if (!kayit || !(c > 0 && c < 1) || h.Set >= K.en_fazla_set || h._bilinmeyen) return;
                const katki = Object.entries(kayit[1]).filter(([m]) => D.kaslar.includes(m));
                if (katki.some(([m, x]) => haftalik[m] + x > aralik[m][1] + 1e-9 || seanslar[gi][m] + x > D.seans_ust + 1e-9)) return;
                if (sure + setSuresi(h) > sinir + 1e-9 || seansSeti(liste) + 1 > setUst) return;
                const a = [h.Set, sure, gi, hi];
                if (!aday || kucukMu(a, aday)) aday = a;
              });
            });
            if (aday) break;
          }
          if (!aday) return;
          l[aday[2]][1][aday[3]].Set += 1;
        }
      }
      eksikEtiketi() {
        const b = this.b, gunler = this.p.gunler;
        const haftalik = hacimHesapla(gunler, b.seans)[0];
        const hedef = hedefAraligi(b.seviye, b.seans, b.oncelik, this.kisisel, gunler.length, false);
        const eksik = new Set(D.kaslar.filter(k => haftalik[k] < hedef[k][0] - 1e-9));
        const dongude = donguHacmi(gunler)[1];
        const seyrek = new Set(D.kaslar.filter(k => dongude[k] < 1));
        return (h, izinli) => {
          const kaslar = Object.entries((kayit(h) || ["", {}, null])[1]).filter(([, c]) => c > 0).map(([m]) => m);
          return [["hacim_alt", eksik], ["frekans", seyrek]].filter(([x, kume]) => izinli.includes(x) && kaslar.some(m => kume.has(m))).map(([x]) => x);
        };
      }
      static dinlenmeEtiketi(alan, e, h, gerekce) {
        return alan === "Dinlenme" ? ["dinlenme"] : alan === "Set" || alan === "cikar" ? ["sure"] : gerekce;
      }
      // uzun pozisyon / temel kalıp eklemesi: ona yer açmak için kesilen set seans sınırı yüzünden
      static eklemeEtiketi(alan, e, h, gerekce) {
        return alan === "Set" || alan === "cikar" ? ["sure"] : gerekce;
      }
      degistir(h, ad) { h.Hareket = h.Ad = ad; h["Bölge"] = this.bolge(ad); }

      calistir() {
        const b = this.b, hedef = b.hedef;
        if (!this.gecti("dinlenme")) {
          for (let gi = 0; gi < this.p.gunler.length; gi++) {
            const dinlenme = q => {
              let degisti = false;
              for (const h of q.gunler[gi].hareketler) {
                const k = kayit(h), x = sn(h.Dinlenme);
                if (!k || x === null) continue;
                if (k[0] === "cok" && x < 120) { h.Dinlenme = K.dinlenme[hedef].yardimci; degisti = true; }
                else if (x < 60) { h.Dinlenme = K.dinlenme[hedef].izole; degisti = true; }
              }
              if (!degisti) return false;
              this.tasma(q);
            };
            this.deneTelafili(dinlenme, ["dinlenme"], null, Duzeltici.dinlenmeEtiketi);
          }
        }
        if (b.seviye === 1 && !this.gecti("baslangic"))
          this.dene(q => {
            for (const g of q.gunler) for (const h of g.hareketler) {
              const k = kayit(h);
              if (k && h.Tekrar === "tükenişe kadar") h.Tekrar = K.tekrar_baslangic[k[0] === "cok" ? "yardimci" : "izole"];
            }
          }, ["baslangic"]);
        if (!this.gecti("toparlanma")) this.toparlanmaDuzelt();
        if (!["hacim_ust", "seans_hacmi", "sure"].every(o => this.gecti(o))) this.deneTelafili(q => { this.tasma(q); }, ["hacim_ust", "seans_hacmi", "sure"]);
        for (const kas of D.uzun_zorunlu)
          if (!this.p.gunler.some(g => g.hareketler.some(h => D.uzun_pozisyon[kas].includes(h.Hareket)))) this.uzun(kas);
        if (this.ekleme && !this.gecti("temel")) this.temel();
        if (this.ekleme && !["hacim_alt", "frekans"].every(o => this.gecti(o))) {
          const eksik = this.eksikEtiketi();
          this.dene(q => { this.denge(q, this.site); }, ["hacim_alt", "frekans"], null, (alan, e, h, g) => {
            const r = eksik(h || e, g);
            if (r.length) return r;
            const x = g.filter(y => y === "hacim_alt");
            return x.length ? x : g.slice(0, 1);
          });
        }
        this.hacimKoru();
        if (!this.gecti("oncelik")) for (const bolge of b.oncelik) this.oncelik(bolge);
        if (!this.gecti("siralama"))
          for (let gi = 0; gi < this.p.gunler.length; gi++) this.dene(q => Duzeltici.sirala(q.gunler[gi].hareketler), ["siralama"]);
      }

      hacimKoru() {
        const hacim = donguHacmi(this.p.gunler)[0];
        if (this.ekleme && this.koru && D.kaslar.some(k => hacim[k] < this.aralik[k][0] - 1e-9)) this.dene(q => { this.denge(q, this.aralik); }, ["hacim_koru"]);
      }
      // teşhisin hedefli birimleri (kendi.py set_ekle, yigilma, tekrar_dalgala)
      setEkle(kas, hedefler = []) {
        const n = this.p.gunler.length, hacim = donguHacmi(this.p.gunler)[0], ek = Math.max(1, Math.floor(2 * n / this.b.seans + 1e-9));
        const aralik = Object.fromEntries(Object.entries(this.site).map(([k, [a, u]]) => [k, [hedefler.includes(k) ? hacim[k] : Math.min(a, hacim[k]), u]]));
        aralik[kas] = [Math.min(hacim[kas] + ek, this.site[kas][1]), this.site[kas][1]];
        const basari = q => {
          const sonra = donguHacmi(q.gunler)[0];
          return sonra[kas] > hacim[kas] + 1e-9 && D.kaslar.every(k => k === kas || sonra[k] >= aralik[k][0] - 1e-9);
        };
        this.dene(q => { this.denge(q, aralik, ek, true); }, ["teshis"], basari,
          (alan, e, h) => alan === "ekle" || (alan === "Set" && h.Set > e.Set) ? ["teshis"] : ["sure"]);
      }
      yigilma(kaslar) {
        const b = this.b, hacim = donguHacmi(this.p.gunler)[0], sinirsiz = { seans_dk: 1e6, seans_set: 1e6 };
        const ust = Object.fromEntries(D.kaslar.map(k => [k, [0, kaslar.includes(k) ? this.site[k][1] : 1e6]]));
        const koru = Object.fromEntries(Object.entries(this.site).map(([k, [a, u]]) =>
          [k, [kaslar.includes(k) ? Math.floor(0.9 * Math.min(hacim[k], u)) : Math.min(hacim[k], a), u]]));
        const yalniz = Object.fromEntries(Object.entries(koru).map(([k, [a, u]]) => [k, [kaslar.includes(k) ? a : 0, u]]));
        const fazla = q => {
          const [h, , en] = donguHacmi(q.gunler);
          return kaslar.reduce((t, k) => t + Math.max(0, h[k] - this.site[k][1]) + Math.max(0, en[k] - D.seans_ust), 0);
        };
        const once = fazla(this.p);
        for (const tasi of this.ekleme ? [yalniz, koru, null] : [null]) {
          const tamam = this.dene(q => {
            tasmaDuzelt(listeler(q), b.seviye, b.oncelik, sinirsiz, b.seans, false, b.hedef, ust, false);
            if (tasi) this.denge(q, tasi);
          }, ["teshis"], q => fazla(q) < once - 1e-9,
            (alan, e, h) => alan === "ekle" || (alan === "Set" && h.Set > e.Set) ? ["hacim_koru"] : ["teshis"]);
          if (tamam) return;
        }
      }
      tekrarDalgala(hareket) {
        this.dene(q => {
          const l = q.gunler.flatMap(g => g.hareketler).filter(h => h.Hareket === hareket && !h._bilinmeyen);
          if (!l.length) return false;
          if (l.length === 1) {
            const m = /^(\d{1,2})(?:-(\d{1,2}))?$/.exec(l[0].Tekrar);
            l[0].Tekrar = KD.dalga[m && Number(m[2] ?? m[1]) <= 6 ? 1 : 0];
          } else [l[0].Tekrar, l[1].Tekrar] = KD.dalga;
        }, ["teshis"]);
      }

      cakismalar(q) {
        const n = q.gunler.length;
        if (n < 2 || !this.artArda) return [];
        const agir = q.gunler.map(g => agirKaliplar(g.hareketler)), sonuc = [];
        for (let i = 0; i < (n > 2 ? n : 1); i++)
          for (const k of [...agir[i]].filter(x => agir[(i + 1) % n].has(x)).sort()) sonuc.push([i, (i + 1) % n, k]);
        return sonuc;
      }
      toparlanmaDuzelt() {
        const n = this.p.gunler.length;
        if (this.artArda && n > 2 && this.cakismalar(this.p).length) {
          const agir = this.p.gunler.map(g => agirKaliplar(g.hareketler));
          let en = null;
          for (const perm of permutasyonlar([...Array(n - 1).keys()].map(i => i + 1))) {
            const s = [0, ...perm];
            if (s.some((x, i) => [...agir[x]].some(k => agir[s[(i + 1) % n]].has(k)))) continue;
            let ters = 0;
            for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) if (s[i] > s[j]) ters++;
            if (!en || ters < en[0]) en = [ters, s];
          }
          if (en) this.dene(q => { q.gunler = en[1].map(i => q.gunler[i]); }, ["toparlanma"]);
        }
        const denenen = new Set();
        for (;;) {
          const kalan = this.cakismalar(this.p).filter(c => !denenen.has(`${this.p.gunler[c[0]]._gun}|${this.p.gunler[c[1]]._gun}|${c[2]}`));
          if (!kalan.length) break;
          const [i, j, k] = kalan[0];
          const ai = this.p.gunler[i]._gun, aj = this.p.gunler[j]._gun;
          denenen.add(`${ai}|${aj}|${k}`);
          const setler = [i, j].map(x => this.p.gunler[x].hareketler.filter(h => agirMi(h, k)).reduce((t, h) => t + h.Set, 0));
          const gi = setler[0] < setler[1] ? i : j;
          const basari = q => {
            const yer = new Map(q.gunler.map(g => [g._gun, g]));
            return !(agirKaliplar(yer.get(ai).hareketler).has(k) && agirKaliplar(yer.get(aj).hareketler).has(k));
          };
          for (const c of [0, 1]) if (this.dene(q => this.hafif(q.gunler[gi].hareketler, k, c), ["toparlanma"], basari)) break;
        }
        // deadlift birden çok günde: ilki kalır, diğerleri RDL (komşuda ağır menteşe varsa back extension)
        const dlGunleri = this.p.gunler.map((g, gi) => g.hareketler.some(h => h.Hareket === "Deadlift") ? gi : -1).filter(x => x >= 0);
        if (dlGunleri.length > 1 && dlGunleri.length * this.b.seans / n > 1 + 1e-9)
          for (const gi of dlGunleri.slice(1)) this.dene(q => this.deadlift(q, gi), ["toparlanma"]);
      }
      hafif(liste, kalip, c) {
        let degisti = false;
        for (const h of liste) {
          if (!agirMi(h, kalip) || h._kilit) continue;
          const adlar = new Set(liste.map(x => x.Hareket));
          const secenek = (al(KD.agir_hafif, h.Hareket) || []).filter(a => !this.kacAd.has(a) && !adlar.has(a));
          if (secenek.length) { this.degistir(h, secenek[Math.min(c, secenek.length - 1)]); degisti = true; }
        }
        return degisti ? undefined : false;
      }
      deadlift(q, gi) {
        const liste = q.gunler[gi].hareketler, adlar = q.gunler.map(g => g.hareketler.map(h => h.Hareket));
        let degisti = false;
        for (const h of liste) {
          if (h.Hareket !== "Deadlift" || h._kilit) continue;
          const mevcut = new Set(liste.map(x => x.Hareket));
          for (const ad of ["Romanian deadlift", "Back extension"]) {
            if (this.kacAd.has(ad) || mevcut.has(ad) || (ad === "Romanian deadlift" && komsuAgir(adlar, gi, ad, this.artArda))) continue;
            this.degistir(h, ad);
            degisti = true;
            break;
          }
        }
        return degisti ? undefined : false;
      }
      uzun(kas) {
        const kural = KD.uzun_ek[kas], seviye = this.b.seviye;
        const basari = q => q.gunler.some(g => g.hareketler.some(h => D.uzun_pozisyon[kas].includes(h.Hareket)));
        const hedef = gorunenAd(kural.hedef, seviye);
        if (!this.kacAd.has(hedef)) {
          for (let gi = 0; gi < this.p.gunler.length; gi++) {
            const g = this.p.gunler[gi];
            if (g.hareketler.some(h => h.Hareket === hedef)) continue;
            const hi = g.hareketler.findIndex(h => kural.kaynak.includes(h.Hareket) && !h._kilit && !h._bilinmeyen);
            if (hi >= 0) {
              if (this.dene(q => { this.degistir(q.gunler[gi].hareketler[hi], hedef); }, ["uzun_pozisyon"], basari)) return;
              break;
            }
          }
        }
        for (const a of this.ekleme ? kural.ek : []) {
          if (this.b.kacinilan.includes(a) || (a === "rdl" && seviye === 1)) continue;
          const ekle = q => { if (!this.ekle(q, a, kas, true)) return false; this.tasma(q); };
          if (this.deneTelafili(ekle, ["uzun_pozisyon"], basari, Duzeltici.eklemeEtiketi)) return;
        }
      }
      temel() {
        const seviye = this.b.seviye;
        for (const k of Object.keys(D.kaliplar)) {
          if (k === "kalca_mentese" && seviye === 1) continue;
          const var_ = q => q.gunler.some(g => g.hareketler.some(h => (kayit(h) || ["", {}, null])[2] === k));
          if (var_(this.p)) continue;
          const a = yerine(KD.temel_ek[k], new Set(this.b.kacinilan), []);
          if (!a || (al(D.kas_katki, gorunenAd(a, seviye)) || ["", {}, null])[2] !== k) continue;
          const ekle = q => { if (!this.ekle(q, a, KD.temel_kas[k], true)) return false; this.tasma(q); };
          this.deneTelafili(ekle, ["temel"], var_, Duzeltici.eklemeEtiketi);
        }
      }
      static dogrudan(h, bolge) {
        const k = kayit(h);
        return Boolean(k) && (D.bolge_kas[bolge] || []).some(m => (k[1][m] || 0) >= 1);
      }
      basta(q, bolge) { return q.gunler.some(g => g.hareketler.slice(0, 2).some(h => Duzeltici.dogrudan(h, bolge))); }
      oncelik(bolge) {
        if (this.basta(this.p, bolge)) return;
        let en = null;
        this.p.gunler.forEach((g, gi) => {
          if (!g.hareketler.some(h => Duzeltici.dogrudan(h, bolge))) return;
          const a = [g.hareketler.slice(0, 2).filter(h => h["Bölge"].includes("⭐")).length, gi];
          if (!en || kucukMu(a, en)) en = a;
        });
        if (!en) return;
        const gi = en[1];
        this.dene(q => {
          const liste = q.gunler[gi].hareketler;
          const [h] = liste.splice(liste.findIndex(x => Duzeltici.dogrudan(x, bolge)), 1);
          const ilk = liste.length ? kayit(liste[0]) : null;
          liste.splice(kayit(h)[0] === "cok" || !ilk || ilk[0] !== "cok" ? 0 : 1, 0, h);
        }, ["oncelik"], q => this.basta(q, bolge));
      }
      static sirala(liste) {
        const rol = h => (kayit(h) || [""])[0];
        const j = liste.findIndex(h => rol(h) === "tek" && !h["Bölge"].includes("⭐"));
        if (j < 0) return false;
        const kuyruk = liste.slice(j);
        liste.splice(j, liste.length - j, ...kuyruk.filter(h => rol(h) === "cok"), ...kuyruk.filter(h => rol(h) !== "cok"));
      }

      gerekce(anahtarlar, once) {
        const etiket = [];
        for (const a of anahtarlar) for (const e of this.dokunan.get(a) || []) if (!etiket.includes(e)) etiket.push(e);
        const detay = Object.fromEntries(once.olcutler.map(o => [o.id, o.detay]));
        return etiket.sort((x, y) => OLCUT_SIRA.indexOf(x) - OLCUT_SIRA.indexOf(y)).map(e => {
          if (e === "teshis") return kopya(this.teshis);
          if (e === "hacim_koru") return { olcut: e, ad: KD.hacim_koru[0], detay: "", kaynak: [...KD.hacim_koru[1]] };
          if (e === "sure") return { olcut: e, ad: OLCUT[e].ad, kaynak: [],
            detay: `senin seans sınırın: ${sureUst(this.kisisel)} dk, ${seansSetUst(this.kisisel, this.b.seviye)} set` };
          return { olcut: e, ad: OLCUT[e].ad, detay: detay[e], kaynak: [...OLCUT[e].kaynak] };
        });
      }
      degisiklikler(prog, once) {
        const ds = [];
        const yeni = k => ds.push({ id: null, tur: null, gun: null, gun_ad: null, satir: null, hareket: null, eski: null, yeni: null,
                                    bolge: null, anahtar: null, onceki: null, sira: null, gerekce: null, ...k });
        const og = new Map(prog.gunler.map(g => [g._gun, g]));
        const sira = this.p.gunler.map(g => g._gun);
        if (JSON.stringify(sira) !== JSON.stringify(prog.gunler.map(g => g._gun)))
          yeni({ tur: "gun_sirasi", eski: prog.gunler.map(g => g.gun), yeni: sira.map(i => og.get(i).gun), sira,
                 gerekce: this.gerekce(["gun_sirasi"], once) });
        const son = new Map(this.p.gunler.map(g => [g._gun, g]));
        for (const g of prog.gunler) {
          const d = g._gun, ad = g.gun;
          const orj = new Map(g.hareketler.map(h => [h._id, h]));
          const f = son.get(d).hareketler, fid = f.map(h => h._id);
          f.forEach((h, i) => {
            const e = orj.get(h._id);
            if (e === undefined) {
              yeni({ tur: "ekle", gun: d, gun_ad: ad, satir: h._id, hareket: h.Ad, yeni: kopya(h), anahtar: h._anahtar ?? null,
                     onceki: i ? fid[i - 1] : null,
                     gerekce: this.gerekce(["ekle", "Hareket", "Set", "Tekrar", "Dinlenme"].map(a => `${h._id}|${a}`), once) });
              return;
            }
            if (e.Hareket !== h.Hareket)
              yeni({ tur: "degistir", gun: d, gun_ad: ad, satir: h._id, hareket: e.Ad, eski: e.Ad, yeni: h.Ad, bolge: h["Bölge"],
                     gerekce: this.gerekce([`${h._id}|Hareket`], once) });
            for (const [alan, tur] of ALANLAR)
              if (e[alan] !== h[alan])
                yeni({ tur, gun: d, gun_ad: ad, satir: h._id, hareket: e.Ad, eski: e[alan], yeni: h[alan],
                       gerekce: this.gerekce([`${h._id}|${alan}`], once) });
          });
          for (const h of g.hareketler)
            if (!fid.includes(h._id))
              yeni({ tur: "cikar", gun: d, gun_ad: ad, satir: h._id, hareket: h.Ad, eski: h.Set, gerekce: this.gerekce([`${h._id}|cikar`], once) });
          const dogal = g.hareketler.map(h => h._id).filter(i => fid.includes(i));
          f.forEach((h, i) => { if (!orj.has(h._id)) dogal.splice(i ? dogal.indexOf(fid[i - 1]) + 1 : 0, 0, h._id); });
          if (JSON.stringify(dogal) !== JSON.stringify(fid)) {
            const adi = new Map(f.map(h => [h._id, h.Ad]));
            yeni({ tur: "sira", gun: d, gun_ad: ad, eski: dogal.map(i => adi.get(i)), yeni: f.map(h => h.Ad), sira: fid,
                   gerekce: this.gerekce([`${d}|sira`], once) });
          }
        }
        ds.forEach((d, n) => { d.id = `d${n + 1}`; });
        return ds;
      }
    }

    const taninan = prog => prog.gunler.some(g => g.hareketler.some(h => !h._bilinmeyen));
    // Teşhisin bulduğu nedene yönelik değişiklikler: tur "az" (+2 set/hafta), "cok", "tekrar" (kendi.py hedefli)
    function kendiHedefli(prog, bilgi, tur, gerekce, kaslar = [], satirlar = [], setEkleme = true) {
      const once = kendiDenetle(prog, bilgi), z = new Duzeltici(prog, bilgi, setEkleme, gerekce);
      if (taninan(prog)) {
        if (tur === "az" && setEkleme) for (const kas of kaslar) z.setEkle(kas, kaslar);
        else if (tur === "cok") z.yigilma(kaslar);
        else if (tur === "tekrar") for (const ad of satirlar) z.tekrarDalgala(ad);
      }
      return { degisiklikler: z.degisiklikler(prog, once), program: z.p };
    }

    // setEkleme=false: yalnız azaltan, değiştiren ve sıralayan adımlar (kişi set kaldıracak durumda değilse)
    function kendiDuzelt(prog, bilgi, setEkleme = true) {
      const once = kendiDenetle(prog, bilgi);
      const z = new Duzeltici(prog, bilgi, setEkleme);
      if (taninan(prog)) z.calistir();
      const sonra = kendiDenetle(z.p, bilgi);
      return { once, sonra, degisiklikler: z.degisiklikler(prog, once), program: z.p,
               duzeltilemedi: sonra.olcutler.filter(o => !o.gecti).map(o => o.id) };
    }

    // Seçilen değişiklikleri özgün programa uygular (kendi.py uygula)
    const ALAN = { set: "Set", tekrar: "Tekrar", dinlenme: "Dinlenme" };
    function kendiUygula(prog, degisiklikler, secilen) {
      const sec = new Set(secilen), p = kopya(prog);
      const gunler = new Map(p.gunler.map(g => [g._gun, g]));
      const ozgun = new Map(prog.gunler.map(g => [g._gun, g.hareketler.map(h => h._id)]));
      const satirlar = new Map(p.gunler.flatMap(g => g.hareketler.map(h => [h._id, h])));
      const ekleOnceki = new Map(degisiklikler.filter(d => d.tur === "ekle").map(d => [d.satir ?? null, d.onceki ?? null]));
      let gunSirasi = null;
      for (const d of degisiklikler) {
        if (!sec.has(d.id)) continue;
        const tur = d.tur;
        if (tur === "gun_sirasi") { gunSirasi = d.sira; continue; }
        const g = gunler.get(d.gun);
        if (g === undefined) continue;
        const liste = g.hareketler;
        if (typeof tur === "string" && al(ALAN, tur)) {
          if (satirlar.has(d.satir)) satirlar.get(d.satir)[ALAN[tur]] = d.yeni;
        } else if (tur === "degistir") {
          const h = satirlar.get(d.satir);
          if (h !== undefined) { h.Hareket = h.Ad = d.yeni; if (d.bolge != null) h["Bölge"] = d.bolge; }
        } else if (tur === "ekle") {
          const yeni = kopya(d.yeni), ids = liste.map(x => x._id);
          let onceki = d.onceki ?? null;
          while (onceki !== null && !ids.includes(onceki)) onceki = ekleOnceki.has(onceki) ? ekleOnceki.get(onceki) : null;
          liste.splice(onceki !== null ? ids.indexOf(onceki) + 1 : 0, 0, yeni);
          satirlar.set(yeni._id, yeni);
        } else if (tur === "cikar") {
          g.hareketler = liste.filter(x => x._id !== d.satir);
        } else if (tur === "sira") {
          const istenen = d.sira || [], mevcut = new Map(liste.map(x => [x._id, x]));
          const yeniListe = istenen.filter(i => mevcut.has(i)).map(i => mevcut.get(i));
          const oz = ozgun.get(d.gun) || [];
          for (const x of liste) {
            if (istenen.includes(x._id)) continue;
            let yer = 0;
            const k = oz.includes(x._id) ? oz.indexOf(x._id) : 0;
            for (let j = k - 1; j >= 0; j--) {
              const ids = yeniListe.map(y => y._id);
              if (ids.includes(oz[j])) { yer = ids.indexOf(oz[j]) + 1; break; }
            }
            yeniListe.splice(yer, 0, x);
          }
          g.hareketler = yeniListe;
        }
      }
      if (gunSirasi && gunSirasi.length)
        p.gunler = [...gunSirasi.filter(i => gunler.has(i)).map(i => gunler.get(i)), ...[...gunler].filter(([i]) => !gunSirasi.includes(i)).map(([, g]) => g)];
      return p;
    }

    // Takip programı: kendi programı 5 haftalık döngüyle izlenir; profil yok, döngü sonunda site programı kurulmaz
    function kendiTakipProgrami(gunler, bilgi, baslangic) {
      return { kaynak: "kendi", hedef: K.hedef_ayar[bilgi.hedef].ad, seviye: bilgi.seviye, mezosiklus: mezosiklus(bilgi.seviye),
               baslangic, seans: bilgi.seans, profil: null, dongu: 1, oncelik: [...bilgi.oncelik],
               bilgi: { deneyim: bilgi.deneyim, hedef: bilgi.hedef, seans_dk: bilgi.seans_dk, seans_set: bilgi.seans_set,
                        kacinilan: [...bilgi.kacinilan] },
               gunler: kopya(gunler) };
    }
    // Program değişince eski seansların günü: eslesme[eskiGun] = yeniGun; eşi olmayan seans 9 (programda olmayan gün)
    const gunEsle = (seanslar, eslesme) => seanslar.map(s => {
      const g = al(eslesme || {}, String(s.gun));
      return { ...s, gun: tamMi(g) && g >= 0 && g <= 9 ? g : 9 };
    });

    /* ---------- haftalık yoklama ve teşhis (atafit/teshis.py) ---------- */
    // Aynı kurallar Python'da; eşikler ve metinler paketten (K.teshis). Eşikler AtaFit'in kararı.
    const T = K.teshis, E = T.esik, N = T.nedenler;
    const gunNo = t => Math.round(Date.parse(t) / 864e5);
    const haftaNo = t => Math.floor((gunNo(t) + 3) / 7);
    const haftaBasi = no => new Date((no * 7 - 3) * 864e5).toISOString().slice(0, 10);
    const topla = x => x.reduce((a, b) => a + b, 0);
    const ort = x => topla(x) / x.length;
    const egim = (xs, ys) => {
      const mx = ort(xs), my = ort(ys);
      const pay = topla(xs.map((x, i) => (x - mx) * (ys[i] - my))), payda = topla(xs.map(x => (x - mx) * (x - mx)));
      return payda ? pay / payda : 0;
    };
    const yuzde = logFark => ond((Math.exp(logFark) - 1) * 100, 1);
    const aralikDizi = (a, b) => Array.from({ length: Math.max(0, b - a) }, (_, i) => a + i);
    const doluMu = s => s.hareketler.some(h => h.setler.some(x => (x.tekrar || 0) > 0));

    // Hafta no → cevap: haftalık cevap önce, "son 4 hafta" cevabı boş ya da atlanmış haftaları doldurur
    function yoklamaHaritasi(yoklamalar) {
      const harita = new Map(yoklamalar.filter(y => (y.donem || 1) === 1).map(y => [haftaNo(y.hafta), y]));
      for (const y of yoklamalar) if ((y.donem || 1) > 1) {
        const son = haftaNo(y.hafta);
        for (const h of aralikDizi(son - y.donem + 1, son + 1)) if (!harita.has(h) || harita.get(h).atlandi) harita.set(h, y);
      }
      return harita;
    }
    const haricHaftalar = harita => new Set([...harita].filter(([, y]) => y.haric).map(([h]) => h));
    const cevaplar = (harita, bas, son, alan) => aralikDizi(bas, son)
      .filter(h => harita.has(h) && !harita.get(h).atlandi && !harita.get(h).haric && (harita.get(h)[alan] ?? null) !== null)
      .map(h => [h, harita.get(h)[alan]]);

    function haftalikE1rm(seanslar, haric, w, hareket) {
      const haftalar = new Map();
      for (const s of seanslar) {
        const h = haftaNo(s.tarih);
        if (s.deload || haric.has(h) || h >= w) continue;
        for (const x of s.hareketler) {
          if (hareket !== null && x.ad !== hareket) continue;
          const aralik = aralikCoz(x.tekrar);
          if (!aralik || aralik[1] > E.yontem_ust) continue;
          for (const k of x.setler) {
            const kg = k.kg || 0, tekrar = k.tekrar || 0;
            if (kg <= 0 || !(tekrar > 0 && tekrar <= E.tekrar_ust)) continue;
            const v = Math.log(kg * (1 + tekrar / 30)), a = `${x.ad}|${x.tekrar}`;
            if (!haftalar.has(h)) haftalar.set(h, new Map());
            const d = haftalar.get(h);
            if (!d.has(a) || v > d.get(a)) d.set(a, v);
          }
        }
      }
      return haftalar;
    }
    // Kuvvet endeksi: hareketlerin haftalık en iyi tahmini 1RM'inin zincirleme log değişimi (teshis.py endeks)
    function endeks(seanslar, yoklamalar, bugun, hareket = null) {
      const w = haftaNo(bugun), haftalar = haftalikE1rm(seanslar, haricHaftalar(yoklamaHaritasi(yoklamalar)), w, hareket);
      const idmanli = [...new Set(seanslar.filter(doluMu).map(s => haftaNo(s.tarih)))].sort((a, b) => a - b);
      let noktalar = [], son = new Map(), onceki = null;
      [...haftalar.keys()].sort((a, b) => a - b).forEach((h, i) => {
        const bu = haftalar.get(h);
        if (onceki !== null) {
          const yol = idmanli.filter(x => onceki <= x && x <= h);
          if (yol.some((x, j) => j > 0 && x - yol[j - 1] > E.ara)) { noktalar = []; son = new Map(); }
        }
        const aktif = [...son].filter(([, [j]]) => i - j <= E.aktif).map(([k]) => k);
        let deger = 0;
        if (noktalar.length) {
          const fark = topla(aktif.filter(k => bu.has(k)).map(k => bu.get(k) - son.get(k)[1]));
          deger = noktalar[noktalar.length - 1].deger + (aktif.length ? fark / aktif.length : 0);
        }
        for (const [k, v] of bu) son.set(k, [i, v]);
        noktalar.push({ hafta: h, deger, aktif: [...son.values()].filter(([j]) => i - j < E.aktif).length });
        onceki = h;
      });
      return noktalar;
    }
    function dususBul(noktalar, w) {
      const n = E.dusus_hafta;
      if (!noktalar.length || noktalar[noktalar.length - 1].hafta < w - E.taze) return null;
      const v = noktalar.map(x => x.deger);
      let fark = null;
      for (let i = v.length - 1; i > v.length - 1 - n; i--) {
        const onceki = aralikDizi(Math.max(0, i - n + 1 - E.dusus_onceki), i - 2 * n + 2).map(j => ort(v.slice(j, j + n)));
        if (!onceki.length) return null;
        const f = ort(v.slice(i - n + 1, i + 1)) - Math.max(...onceki);
        if (f >= Math.log(1 - E.dusus) - 1e-9) return null;
        if (fark === null) fark = f;
      }
      return -yuzde(fark);
    }
    function durmaVar(noktalar, w) {
      const son = noktalar.filter(x => x.hafta >= w - E.durma_hafta);
      if (son.length < E.durma_kayit || son[son.length - 1].hafta < w - E.taze) return false;
      return egim(son.map(x => x.hafta - w), son.map(x => x.deger)) <= 1e-9;
    }
    function teshisDeneyim(prog, seanslar, bugun) {
      const b = prog.kaynak === "kendi" ? (prog.bilgi || {}).deneyim : (prog.profil || {}).spor_yili;
      if (typeof b !== "number") return null;
      const gecen = Math.max(0, gunNo(bugun) - gunNo(prog.baslangic)) / 7;
      const yapilan = seanslar.filter(s => s.tarih >= prog.baslangic).length;
      return b + duzenliHafta(yapilan, prog.seans || prog.gunler.length, gecen) / 52;
    }

    function yoklamaSor(seanslar, yoklamalar, bugun) {
      const w = haftaNo(bugun);
      if (yoklamaHaritasi(yoklamalar).has(w - 1)) return null;
      return seanslar.some(s => doluMu(s) && haftaNo(s.tarih) >= w - 2 && haftaNo(s.tarih) < w) ? haftaBasi(w - 1) : null;
    }
    function yoklamaYeter(yoklamalar, bugun) {
      const w = haftaNo(bugun), harita = yoklamaHaritasi(yoklamalar);
      return aralikDizi(w - E.pencere, w).filter(h => harita.has(h) && !harita.get(h).atlandi).length >= E.yoklama_yeter;
    }
    function teshisUyari(prog, seanslar, yoklamalar, mudahaleler, bugun, gizle = null) {
      const w = haftaNo(bugun);
      if ([gizle, ...mudahaleler.map(m => m.tarih)].some(t => t && haftaNo(t) > w - E.pencere)) return null;
      const noktalar = endeks(seanslar, yoklamalar, bugun);
      if (!noktalar.length || noktalar[noktalar.length - 1].aktif < E.aktif_en_az) return null;
      const d = dususBul(noktalar, w);
      if (d !== null) return { tur: "dusus", yuzde: d, metin: `Kuvvetin 3 haftadır önceki en iyinin altında (%${agirlikYaz(d)}).` };
      const yil = teshisDeneyim(prog, seanslar, bugun);
      if (yil !== null && yil < E.durma_deneyim && durmaVar(noktalar, w))
        return { tur: "durma", yuzde: null, metin: "Kuvvetin 12 haftadır artmadı. İlk yılda bu beklenmez." };
      return null;
    }

    // Takip programı denetlenebilir biçimde: [bilgi, program]; denetlenemiyorsa null
    function teshisHazirla(prog) {
      const kisi = prog.kaynak === "kendi", p = prog.profil || {}, b = kisi ? prog.bilgi || {} : p.kisisel || {};
      let bilgi, cozuk;
      try {
        bilgi = kendiBilgi({ seviye: prog.seviye, deneyim: kisi ? b.deneyim : p.spor_yili, hedef: kisi ? b.hedef : p.hedef,
                             seans: prog.seans || prog.gunler.length, oncelik: prog.oncelik, seans_dk: b.seans_dk,
                             seans_set: b.seans_set, kacinilan: b.kacinilan });
        cozuk = kendiCozumle(prog, bilgi, true);
      } catch { return null; }
      if (!kisi && b.set_tavani) cozuk.kisisel.set_tavani = b.set_tavani;
      return [bilgi, cozuk];
    }
    function teshisKasi(hareket) {
      const k = al(D.kas_katki, hareket);
      const bulunan = k && Object.entries(k[1]).find(([m, c]) => c >= 1 && D.kaslar.includes(m));
      return bulunan ? bulunan[0] : null;
    }
    function yorgunMu(harita, w) {
      const son = cevaplar(harita, w - E.pencere, w, "yorgunluk").map(x => x[1]).slice(-2);
      if (!son.length) return false;
      if (son.every(y => y >= E.yorgun)) return true;
      const onceki = cevaplar(harita, w - 12, w, "yorgunluk").map(x => x[1]).slice(0, -2);
      return onceki.length >= 4 && ort(son) >= Math.max(3, ort(onceki) + 1) - 1e-9;
    }
    function kiloHizi(harita, w) {
      const t = aralikDizi(w - E.pencere, w).filter(h => harita.has(h) && harita.get(h).kilo && haftaNo(harita.get(h).hafta) === h)
        .map(h => [h, harita.get(h).kilo]);
      return t.length < E.kilo_kayit ? null : egim(t.map(x => x[0] - w), t.map(x => x[1])) / ort(t.map(x => x[1]));
    }
    // Takip'in "ağırlığı artır" dediği ama ağırlığın artmadığı seanslar (son 8 hafta); son öneri uygulandıysa 0
    function artmayanSeans(seanslar, ad, w) {
      let gecmis = [], sayi = 0;
      for (const s of seanslar) {
        const x = s.hareketler.find(y => y.ad === ad);
        if (s.deload || !x) continue;
        const agirlik = x.setler.filter(k => (k.kg || 0) > 0 && (k.tekrar || 0) > 0).map(k => k.kg);
        if (!agirlik.length) continue;
        const rir = s.rir ?? 2;
        if (gecmis.length && haftaNo(s.tarih) >= w - E.artir_hafta) {
          const o = ilerlemeOner(ad, x.tekrar, gecmis, false, rir);
          if (o.durum === "artir") sayi = Math.max(...agirlik) < o.kg - 1e-9 ? sayi + 1 : 0;
        }
        gecmis = [{ rir, setler: x.setler }, ...gecmis].slice(0, 3);
      }
      return sayi;
    }
    function ayniTekrar(seanslar, ad, tekrar, haric, w) {
      const haftalar = new Map();
      for (const s of seanslar) {
        const h = haftaNo(s.tarih);
        if (s.deload || haric.has(h) || h >= w) continue;
        for (const x of s.hareketler) if (x.ad === ad) {
          if (!haftalar.has(h)) haftalar.set(h, new Set());
          haftalar.get(h).add(x.tekrar);
        }
      }
      let n = 0;
      for (const h of [...haftalar.keys()].sort((a, b) => b - a)) {
        const k = haftalar.get(h);
        if (k.size !== 1 || !k.has(tekrar)) break;
        n += 1;
      }
      return n;
    }

    // Tek ana neden (teshis.py teshis): hareket takip programındaki ad, null ise programın geneli
    function teshis(prog, seanslar, yoklamalar, mudahaleler, bugun, hareket = null) {
      const w = haftaNo(bugun), n4 = E.pencere, harita = yoklamaHaritasi(yoklamalar), haric = haricHaftalar(harita);
      const genel = endeks(seanslar, yoklamalar, bugun);
      const ozel = hareket !== null ? endeks(seanslar, yoklamalar, bugun, hareket) : genel;
      let dusus = dususBul(ozel, w);
      if (dusus === null && hareket !== null) dusus = dususBul(genel, w);
      const yorgun = yorgunMu(harita, w), yil = teshisDeneyim(prog, seanslar, bugun);
      const hafta4 = cevaplar(harita, w - n4, w, "yorgunluk").map(x => x[1]);
      const bulunan = [], ekle = (neden, kanit, ek = {}) => bulunan.push([neden, kanit, ek]);
      const say = (alan, uygun) => { const c = cevaplar(harita, w - n4, w, alan); return [c.filter(x => uygun(x[1])).length, c.length]; };

      const dususKanit = dusus !== null ? [`Kuvvet, önceki en iyi 3 haftanın %${agirlikYaz(dusus)} altında.`] : [];
      const yorgunKanit = hafta4.length ? [`Son yorgunluk ve ağrı cevapların: ${hafta4.slice(-2).join(", ")} / 5.`] : [];
      const hiz = kiloHizi(harita, w), hizli = hiz !== null && hiz <= -E.kilo_hiz + 1e-9;
      const hizKanit = hizli ? [`Kilon haftada %${agirlikYaz(-hiz * 100)} düşüyor.`] : [];
      const diyetHafta = cevaplar(harita, w - E.uzun_diyet_pencere, w, "kilo_yon").filter(x => x[1] === "ver").length;

      // 1-2: güvenlik ve yorgunluk
      if (dusus !== null && yorgun) {
        const kanit = [...dususKanit, ...yorgunKanit];
        if (hizli || diyetHafta >= E.uzun_diyet)
          ekle("guvenlik", [...kanit, ...(hizli ? hizKanit : [`Son 12 haftanın ${diyetHafta} haftasında kilo verdin.`])]);
        const gecen = Math.floor(Math.max(0, gunNo(bugun) - gunNo(prog.baslangic)) / 7);
        if (prog.mezosiklus[gecen % 5].deload) ekle("yorgunluk", kanit, { yapilacak: N.yorgunluk.hafifte });
        else if (seanslar.some(s => s.deload && haftaNo(s.tarih) >= w - 2)) ekle("yorgunluk", kanit, { yapilacak: N.yorgunluk.sonra });
        else ekle("yorgunluk", kanit, { eylem: "hafif_hafta" });
      }
      // 3: katılım (ilk antrenman haftasından sonraki tam haftalar)
      const plan = prog.seans || prog.gunler.length, dolu = seanslar.filter(doluMu).map(s => haftaNo(s.tarih));
      if (dolu.length) {
        const tam = aralikDizi(Math.max(Math.min(...dolu) + 1, w - n4), w).filter(h => !haric.has(h));
        const yapilan = topla(tam.map(h => Math.min(plan, dolu.filter(x => x === h).length)));
        if (tam.length >= E.hafta && yapilan < E.katilim * plan * tam.length - 1e-9) {
          const gun = Math.max(2, yuvarla(yapilan / tam.length));
          ekle("katilim", [`Son ${tam.length} haftada yapılan seans: ${yapilan} / ${plan * tam.length}.`],
               { yapilacak: [...N.katilim.yapilacak, ...(gun < plan ? [`Haftada ${gun} gün sana daha uygunsa programı ${gun} güne göre kur.`] : [])] });
        }
      }
      // 4-7: uyku, stres, kilo
      const [az, azTop] = say("uyku", y => y <= E.uyku);
      if (az >= E.hafta) ekle("uyku", [`7 saatten az uyuduğun hafta: ${az} / ${azTop}.`]);
      const [cok, cokTop] = say("stres", y => y >= E.stres);
      if (cok >= E.hafta) ekle("stres", [`Stresin 4 ya da 5 olduğu hafta: ${cok} / ${cokTop}.`]);
      if (hizli) ekle("hizli_kesim", hizKanit);
      const [ver, verTop] = say("kilo_yon", y => y === "ver");
      if (ver >= E.hafta) ekle("kesim_normal", [`Kilo verdiğin hafta: ${ver} / ${verTop}.`]);
      const setEkleme = !yorgun && !bulunan.some(([i]) => N[i].set_yok);
      // 8-9: sonuç beklenen değişiklik, az kayıt
      const sonMudahale = [...mudahaleler].reverse().find(m => m.ozet && m.ozet.length);
      if (sonMudahale) {
        const gecti = Math.floor((gunNo(bugun) - gunNo(sonMudahale.tarih)) / 7);
        if (gecti >= 0 && gecti < n4) ekle("bekle", [gecti ? `Son değişikliğin üstünden ${gecti} hafta geçti.` : "Son değişikliği bu hafta yaptın."]);
      }
      const kayitli = new Set(seanslar.filter(s => !s.deload && s.hareketler.some(x => (hareket === null || x.ad === hareket) && x.setler.length))
        .map(s => haftaNo(s.tarih)).filter(h => h >= w - 12 && h < w && !haric.has(h))).size;
      if (kayitli < E.kayit) ekle("kayit_az", [`Son 12 haftada kayıtlı hafta: ${kayitli}.`]);
      // 10: yüklenme
      const hedefRir = new Map();
      for (const s of seanslar) if (!s.deload && (s.rir ?? null) !== null) {
        const h = haftaNo(s.tarih);
        hedefRir.set(h, Math.min(hedefRir.get(h) ?? 9, s.rir));
      }
      const kolay = cevaplar(harita, w - n4, w, "rir").filter(([h, y]) => y === 2 && (hedefRir.get(h) ?? 9) <= 2).length;
      const satirlar = prog.gunler.flatMap((g, gi) => g.hareketler.map((h, hi) => [gi, hi, h]));
      const adlar = hareket === null ? [...new Set(satirlar.map(x => x[2].ad))] : [hareket];
      const artmayan = adlar.map(a => [a, artmayanSeans(seanslar, a, w)]).filter(x => x[1] >= E.artir);
      if (kolay >= E.hafta || (artmayan.length && (hareket !== null || artmayan.length >= Math.max(2, adlar.length / 2))))
        ekle("yuklenme", [...(kolay >= E.hafta ? [`Setleri 3 ya da daha çok tekrar kala bitirdiğin hafta: ${kolay}.`] : []),
                          ...artmayan.slice(0, 2).map(([a, n]) => `${a}: Takip ${n} kez ağırlığı artır dedi, ağırlık artmadı.`)]);
      // 11-13: program
      const hazir = teshisHazirla(prog);
      if (hazir) programNedenleri(hazir, seanslar, haric, w, hareket, satirlar, yil, setEkleme, ekle);
      // 14: neden bulunamadı ya da hız normal
      if (!bulunan.length) {
        if (dusus !== null) ekle("belirsiz", dususKanit, { eylem: "hafif_hafta" });
        else if (yil !== null && yil < E.durma_deneyim && durmaVar(ozel, w)) ekle("belirsiz", ["12 haftalık kayıtta artış yok."]);
        else if ((degisim(ozel, w) ?? 0) <= -E.gerileme) ekle("belirsiz", []);
        else ekle("normal", [], { ozet: T.normal_hiz[yil !== null && yil < 1 ? 0 : yil === null || yil < 3 ? 1 : 2] });
      }
      const [neden, kanit, ek] = bulunan[0], n = N[neden];
      const diger = bulunan.slice(1).filter(([i]) => !["bekle", "kayit_az", "kesim_normal", neden].includes(i)).slice(0, 2)
        .map(([i, k]) => ({ neden: i, baslik: N[i].baslik, kanit: k }));
      return { neden, hareket, baslik: n.baslik, ozet: ek.ozet ?? n.ozet, kanit: [...kanit, ...degisimKanit(ozel, w, dusus)],
               yapilacak: [...(ek.yapilacak || n.yapilacak)], kaynak: [...n.kaynak], bos: n.bos ?? null, diger,
               set_ekleme: setEkleme, eylem: ek.eylem ?? null, duzeltme: ek.duzeltme ?? null };
    }
    // Son 12 haftada endeksin yüzde değişimi (ilk ve son 3 kaydın ortalaması); 6 kayıttan azsa null
    function degisim(noktalar, w) {
      const son = noktalar.filter(x => x.hafta >= w - 12).map(x => x.deger);
      return son.length < 6 ? null : yuzde(ort(son.slice(-3)) - ort(son.slice(0, 3)));
    }
    function degisimKanit(noktalar, w, dusus) {
      const y = degisim(noktalar, w);
      if (dusus !== null || y === null) return [];
      return [`Tahmini kuvvet son ${w - noktalar.find(x => x.hafta >= w - 12).hafta} haftada ` +
        (Math.abs(y) >= 0.5 ? `%${agirlikYaz(Math.abs(y))} ${y > 0 ? "arttı" : "azaldı"}.` : "aynı kaldı.")];
    }
    function programNedenleri([bilgi, cozuk], seanslar, haric, w, hareket, satirlar, yil, setEkleme, ekle) {
      const gunler = cozuk.gunler, [haftalik, , seansEn] = hacimHesapla(gunler, bilgi.seans);
      const hedef = hedefAraligi(bilgi.seviye, bilgi.seans, bilgi.oncelik, cozuk.kisisel, gunler.length, false);
      const cozukSatir = satirlar.map(([gi, hi, h]) => [h.ad, h.tekrar, gunler[gi].hareketler[hi]]);
      let kaslar = D.ana_kaslar;
      if (hareket !== null) {
        const s = cozukSatir.find(([ad, , c]) => ad === hareket && !c._bilinmeyen), kas = s ? teshisKasi(s[2].Hareket) : null;
        kaslar = kas ? [kas] : [];
      }
      const yaz = x => agirlikYaz(yuvarla(x, 0.5));
      const taban = Math.min(E.az, D.hedef_hacim[String(bilgi.seviye)][0]), eksik = [];
      for (const k of kaslar) {
        const alt = Math.min(k === "karın" ? D.karin_alt[String(bilgi.seans)] ?? 5 : taban, hedef[k][1]);
        if (haftalik[k] < alt - 1e-9) eksik.push([alt - haftalik[k], k, alt]);
      }
      eksik.sort((a, b) => b[0] - a[0] || D.kaslar.indexOf(a[1]) - D.kaslar.indexOf(b[1])).splice(2);
      if (eksik.length && setEkleme)
        ekle("hacim_az", eksik.map(([, k, alt]) => `${k}: haftada ${yaz(haftalik[k])} set (alt sınır ${yaz(alt)}).`),
             { duzeltme: { tur: "az", kaslar: eksik.map(x => x[1]) } });
      const fazla = kaslar.filter(k => haftalik[k] > hedef[k][1] + 1e-9);
      if (fazla.length) ekle("hacim_cok", fazla.slice(0, 2).map(k => `${k}: haftada ${yaz(haftalik[k])} set; sınır ${yaz(hedef[k][1])}.`), { duzeltme: { tur: "cok", kaslar: fazla } });
      const yogun = kaslar.filter(k => seansEn[k] > D.seans_ust);
      if (yogun.length) ekle("yigilma", yogun.slice(0, 2).map(k => `${k}: tek seansta ${yaz(seansEn[k])} set.`), { duzeltme: { tur: "cok", kaslar: yogun } });
      if (yil === null || yil < E.monoton_deneyim) return;
      const aday = [];
      [...new Set(cozukSatir.map(x => x[0]))].forEach((ad, sira) => {
        if (hareket !== null && ad !== hareket) return;
        const bu = cozukSatir.filter(x => x[0] === ad), t = bu[0][1], c = bu[0][2];
        const kayit = c._bilinmeyen ? null : al(D.kas_katki, c.Hareket);
        if (bu.some(x => x[1] !== t) || !kayit || kayit[0] !== "cok" || !aralikCoz(t)) return;
        const n = ayniTekrar(seanslar, ad, t, haric, w);
        if (n >= E.monoton) aday.push([agirKaliplar([c]).size ? 0 : 1, sira, ad, c.Hareket, t, n]);
      });
      aday.sort((a, b) => a[0] - b[0] || a[1] - b[1]).splice(2);
      if (aday.length) ekle("monoton", aday.map(([, , ad, , t, n]) => `${ad}: ${n} haftadır ${t} tekrar.`),
                            { duzeltme: { tur: "tekrar", satirlar: aday.map(x => x[3]) } });
    }

    // Teşhisin program değişikliği: değişiklikler kendiUygula ile tek tek seçilir (teshis.py oneri)
    function teshisOneri(prog, t) {
      const hazir = t.duzeltme ? teshisHazirla(prog) : null;
      if (!hazir) return { bilgi: null, prog: null, degisiklikler: [], sonuc: [] };
      const [bilgi, cozuk] = hazir, d = t.duzeltme;
      const gerekce = { olcut: "teshis", ad: t.baslik, detay: t.kanit.slice(0, Math.min(2, (d.kaslar || d.satirlar).length)).join(" "), kaynak: [...t.kaynak] };
      const s = kendiHedefli(cozuk, bilgi, d.tur, gerekce, d.kaslar || [], d.satirlar || [], t.set_ekleme);
      const once = hacimHesapla(cozuk.gunler, bilgi.seans)[0], sonra = hacimHesapla(s.program.gunler, bilgi.seans)[0];
      const yaz = x => agirlikYaz(yuvarla(x, 0.5));
      const sonuc = D.kaslar.filter(k => d.tur !== "tekrar" && Math.abs(sonra[k] - once[k]) > 1e-9
        && (d.tur !== "az" || d.kaslar.includes(k) || sonra[k] < once[k])).map(k => `${k}: haftada ${yaz(once[k])} → ${yaz(sonra[k])} set`);
      return { bilgi, prog: cozuk, degisiklikler: s.degisiklikler, sonuc };
    }
    function mudahaleSonuc(m, seanslar, yoklamalar, bugun) {
      const gecen = Math.floor((gunNo(bugun) - gunNo(m.tarih)) / 7);
      if (gecen < 0 || gecen > E.sonuc_hafta) return null;
      if (gecen < E.pencere) return { durum: "bekle", hafta: gecen, yuzde: null, metin: `${gecen} / ${E.pencere} hafta geçti.` };
      const wi = haftaNo(m.tarih), noktalar = endeks(seanslar, yoklamalar, bugun, m.hareket ?? null);
      const once = noktalar.filter(x => x.hafta >= wi - 4 && x.hafta < wi).map(x => x.deger);
      const sonra = noktalar.filter(x => x.hafta > wi && x.hafta <= wi + 4).map(x => x.deger);
      if (once.length < 2 || sonra.length < 2) return { durum: "kayit_az", hafta: gecen, yuzde: null, metin: "Karşılaştırmak için kayıt az." };
      const y = yuzde(ort(sonra) - ort(once)), a = agirlikYaz(Math.abs(y));
      return { durum: "sonuc", hafta: gecen, yuzde: y, metin: Math.abs(y) < E.sonuc_kucuk
        ? `Kuvvet önceki 4 haftayla neredeyse aynı (fark %${a}). Bu fark ölçüm oynamasından küçük.`
        : `Kuvvet önceki 4 haftanın %${a} ${y > 0 ? "üstünde" : "altında"}.` };
    }

    const kendiSecenekler = () => ({
      hareketler: kodSirala(Object.keys(D.kas_katki)), dinlenme: [...KD.dinlenme_secenekleri], seans: [...KD.seans_araligi],
      sure: [...KD.sure_sinir], set: [...KD.set_sinir], gun_ust: KD.gun_ust, hareket_ust: KD.hareket_ust,
      set_araligi: [...KD.set_araligi], oncelik_siniri: K.oncelik_siniri, bolgeler: [...K.bolgeler],
      hedefler: Object.entries(K.hedef_ayar).map(([anahtar, v]) => ({ anahtar, ad: v.ad })),
    });

    return {
      yardimEt, kanMetnindenOku, seviyeTahmin, soruCevapla, ilerlemeOner, e1rm, aralikCoz, donguProfili, duzenliHafta,
      bulgular: () => B.bulgular, sss: () => SSS,
      // Hareket gösterimi: görünen adı verilen hareketin pozları, ipuçları ve hataları (yoksa null)
      form: ad => { const F = K.form, a = F.ad_anahtar[ad]; return a ? { anahtar: a, ...F.hareketler[a] } : null; },
      formMeta: () => ({ uyari: K.form.uyari, kaynaksiz_not: K.form.kaynaksiz_not, model: K.form.model, kas_adlari: K.form.kas_adlari }),
      // Form sayfası için gösterimi olan bütün hareketler, programdaki sırayla: anahtar, görünen ad, bölge
      formListe: () => Object.entries(K.hareketler).filter(([a]) => a in K.form.hareketler)
        .map(([a, v]) => ({ anahtar: a, ad: v[0], bolge: v[1] })),
      formAnahtar: a => K.form.hareketler[a] ? { anahtar: a, ...K.form.hareketler[a] } : null,
      cevap: (id, r = null) => {
        const g = SSS.find(x => x.id === id);
        return g ? { id: g.id, konu: g.konu, soru: g.soru, cevap: g.cevap, kaynak: g.kaynak, kisisel: kisisel(g.kisisel, r), puan: null } : null;
      },
      _hacim: haftalikHacim, _beslenme: beslenme, _program: programOlustur, _denetle: denetle, _tasma: tasmaDuzelt,
      // Kişiselleştirme: hareket kataloğu, seçenekler, bir hareketin program satırı ve seans süresi
      hareketKatalog: () => Object.entries(K.hareketler).filter(([a, v]) => v[2] !== "kardiyo")
        .map(([a, v]) => ({ anahtar: a, ad: v[0], bolge: v[1], rol: v[2], kolay: v[3], alternatif: K.alternatif[a] || [] })),
      kisiselSecenekler: () => ({ set_tavanlari: K.set_tavanlari, seans_sureleri: K.seans_sureleri, seans_set_secenekleri: K.seans_set_secenekleri }),
      hareketSatiri: satir, seansSuresi, toplamSet, supersetAta, gorunenKacinilan,
      kendiTani, seviyeBul, kendiBilgi, kendiCozumle, kendiDenetle, kendiDuzelt, kendiUygula, kendiDisari, kendiSecenekler,
      kendiTakipProgrami, gunEsle, kendiHedefli,
      teshis, teshisOneri, teshisDenetle: prog => { const h = teshisHazirla(prog); return h ? kendiDenetle(h[1], h[0]) : null; }, teshisUyari, yoklamaSor, yoklamaYeter, mudahaleSonuc, haftaNo, haftaBasi, kuvvetEndeksi: endeks,
      yoklamaSecenekleri: () => ({ uyku: [...T.uyku], kilo_yon: { ...T.kilo_yon }, rir: [...T.rir] }),
      nedenAdi: id => (al(N, id) || {}).baslik || "",
      kaynaklar: () => Object.entries(B.kaynaklar).map(([id, v]) => ({ id, ...v })),
      olcutler: () => D.olcutler,
      testler: () => Object.entries(K.kan_referans).map(([anahtar, r]) => ({ anahtar, ad: r.ad, birim: r.birim })),
      modelDurumu: () => ({ yayinda: M.bilgi, surum_gecmisi: M.surum_gecmisi }),
    };
  }

  /* PDF'ten metin: pdf.js ile, aynı satırdaki parçaları birleştirerek. PDF tarayıcıda okunur, hiçbir yere gönderilmez.
     pdf.js cdnjs'ten gelir; iki dosya da bütünlük özetiyle (SRI) doğrulanır: özet tutmazsa tarayıcı çalıştırmaz.
     Özetler npm'deki pdfjs-dist@3.11.174 ile karşılaştırıldı. Sürüm değişirse index.html'deki CSP'yi de güncelle. */
  const PDFJS = "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/";
  const PDFJS_OZET = {
    "pdf.min.js": "sha512-q+4liFwdPC/bNdhUpZx6aXDx/h77yEQtn4I1slHydcbZK34nLaR3cAeYSJshoxIOq3mjEf7xJE8YWIUHMn+oCQ==",
    "pdf.worker.min.js": "sha512-BbrZ76UNZq5BhH7LL7pn9A4TKQpQeNCHOo65/akfelcIBbcVvYWOFQKPXIrykE3qZxYjmDX573oa4Ywsc7rpTw==",
  };
  async function pdfMetni(dosya) {
    if (!kok.pdfjsLib) {
      await new Promise((tamam, hata) => {
        const s = document.createElement("script");
        s.src = PDFJS + "pdf.min.js";
        s.integrity = PDFJS_OZET["pdf.min.js"];
        s.crossOrigin = "anonymous";
        s.referrerPolicy = "no-referrer";
        s.onload = tamam; s.onerror = () => hata(new Error("PDF okuyucu yüklenemedi"));
        document.head.append(s);
      });
      // İşçi dosyası da özetle indirilir ve yerel bir blob olarak başlatılır
      const isci = await fetch(PDFJS + "pdf.worker.min.js",
        { integrity: PDFJS_OZET["pdf.worker.min.js"], mode: "cors", credentials: "omit", referrerPolicy: "no-referrer" })
        .then(y => { if (!y.ok) throw new Error(); return y.blob(); })
        .catch(() => { throw new Error("PDF okuyucu yüklenemedi"); });
      kok.pdfjsLib.GlobalWorkerOptions.workerSrc = URL.createObjectURL(new Blob([isci], { type: "text/javascript" }));
    }
    // isEvalSupported: false, kötü niyetli PDF'in yazı tipi yoluyla kod çalıştırmasını keser (CVE-2024-4367)
    const pdf = await kok.pdfjsLib.getDocument({ data: await dosya.arrayBuffer(), isEvalSupported: false }).promise;
    const satirlar = [];
    for (let i = 1; i <= pdf.numPages; i++) {
      const icerik = await (await pdf.getPage(i)).getTextContent();
      const gruplar = new Map();
      icerik.items.forEach(it => {
        const y = Math.round(it.transform[5]);
        if (!gruplar.has(y)) gruplar.set(y, []);
        gruplar.get(y).push(it);
      });
      [...gruplar.entries()].sort((a, b) => b[0] - a[0]).forEach(([, ogeler]) =>
        satirlar.push(ogeler.sort((a, b) => a.transform[4] - b.transform[4]).map(o => o.str).join(" ")));
    }
    return satirlar.join("\n");
  }

  const disari = { motor, pdfMetni };
  if (typeof module !== "undefined" && module.exports) module.exports = disari;
  else kok.AtaFitYerel = disari;
})(typeof window !== "undefined" ? window : globalThis);
