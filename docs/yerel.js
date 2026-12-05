/* AtaFit tarayıcı motoru: sunucuya ulaşılamadığında raporu tarayıcıda üretir.
   Model katsayıları ve kurallar Python tarafında üretilen veri/atafit.json dosyasından gelir
   (python -m atafit.web_paketi). Hesaplar atafit/ paketindeki Python koduyla birebir aynıdır. */
(function (kok) {
  "use strict";

  function motor(paket) {
    const M = paket.model, K = paket.kurallar;
    const SEVIYE_ADLARI = { 1: "1-Başlangıç", 2: "2-Orta", 3: "3-İleri" };
    const erkekMi = c => /^[em]/i.test(String(c).trim());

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

    /* ---------- kan ---------- */
    const SAYI = "(\\d+(?:[.,]\\d+)?)";
    const sayi = s => parseFloat(s.replace(",", "."));
    const kacisRe = s => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

    function kanMetnindenOku(metin) {
      const bulunan = {};
      for (const satir of metin.toLowerCase().split(/\r?\n/)) {
        const temiz = satir.replace(/\(.*?\)/g, " ");
        for (const [anahtar, ref] of Object.entries(K.kan_referans)) {
          if (anahtar in bulunan) continue;
          const desen = new RegExp("(?<![a-zçğıöşü0-9])(" + ref.alias.map(kacisRe).join("|") + ")(?![a-zçğıöşü0-9])", "g");
          const m = desen.exec(temiz);
          if (!m) continue;
          const kalan = temiz.slice(m.index).replace(desen, " ");
          const d = new RegExp(SAYI).exec(kalan);
          if (!d) continue;
          const kayit = { deger: sayi(d[1]) };
          const r = new RegExp(SAYI + "\\s*-\\s*" + SAYI).exec(kalan.slice(d.index + d[0].length));
          if (r) kayit.lab_ref = [sayi(r[1]), sayi(r[2])];
          bulunan[anahtar] = kayit;
          break;
        }
      }
      return bulunan;
    }

    function kanDegerlendir(degerler, cinsiyet) {
      const cins = erkekMi(cinsiyet) ? "erkek" : "kadin";
      const sonuclar = [];
      for (const [anahtar, v0] of Object.entries(degerler)) {
        const ref = K.kan_referans[anahtar];
        if (!ref) continue;
        const v = typeof v0 === "object" ? v0 : { deger: v0 };
        const [alt, ust] = v.lab_ref || ref[cins];
        let durum = "✔ Normal", bilgi = null;
        if (alt != null && v.deger < alt) { durum = "⬇ Düşük"; bilgi = ref.dusuk; }
        else if (ust != null && v.deger > ust) { durum = "⬆ Yüksek"; bilgi = ref.yuksek; }
        sonuclar.push({ Test: ref.ad, "Değer": `${v.deger} ${ref.birim}`, Referans: `${alt ?? ""} – ${ust ?? ""}`.trim(),
                        Durum: durum, "Branş": bilgi ? bilgi[0] : "–", Not: bilgi ? bilgi[1] : "" });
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

    /* ---------- program (atafit/program.py ile aynı kurallar) ---------- */
    function satir(anahtar, seviye, hedef, zayif) {
      let [ad, bolge, rol, kolay] = K.hareketler[anahtar];
      if (rol === "kardiyo") return { "Bölge": "kardiyo", Hareket: ad, Set: 1, Tekrar: "30 dk", Dinlenme: "–" };
      if (seviye === 1 && kolay) ad = kolay;
      const setler = (K.uc_setlik.includes(anahtar) ? 3 : 2) + (zayif.includes(bolge) ? 1 : 0);
      const tekrar = K.tukenise_kadar.includes(anahtar) && seviye >= 2 ? "tükenişe kadar" : K.tekrar[hedef][rol];
      return { "Bölge": bolge + (zayif.includes(bolge) ? " ⭐" : ""), Hareket: ad, Set: setler,
               Tekrar: tekrar, Dinlenme: K.dinlenme[hedef][rol] };
    }
    const toplamSet = hareketler => hareketler.filter(h => h["Bölge"] !== "kardiyo").reduce((t, h) => t + h.Set, 0);

    function programOlustur(seviye, hedef, haftalikGun, zayifBolgeler) {
      const bolunme = K.splitler[seviye === 1 ? "1" : "2"];
      const enFazla = Math.max(...Object.keys(bolunme).map(Number));
      const gun = Math.min(Math.trunc(Math.min(Math.max(haftalikGun, 2), 6)), enFazla);
      const zayif = (zayifBolgeler || []).filter(b => K.bolgeler.includes(b));
      const gunler = bolunme[gun].map(ad => [ad, [...K.gunler[ad]]]);
      for (const b of zayif) {
        if (!gunler.some(([, liste]) => liste.some(k => K.hareketler[k][1] === b))) {
          const adaylar = gunler.filter(g => g[0] !== "Kardiyo, karın, boyun");
          const hedefGun = adaylar.reduce((en, g) => g[1].length < en[1].length ? g : en);
          hedefGun[1].push(K.zayif_ek[b]);
        }
      }
      const program = gunler.map(([ad, liste]) => {
        const hareketler = liste.map(k => satir(k, seviye, hedef, zayif));
        return { gun: ad, toplam_set: toplamSet(hareketler), hareketler };
      });
      return { program, ayar: K.hedef_ayar[hedef] };
    }

    const sureYazi = sn => sn < 120 ? `${sn} sn` : `${sn / 60} dk`;
    function dinlenmeYorumu(sn, hedef) {
      const [alt, ust] = K.dinlenme_aralik[hedef], oneri = `${sureYazi(alt)} – ${sureYazi(ust)}`;
      if (sn == null) return { senin: null, onerilen: oneri, yorum: `Hedefin için setler arasında ${oneri} dinlen.` };
      let yorum;
      if (sn < alt) yorum = `Setler arasında ${sureYazi(sn)} dinleniyorsun; hedefin için bu kısa. ${oneri} dinlenirsen sonraki sette daha fazla tekrar ve ağırlıkla çalışırsın.`;
      else if (sn > ust) yorum = `Setler arasında ${sureYazi(sn)} dinleniyorsun; hedefin için bu uzun. ${oneri} yeterli, antrenmanın da kısalır.`;
      else yorum = `Setler arası ${sureYazi(sn)} dinlenmen hedefine uygun (${oneri}).`;
      return { senin: sn, onerilen: oneri, yorum };
    }


    /* ---------- kanıta dayalı katman (atafit/bilim.py ile aynı) ---------- */
    const B = K.bilim;
    const yuvarla = (x, adim = 1) => Math.floor(x / adim + 0.5) * adim;
    const kgYaz = x => yuvarla(x, 0.05).toFixed(2).replace(".", ",");
    const sayiYaz = String;   // 1.6 -> "1.6", 2.0 -> "2" (Python {:g} ile aynı)

    function haftalikHacim(gunler) {
      const setler = {}, siklik = {};
      B.hacim_bolgeler.forEach(b => { setler[b] = 0; siklik[b] = 0; });
      for (const g of gunler) {
        const oGun = new Set();
        for (const h of g.hareketler) {
          const bolge = h["Bölge"].replace(" ⭐", "");
          if (bolge in setler) { setler[bolge] += h.Set; oGun.add(bolge); }
        }
        oGun.forEach(b => { siklik[b] += 1; });
      }
      const { alt, ust } = B.hacim_esik;
      return B.hacim_bolgeler.map(b => {
        const s = setler[b];
        let durum, yorum;
        if (s < alt) { durum = "dusuk"; yorum = `Haftada ${s} set. Araştırmalarda kas başına 10 setin altı daha az büyümeyle ilişkili; büyütmek istiyorsan ${alt - s} set ekleyebilirsin.`; }
        else if (s <= ust) { durum = "uygun"; yorum = `Haftada ${s} set, araştırmalardaki 10-20 set aralığında.`; }
        else { durum = "yuksek"; yorum = `Haftada ${s} set. 20 setin üstünde ek faydaya dair kanıt zayıf; toparlanmanı izle.`; }
        return { bolge: b, set: s, siklik: siklik[b], durum, yorum };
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
        protein_g: pr, protein_kural: `${sayiYaz(pAlt)}–${sayiYaz(pUst)} g, ${birim}`,
        yag_g: yagG, karbonhidrat_g: karb,
        ogun: `Günde 3-6 öğün, her öğünde yaklaşık ${yuvarla(kilo * 0.4)} g protein (0,4 g/kg)`,
        kaynak: [...h.kaynak, "tenhaaf2014", "oneill2023"],
        not: "Enerji ihtiyacı tahminidir; 2-3 hafta tartılıp haftalık ortalamaya göre kaloriyi 100-200 kcal ayarla. " +
             "İdame kalori ten Haaf denklemi ile hesaplandı; genel nüfus denklemi (Mifflin-St Jeor) " +
             `dinlenik enerjiyi ${yuvarla(mifflin, 10)} kcal veriyor.`,
      };
    }

    function kanitlar(p, seviye, hacim, yagKaynagi, kanSonuclari) {
      const hedef = p.hedef, k = [];
      if (p.dinlenme_sn != null && p.dinlenme_sn < 60)
        k.push({ metin: "60 saniyeden kısa dinlenme, kas büyümesinde biraz daha az kazançla ilişkili; 90 saniyenin üstünde ise fark kalmıyor. Ağır hareketlerde 2-3 dk dinlen.", kaynak: ["singer2024"] });
      if (["kas_kazanimi", "yag_yakma", "genel_saglik"].includes(hedef))
        k.push({ metin: "Kas büyümesi için ağır ya da hafif yük benzer sonuç verir, yeter ki setler tükenişe yakın bitsin. Bu yüzden programda tekrar aralığı hareketin rolüne göre değişiyor.", kaynak: ["schoenfeld2017_yuk"] });
      else
        k.push({ metin: "Maksimal kuvvet ağır yükle (düşük tekrar) daha çok artar; temel hareketlerde 3-5 tekrar bu yüzden.", kaynak: ["schoenfeld2017_yuk", "acsm2009"] });
      k.push({ metin: "Tam tükenişe gitmek, 1-2 tekrar kala bitirmekten daha fazla büyüme sağlamıyor ama daha çok yorgunluk biriktiriyor. Tükenişi son sete ya da izole hareketlere sakla.", kaynak: ["refalo2023", "robinson2024"] });
      const tek = hacim.filter(h => h.siklik === 1 && h.set > 0).map(h => h.bolge);
      if (tek.length)
        k.push({ metin: `Haftada tek gün çalışan bölgeler: ${tek.join(", ")}. Hacim eşitken frekansın etkisi küçük; ama aynı seti iki güne bölmek seans başına yorgunluğu azaltır.`, kaynak: ["schoenfeld2016_frekans", "pelland2026"] });
      if (seviye >= 2)
        k.push({ metin: "Her 4-6 haftada bir, yaklaşık 1 haftalık hafif hafta (deload) yap: set ve tekrar sayısını azalt, antrenman günlerini koru.", kaynak: ["bell2023", "rogerson2024"] });
      if (hedef === "yag_yakma")
        k.push({ metin: "Kardiyoda bisiklet, yürüyüş veya eliptik seç ve bacak gününden ayrı yap. Koşu ve uzun kardiyo kuvvet kazanımını daha çok baltalıyor.", kaynak: ["wilson2012", "schumann2022"] });
      k.push({ metin: "Uykusuz geçen tek bir gece bile ertesi gün kas protein sentezini düşürüyor. Düzenli 7-9 saat uyku programın parçası.", kaynak: ["lamon2021"] });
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

    /* ---------- BANA YARDIM ET ---------- */
    function yardimEt(profil) {
      const p = { ...profil }, rapor = { uyari: K.uyari };
      const kan = p.kan && Object.keys(p.kan).length ? p.kan : null;
      if (kan) {
        const { sonuclar, eksik } = kanDegerlendir(kan, p.cinsiyet);
        const branslar = {};
        sonuclar.filter(s => s.Durum !== "✔ Normal").forEach(s => { (branslar[s["Branş"]] ||= []).push(s.Test); });
        const sirali = Object.fromEntries(Object.keys(branslar).sort().map(k => [k, branslar[k]]));
        rapor.kan = { sonuclar, gidilecek_branslar: sirali, eksik_testler: eksik,
                      ipucu: "Tahlilden önceki 48 saat ağır antrenman yapma (CK, AST ve kreatinini yükseltebilir)." };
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

      const zayif = p.zayif_bolgeler || [];
      const { program, ayar } = programOlustur(s.seviye, p.hedef, p.haftalik_gun, zayif);
      const dinlenme = dinlenmeYorumu(p.dinlenme_sn, p.hedef);
      const notlar = [dinlenme.yorum,
        "Set sayıları çalışma setleridir; her harekete 1-2 hafif ısınma setiyle başla.",
        "Tekrar aralığının üst sınırına iki sette de ulaştığında ağırlığı artır (ör. 4-6'da iki set 6 tekrar olunca)."];
      if (s.seviye >= 2) notlar.push("Çalışma setlerini tükenişe 0-1 tekrar kala bitir; her 4-6 haftada bir hafif hafta (deload) yap.");
      else notlar.push("Tükenişe gitme, 2 tekrar kala bitir: önce formu oturt.");
      if (kan && rapor.kan.sonuclar.some(r => ["Hemoglobin", "Ferritin"].includes(r.Test) && r.Durum.includes("Düşük")))
        notlar.push("Demir/hemoglobin değerin düşük görünüyor. Doktor kontrolüne kadar yorgunluk hissedersen yoğunluğu azalt.");
      const hacim = haftalikHacim(program);
      rapor.bilim = {
        hacim, hacim_kaynak: B.hacim_kaynak,
        beslenme: beslenme(p.cinsiyet, p.yas, p.kilo, p.boy_cm, p.yag_orani, p.hedef, p.haftalik_gun, s.seviye),
        kanitlar: kanitlar(p, s.seviye, hacim, kaynak, rapor.kan.sonuclar),
      };
      rapor.program = { hedef: ayar.ad, gun_sayisi: program.length, zayif_bolgeler: zayif, gunler: program,
                        kardiyo: ayar.kardiyo, dinlenme, notlar };
      return rapor;
    }

    return {
      yardimEt, kanMetnindenOku, seviyeTahmin,
      _hacim: haftalikHacim, _beslenme: beslenme,
      kaynaklar: () => Object.entries(B.kaynaklar).map(([id, v]) => ({ id, ...v })),
      testler: () => Object.entries(K.kan_referans).map(([anahtar, r]) => ({ anahtar, ad: r.ad, birim: r.birim })),
      modelDurumu: () => ({ yayinda: M.bilgi, surum_gecmisi: M.surum_gecmisi }),
    };
  }

  /* PDF'ten metin: pdf.js ile, aynı satırdaki parçaları birleştirerek */
  async function pdfMetni(dosya) {
    if (!kok.pdfjsLib) {
      await new Promise((tamam, hata) => {
        const s = document.createElement("script");
        s.src = "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.min.js";
        s.onload = tamam; s.onerror = () => hata(new Error("PDF okuyucu yüklenemedi"));
        document.head.append(s);
      });
      kok.pdfjsLib.GlobalWorkerOptions.workerSrc = "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js";
    }
    const pdf = await kok.pdfjsLib.getDocument({ data: await dosya.arrayBuffer() }).promise;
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
