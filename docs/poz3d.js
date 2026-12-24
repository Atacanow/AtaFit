/* AtaFit 3B hareket çözücüsü.
   İskeleti (Mesh2Motion, CC0; üzerinde BodyParts3D kas figürü) bir poz tanımına göre yerleştirir. Tarayıcıdaki gösterim (hareket3d.js)
   ve testler (tests/test_atafit.py, node) aynı çözücüyü kullanır; THREE dışarıdan verilir.

   Poz tanımı atafit/form.py içindeki POZ3D'den gelir. Açılar derece ve dünya eksenine göredir: figür +Z'ye
   (ileri) bakar, Y yukarıdır. Bir parçanın açısı θ aşağıdan ileriye doğru ölçülür: 0 aşağı, 90 ileri,
   180 yukarı, -90 geri. φ parçayı yana açar (0 gövde düzleminde, 90 tam yana).
     t, ta, tu   gövde (alt: leğen, üst: göğüs; verilmezse t)       hd  baş eğimi (gövdeye göre)
     bacak / bacak_sol / bacak_sag: h uyluk, s kaval, ay ayak (varsayılan 90), hy/sy yana açılma
       ya da ik: [x, y, z] ayak bileği hedefi (dünya; kök gövdeye bağlıysa); tb taban açısı, pk parmak kalkışı
       (topuk kalkınca parmaklar yerde kalsın diye parmak eklemi bu kadar geri bükülür)
     kol / kol_sol / kol_sag: a üst kol, f ön kol, ab/fab yana açılma, pr ön kol dönüşü, el bilek bükümü
       ya da ik: [x, y, z] el hedefi; ikg: [yukarı, ileri, yan] göğse göre el hedefi; dirsek: dirseğin yönü
   kok: {tur: "zemin" | "kemik" | "eller", kemik, hedef: [x, y, z]}   (yerden, bir gövde kemiğinden ya da ellerden)
*/
(function (kok) {
  "use strict";

  const rad = d => d * Math.PI / 180;
  const GOVDE = ["pelvis", "spine_01", "spine_02", "spine_03", "neck_01", "head"];
  const KOL = ["upperarm", "lowerarm", "hand"], BACAK = ["thigh", "calf", "foot"];
  const COCUK = { pelvis: "spine_01", spine_01: "spine_02", spine_02: "spine_03", spine_03: "neck_01", neck_01: "head",
                  head: "head_leaf", upperarm: "lowerarm", lowerarm: "hand", hand: "middle_01", thigh: "calf",
                  calf: "foot", foot: "ball" };

  function cozucu(THREE, kemikler) {
    const V = (x, y, z) => new THREE.Vector3(x, y, z);
    const ad = (k, y) => (y ? `${k}_${y === "sol" ? "l" : "r"}` : k);
    const b = n => kemikler[n];
    const kokNesne = b("root").parent || b("root");

    // Dinlenme durumu: yerel dönüşler, dünya konumları ve yönleri
    const dinlenmeYerel = {};
    Object.entries(kemikler).forEach(([n, k]) => { dinlenmeYerel[n] = k.quaternion.clone(); });
    const kokKonum = kokNesne.position.clone();
    kokNesne.updateMatrixWorld(true);
    const dk = {}, dq = {};
    Object.entries(kemikler).forEach(([n, k]) => { dk[n] = k.getWorldPosition(V()); dq[n] = k.getWorldQuaternion(new THREE.Quaternion()); });
    // Eksenler modelden okunur: SOL = sağ kalçadan sol kalçaya, ILERI = ayak bileğinden parmak ucuna (yatay)
    const SOL = dk.thigh_l.clone().sub(dk.thigh_r).setY(0).normalize();
    const YUKARI = V(0, 1, 0);
    const ILERI = dk.ball_l.clone().sub(dk.foot_l).setY(0).normalize();
    const zeminY = 0;                                  // model dinlenmede y=0 zeminine basar
    const bilekYuk = dk.foot_l.y - zeminY, parmakYuk = dk.ball_l.y - zeminY;
    const uzun = (a, c) => dk[a].distanceTo(dk[c]);
    const UZ = { ust: uzun("upperarm_l", "lowerarm_l"), on: uzun("lowerarm_l", "hand_l"),
                 uyluk: uzun("thigh_l", "calf_l"), kaval: uzun("calf_l", "foot_l") };

    // θ (aşağıdan ileri) ve φ (yana) -> dünya yönü; yan: +1 sol, -1 sağ
    const yon = (teta, fi = 0, yan = 1) => {
      const t = rad(teta), f = rad(fi);
      const d = YUKARI.clone().multiplyScalar(-Math.cos(t)).add(ILERI.clone().multiplyScalar(Math.sin(t)));
      return d.multiplyScalar(Math.cos(f)).add(SOL.clone().multiplyScalar(yan * Math.sin(f))).normalize();
    };
    // Kutup: gövde ve bacakta yön x SOL (öne bakan yüz); kolda dinlenmede ILERI (pazı öne bakar)
    const kutupGenel = d => {
      const p = d.clone().cross(SOL);
      return p.lengthSq() < 1e-6 ? ILERI.clone() : p.normalize();
    };
    const cerceve = (d, p) => {
      const y = d.clone().normalize();
      const z = p.clone().sub(y.clone().multiplyScalar(p.dot(y)));
      if (z.lengthSq() < 1e-8) z.copy(kutupGenel(y));
      z.normalize();
      const x = y.clone().cross(z);
      return new THREE.Matrix4().makeBasis(x, y, z);
    };
    const dinlenmeYon = {}, dinlenmeKutup = {};
    const surulen = [...GOVDE, ...["sol", "sag"].flatMap(y => [...KOL, ...BACAK].map(k => ad(k, y)))];
    surulen.forEach(n => {
      const taban = n.replace(/_[lr]$/, ""), yan = n.endsWith("_r") ? "_r" : n.endsWith("_l") ? "_l" : "";
      const cocuk = taban === "hand" ? `middle_01${yan}` : COCUK[taban] + (["upperarm", "lowerarm", "thigh", "calf", "foot"].includes(taban) ? yan : "");
      const d = dk[cocuk].clone().sub(dk[n]).normalize();
      dinlenmeYon[n] = d;
      dinlenmeKutup[n] = KOL.includes(taban) ? ILERI.clone() : kutupGenel(d);
    });
    const dinlenmeCerceve = {};
    surulen.forEach(n => { dinlenmeCerceve[n] = cerceve(dinlenmeYon[n], dinlenmeKutup[n]); });
    // Ayağın dinlenmedeki açısı (θ) varsayılan olur; ayak tabanı temas noktaları ayak kemiğine bağlı tutulur
    const dAy = dinlenmeYon.foot_l;
    const AY_VARS = Math.atan2(dAy.dot(ILERI), -dAy.y) * 180 / Math.PI;
    const tabanYerel = {};
    ["l", "r"].forEach(y => {
      const ayak = b(`foot_${y}`), bil = dk[`foot_${y}`], top = dk[`ball_${y}`];
      // Modelin ayak tabanı ölçüsü: topuk bilekten 9 cm geride, parmak ucu parmak kökünden 4,5 cm ileride.
      // Parmak ucu parmak kemiğine bağlıdır (parmaklar bükülünce o da döner).
      tabanYerel[y] = [V(bil.x, zeminY, bil.z).addScaledVector(ILERI, -0.09), V(top.x, zeminY, top.z), V(top.x, zeminY, top.z).addScaledVector(ILERI, 0.045)]
        .map((p, i) => (i === 2 ? b(`ball_${y}`) : ayak).worldToLocal(p.clone()));
    });
    const avucUz = dk.hand_l.distanceTo(dk.middle_01_l) * 0.75;

    // Kemiği dünya yönü d ve kutup p'ye çevir (ebeveynler önce ayarlanmış olmalı)
    function yonelt(n, d, p) {
      const k = b(n);
      const hedef = cerceve(d, p), dinlenme = dinlenmeCerceve[n];
      const R = new THREE.Quaternion().setFromRotationMatrix(hedef.clone().multiply(dinlenme.clone().invert()));
      const dunya = R.multiply(dq[n]);
      const ebeveyn = k.parent.getWorldQuaternion(new THREE.Quaternion());
      k.quaternion.copy(ebeveyn.invert().multiply(dunya));
      k.updateMatrixWorld(true);
    }
    const konum = n => b(n).getWorldPosition(V());

    // İki kemikli ters kinematik: A'dan T'ye, dirsek/diz kutup yönüne doğru büker
    let sonFark = 0, fark = {};
    function ik(A, T, l1, l2, kutup) {
      const AT = T.clone().sub(A);
      const mesafe = Math.min(Math.max(AT.length(), Math.abs(l1 - l2) + 1e-4), l1 + l2 - 1e-4);
      const d = AT.normalize();
      const a = (l1 * l1 - l2 * l2 + mesafe * mesafe) / (2 * mesafe), h = Math.sqrt(Math.max(l1 * l1 - a * a, 0));
      const k = kutup.clone().sub(d.clone().multiplyScalar(kutup.dot(d)));
      if (k.lengthSq() < 1e-8) k.copy(kutupGenel(d));
      k.normalize();
      const orta = A.clone().add(d.clone().multiplyScalar(a)).add(k.multiplyScalar(h));
      const uc = A.clone().add(d.clone().multiplyScalar(mesafe));
      sonFark = T.distanceTo(A) - mesafe;   // hedefe yetişmeyen mesafe (m)
      return [orta.clone().sub(A).normalize(), uc.sub(orta).normalize()];
    }

    // Göğüs çerçevesi: [yukarı, ileri, yan] ofsetini dünyaya çevirir
    function gogusNoktasi(o) {
      const merkez = konum("spine_03").add(konum("neck_01")).multiplyScalar(0.5);
      const yukari = konum("neck_01").sub(konum("spine_03")).normalize();
      const geri = kutupGenel(yukari);                   // kutupGenel gövdede sırtı gösterir
      return merkez.add(yukari.multiplyScalar(o[0])).add(geri.multiplyScalar(-o[1])).add(SOL.clone().multiplyScalar(o[2]));
    }

    // v'nin d'ye dik bileşeni (birim); yoksa yedek
    const dik = (v, d, yedek) => {
      const p = v.clone().sub(d.clone().multiplyScalar(v.dot(d)));
      return p.lengthSq() < 1e-6 ? yedek.clone() : p.normalize();
    };

    function kolKur(y, k) {
      const yan = y === "sol" ? 1 : -1, n = s => ad(s, y);
      let u, f, kutup = null;
      if (k.ik || k.ikg) {
        // Hedef avuç ortasıdır; ön kol ile avuç tek parça sayılır
        const hedef = k.ik ? V(yan * k.ik[0], k.ik[1], k.ik[2]) : gogusNoktasi([k.ikg[0], k.ikg[1], yan * k.ikg[2]]);
        kutup = k.dirsek ? yon(k.dirsek[0], k.dirsek[1] || 0, yan) : yon(-90, 30, yan);
        [u, f] = ik(konum(n("upperarm")), hedef, UZ.ust, UZ.on + avucUz, kutup);
        fark[`kol_${y}`] = sonFark;
      } else {
        u = yon(k.a ?? 0, k.ab ?? 0, yan);
        f = yon(k.f ?? k.a ?? 0, k.fab ?? k.ab ?? 0, yan);
      }
      // Pazı yüzü (dirseğin iç tarafı). Ters kinematikte dirsek kutba doğru büküldüğü için iç taraf kutbun tersidir:
      // kol düzleşince de aynı yön kalır, el dönmez. Açıyla verilen kolda bükümden, düzse kolun öne bakan yüzünden.
      const bukum = u.angleTo(f);
      let pu = kutup ? dik(kutup.clone().negate(), u, kutupGenel(u)) : bukum > rad(8) ? dik(f, u, kutupGenel(u)) : kutupGenel(u);
      if (pu.lengthSq() < 1e-6) pu = ILERI.clone();
      pu.normalize();
      if (k.kr) pu.applyAxisAngle(u, rad(k.kr) * yan);
      yonelt(n("upperarm"), u, pu);
      let pf = kutup ? dik(kutup.clone().negate(), f, pu) : bukum > rad(8) ? dik(u.clone().negate(), f, pu) : pu.clone();
      pf.normalize();
      if (k.pr) pf.applyAxisAngle(f, rad(k.pr) * yan);
      yonelt(n("lowerarm"), f, pf);
      const el = k.el ? f.clone().applyAxisAngle(f.clone().cross(pf).normalize(), rad(k.el)) : f;
      yonelt(n("hand"), el, pf);
      parmakBuk(y, k.tut ?? 1);
    }

    // Parmakları avuç içine doğru bük (tut: 0 açık el, 1 kavrama). Eksen serçe parmaktan işaret parmağına.
    const PARMAK = ["index", "middle", "ring", "pinky"], BOGUM = [["_01", 62], ["_02", 70], ["_03", 45]];
    function parmakBuk(y, tut) {
      if (!tut) return;
      const s = y === "sol" ? "l" : "r";
      const eksen = konum(`index_01_${s}`).sub(konum(`pinky_01_${s}`)).normalize();
      if (s === "r") eksen.negate();
      const qd = new THREE.Quaternion();
      PARMAK.forEach(p => BOGUM.forEach(([b, aci]) => {
        const k = kemikler[`${p}${b}_${s}`];
        if (!k) return;
        qd.setFromAxisAngle(eksen, rad(aci * tut * PARMAK_YON));
        const dunya = qd.clone().multiply(k.getWorldQuaternion(new THREE.Quaternion()));
        k.quaternion.copy(k.parent.getWorldQuaternion(new THREE.Quaternion()).invert().multiply(dunya));
        k.updateMatrixWorld(true);
      }));
      // Başparmak öbür yandan kapanır: el çerçevesinde (avuç yönü, parmak yönü, işaret parmağı tarafı) üç boğumun hedef yönü
      const uzun = konum(`middle_01_${s}`).sub(konum(`hand_${s}`)).normalize();
      const yanal = konum(`index_01_${s}`).sub(konum(`pinky_01_${s}`)).normalize();
      const avucYon = dik(uzun.clone().cross(yanal).multiplyScalar(s === "l" ? 1 : -1), uzun, ILERI);
      [["_01", [0.5, 0.62, 0.6]], ["_02", [0.62, 0.78, 0.05]], ["_03", [-0.1, 0.95, -0.3]]].forEach(([b, h], i) => {
        const k = kemikler[`thumb${b}_${s}`], uc = i < 2 ? `thumb_0${i + 2}_${s}` : `thumb_04_leaf_${s}`;
        if (!k || !kemikler[uc]) return;
        const hedef = avucYon.clone().multiplyScalar(h[0]).addScaledVector(uzun, h[1]).addScaledVector(yanal, h[2]).normalize();
        const simdi = konum(uc).sub(konum(`thumb${b}_${s}`)).normalize();
        qd.identity().slerp(new THREE.Quaternion().setFromUnitVectors(simdi, hedef), tut);
        k.quaternion.copy(k.parent.getWorldQuaternion(new THREE.Quaternion()).invert().multiply(qd.multiply(k.getWorldQuaternion(new THREE.Quaternion()))));
        k.updateMatrixWorld(true);
      });
    }
    const PARMAK_YON = 1;

    function bacakKur(y, k) {
      const yan = y === "sol" ? 1 : -1, n = s => ad(s, y);
      let u, s;
      if (k.ik) {
        const dz = Array.isArray(k.diz) ? k.diz : [k.diz ?? 90, k.dizy ?? 0];
        const diz = yon(dz[0], dz[1] || 0, yan);
        [u, s] = ik(konum(n("thigh")), V(yan * k.ik[0], k.ik[1], k.ik[2]), UZ.uyluk, UZ.kaval, diz);
        fark[`bacak_${y}`] = sonFark;
      } else {
        u = yon(k.h ?? 0, k.hy ?? 0, yan);
        s = yon(k.s ?? k.h ?? 0, k.sy ?? k.hy ?? 0, yan);
      }
      const dizOnu = d => { const p = d.clone().cross(SOL); return p.lengthSq() < 1e-6 ? ILERI.clone() : p.normalize(); };
      yonelt(n("thigh"), u, dizOnu(u));
      yonelt(n("calf"), s, dizOnu(s));
      // tb: ayak tabanının açısı (90 yere paralel; büyüdükçe parmak ucu kalkar); ay: ayak kemiğinin açısı
      const ay = yon(k.tb != null ? k.tb + AY_VARS - 90 : (k.ay ?? AY_VARS), k.ayy ?? 0, yan);
      yonelt(n("foot"), ay, dizOnu(ay));
      // pk: parmak eklemi geri bükülür (calf raise'te topuk kalkar, parmaklar yerde kalır)
      const parmak = b(n("ball"));
      if (k.pk) {
        const eksen = ay.clone().cross(dizOnu(ay)).normalize();
        const dunya = new THREE.Quaternion().setFromAxisAngle(eksen, rad(k.pk)).multiply(parmak.getWorldQuaternion(new THREE.Quaternion()));
        parmak.quaternion.copy(parmak.parent.getWorldQuaternion(new THREE.Quaternion()).invert().multiply(dunya));
      }
      parmak.updateMatrixWorld(true);
    }

    /* Yardımcı kemikler: yalnızca kasların bükülmesi için. Tek kemiğe bağlı deri büyük açılarda eklemde ezilir; omuz,
       dirsek, kalça ve dizde dönüşün yarısını taşıyan bir ara kemik, üst kol ve ön kolun başında da kendi ekseni
       etrafındaki dönüşü almayan bir kemik vardır. Kas figürü çözücünün nötr duruşunda (dik gövde, sarkık kollar)
       bağlanmıştır; dönüşler o duruşa göre ölçülür. Hiçbir hesap bunlara dayanmaz. */
    const YARDIMCI = !!b("omuz_l");
    const notr = {};
    const birimQ = () => new THREE.Quaternion();
    const ASAGI = YUKARI.clone().negate();
    const yarim = q => { const h = q.clone(); h.w += 1; return h.normalize(); };
    const fark0 = n => b(n).getWorldQuaternion(birimQ()).multiply(notr[n]);   // nötr duruştan bu yana dönüş (dünya)
    function yardimciKur() {
      if (!notr.pelvis) return;
      const koy = (n, yer, q) => {
        const k = b(n), e = k.parent;
        k.position.copy(e.worldToLocal(konum(yer)));
        k.quaternion.copy(e.getWorldQuaternion(birimQ()).invert().multiply(q));
        k.updateMatrixWorld(true);
      };
      const gogus = fark0("spine_03"), legen = fark0("pelvis");
      ["l", "r"].forEach(y => {
        const yan = y === "l" ? 1 : -1;
        const ust = fark0(`upperarm_${y}`), on = fark0(`lowerarm_${y}`), uyluk = fark0(`thigh_${y}`), kaval = fark0(`calf_${y}`);
        // kolun yönü önce yana-öne, oradan hedefe döner: baş üstünde de (180 derece) tek anlamlı kalır
        const ara = SOL.clone().multiplyScalar(yan).add(ILERI).normalize();
        const kol = ASAGI.clone().applyQuaternion(gogus.clone().invert().multiply(ust));
        const salinim = birimQ().setFromUnitVectors(ara, kol).multiply(birimQ().setFromUnitVectors(ASAGI, ara));
        koy(`omuz_${y}`, `upperarm_${y}`, gogus.clone().multiply(yarim(salinim)));
        koy(`kolust_${y}`, `upperarm_${y}`, gogus.clone().multiply(salinim));
        const dirsek = birimQ().setFromUnitVectors(ASAGI, ASAGI.clone().applyQuaternion(ust.clone().invert().multiply(on)));
        koy(`dirsek_${y}`, `lowerarm_${y}`, ust.clone().multiply(yarim(dirsek)));
        koy(`onkolust_${y}`, `lowerarm_${y}`, ust.clone().multiply(dirsek));
        const kalca = birimQ().setFromUnitVectors(ASAGI, ASAGI.clone().applyQuaternion(legen.clone().invert().multiply(uyluk)));
        koy(`kalca_${y}`, `thigh_${y}`, legen.clone().multiply(yarim(kalca)));
        const diz = birimQ().setFromUnitVectors(ASAGI, ASAGI.clone().applyQuaternion(uyluk.clone().invert().multiply(kaval)));
        koy(`dizy_${y}`, `calf_${y}`, uyluk.clone().multiply(yarim(diz)));
      });
    }

    // Pozu uygula; dönen nesne ekipmanın bağlanacağı noktaları verir
    function uygula(poz, kokTanim) {
      fark = {};
      Object.entries(kemikler).forEach(([n, k]) => k.quaternion.copy(dinlenmeYerel[n]));
      kokNesne.position.copy(kokKonum);
      kokNesne.updateMatrixWorld(true);
      const t = poz.t ?? 180, ta = poz.ta ?? t, tu = poz.tu ?? t, hd = poz.hd ?? 0;
      const govdeAci = { pelvis: ta, spine_01: ta + (tu - ta) * 0.25, spine_02: ta + (tu - ta) * 0.6, spine_03: tu,
                         neck_01: tu + hd * 0.5, head: tu + hd };
      GOVDE.forEach(n => { const d = yon(govdeAci[n]); yonelt(n, d, kutupGenel(d)); });

      const tasi = (simdiki, hedef) => {
        kokNesne.position.add(hedef.clone().sub(simdiki));
        kokNesne.updateMatrixWorld(true);
      };
      const kk = kokTanim || { tur: "zemin", hedef: [0, 0, 0] };
      if (kk.tur === "kemik") tasi(konum(kk.kemik), V(...kk.hedef));

      ["sol", "sag"].forEach(y => bacakKur(y, { ...(poz.bacak || {}), ...(poz[`bacak_${y}`] || {}) }));

      if (kk.tur === "zemin") {
        // Ayak bileklerinin orta noktası hedefin üstünde; tabanın en alçak temas noktası zeminde
        const h = kk.hedef || [0, 0, 0];
        // nokta: "bilek" (varsayılan) ya da "parmak" (parmak kökü sabit); ayak: "l" / "r" yalnızca o ayak
        const yanlar = kk.ayak ? [kk.ayak] : ["l", "r"], kemik = kk.nokta === "parmak" ? "ball" : "foot";
        const orta = yanlar.map(y => konum(`${kemik}_${y}`)).reduce((a, v) => a.add(v), V(0, 0, 0)).multiplyScalar(1 / yanlar.length);
        const alt = Math.min(...taban().filter((p, i) => yanlar.includes(i < 3 ? "l" : "r")).map(p => p.y));
        tasi(V(orta.x, alt, orta.z), V(h[0], h[1] + zeminY, h[2]));
      }
      ["sol", "sag"].forEach(y => kolKur(y, { ...(poz.kol || {}), ...(poz[`kol_${y}`] || {}) }));
      if (kk.tur === "eller") tasi(avuc("l").add(avuc("r")).multiplyScalar(0.5), V(...kk.hedef));
      if (YARDIMCI) yardimciKur();
      return noktalar();
    }
    // Ayak tabanının temas noktaları (topuk, parmak kökü, parmak ucu; iki ayak)
    const taban = () => ["l", "r"].flatMap(y => tabanYerel[y].map((p, i) => b(i === 2 ? `ball_${y}` : `foot_${y}`).localToWorld(p.clone())));

    // Avuç ortası: el kemiğinden parmak köküne doğru biraz ileride
    const avuc = y => konum(`hand_${y}`).lerp(konum(`middle_01_${y}`), 0.75);
    function noktalar() {
      const n = {};
      ["l", "r"].forEach(y => {
        n[`el_${y}`] = avuc(y);
        n[`bilek_${y}`] = konum(`foot_${y}`);
        n[`parmak_${y}`] = konum(`ball_${y}`);
        n[`omuz_${y}`] = konum(`upperarm_${y}`);
        n[`dirsek_${y}`] = konum(`lowerarm_${y}`);
        n[`kalca_${y}`] = konum(`thigh_${y}`);
        n[`diz_${y}`] = konum(`calf_${y}`);
      });
      n.eller = n.el_l.clone().add(n.el_r).multiplyScalar(0.5);
      n.legen = konum("pelvis");
      n.taban = taban();
      n.fark = { ...fark };
      n.gogus = konum("spine_03");
      n.boyun = konum("neck_01");
      n.bas = konum("head");
      n.sirt = gogusNoktasi([0.12, -0.11, 0]);          // halterin sırtta durduğu yer (trapez üstü)
      n.sol = SOL.clone(); n.ileri = ILERI.clone();
      n.gogusYon = konum("neck_01").sub(konum("spine_03")).normalize();
      n.gogusOn = kutupGenel(n.gogusYon).negate();
      ["l", "r"].forEach(y => {
        n[`kavrama_${y}`] = konum(`index_01_${y}`).sub(konum(`pinky_01_${y}`)).normalize();
      });
      n.kavalOn = konum("foot_l").sub(konum("calf_l")).cross(SOL).normalize();
      n.uylukUst = konum("calf_l").sub(konum("thigh_l")).cross(SOL).normalize();
      n.onKol_l = konum("hand_l").sub(konum("lowerarm_l")).normalize();
      n.onKol_r = konum("hand_r").sub(konum("lowerarm_r")).normalize();
      return n;
    }

    // Eklem açıları (testler için): diz ve dirsek bükümü, kalça açısı (gövde ile uyluk arası)
    function acilar() {
      const a = (p, q, r) => konum(p).sub(konum(q)).angleTo(konum(r).sub(konum(q))) * 180 / Math.PI;
      const o = {};
      ["l", "r"].forEach(y => {
        o[`diz_${y}`] = 180 - a(`thigh_${y}`, `calf_${y}`, `foot_${y}`);
        o[`dirsek_${y}`] = 180 - a(`upperarm_${y}`, `lowerarm_${y}`, `hand_${y}`);
        o[`kalca_${y}`] = konum("neck_01").sub(konum("pelvis")).angleTo(konum(`calf_${y}`).sub(konum(`thigh_${y}`))) * 180 / Math.PI;
      });
      return o;
    }

    if (YARDIMCI) {
      uygula({ kol: { tut: 0 } });
      ["pelvis", "spine_03", "upperarm_l", "upperarm_r", "lowerarm_l", "lowerarm_r", "thigh_l", "thigh_r", "calf_l", "calf_r"]
        .forEach(n => { notr[n] = b(n).getWorldQuaternion(birimQ()).invert(); });
      yardimciKur();
    }

    return { uygula, noktalar, acilar, eksen: { SOL, ILERI, YUKARI }, uzunluk: UZ, zeminY, bilekYuk };
  }

  const api = { cozucu };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  kok.AtaFitPoz3D = api;
})(typeof window !== "undefined" ? window : globalThis);
