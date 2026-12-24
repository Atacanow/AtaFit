/* AtaFit 3B hareket gösterimi.
   Gerçek anatomi verisinden (BodyParts3D, CC BY 4.0) kurulmuş kaslı bir insan figürü hareketin iki ucu arasında
   oynatılır; hareketin çalıştırdığı kaslar (h.kaslar) kırmızıya boyanır. Pozlar atafit/form.py
   içindeki POZ3D'den veri/atafit.json ile gelir; iskelet docs/poz3d.js ile kurulur (testler aynı çözücüyü kullanır).
   Ekipman (halter, dambıl, kablo, bank, makine) her karede vücudun noktalarına göre yerleştirilir.
   Sahne tek: hangi kutuda açılırsa tuval oraya taşınır. */
import * as THREE from "./vendor/three-paket.js";

const { GLTFLoader, OrbitControls } = THREE;
const MODEL = "3d/insan.glb?v=20261229";

/* ------------------------------------------------ zamanlama (2B oynatıcıyla aynı döngü) */
const SURE = { bekle: 0.6, git: 1.8, don: 1.8 };
const TUR = SURE.bekle * 2 + SURE.git + SURE.don;
function evre(sn) {
  let t = sn % TUR;
  if (t < SURE.bekle) return 0;
  t -= SURE.bekle;
  if (t < SURE.git) return t / SURE.git;
  t -= SURE.git;
  if (t < SURE.bekle) return 1;
  return 1 - (t - SURE.bekle) / SURE.don;
}
const yumusat = u => u * u * (3 - 2 * u);

// İki poz arasında ara değer: sayılar ve diziler doğrusal, nesneler iç içe, metinler başlangıçtaki gibi
export function karistir(a, b, u) {
  if (typeof a === "number" && typeof b === "number") return a + (b - a) * u;
  if (Array.isArray(a) && Array.isArray(b)) return a.map((x, i) => karistir(x, b[i], u));
  if (a && b && typeof a === "object" && typeof b === "object") {
    const o = {};
    new Set([...Object.keys(a), ...Object.keys(b)]).forEach(k => {
      o[k] = k in a && k in b ? karistir(a[k], b[k], u) : (k in a ? a[k] : b[k]);
    });
    return o;
  }
  return a ?? b;
}

// Hareketin u anındaki pozu (0 başlangıç, 1 bitiş). P.ara varsa ara pozlardan geçer: [{u, ...poz alanları}]
export function pozAt(P, u) {
  const duraklar = [{ u: 0, poz: P.baslangic }, ...(P.ara || []).map(a => ({ u: a.u, poz: a.poz })), { u: 1, poz: P.bitis }];
  let i = 0;
  while (i < duraklar.length - 2 && u > duraklar[i + 1].u) i++;
  const a = duraklar[i], b = duraklar[i + 1];
  return karistir(a.poz, b.poz, b.u > a.u ? Math.min(1, Math.max(0, (u - a.u) / (b.u - a.u))) : 0);
}

/* ------------------------------------------------ kas renkleri */
// Figürün her köşesi (_KAS özniteliği) bölge numarası, kiriş oranı ve oyuk gölgesi taşır. scripts/kas_modeli.py yazar;
// bölge adlarının sırası GLB'nin içindedir (mesh.extras.bolgeler).
const KAS_RENK = { kas: 0x5f6782, kiris: 0xc3ccd6, ana: 0xe0383c, yardimci: 0xe79a72 };
export function kasBoya(mesh, kaslar) {
  const g = mesh.geometry, kas = g.attributes._kas, adlar = mesh.userData.bolgeler;
  if (!kas || !adlar) return;
  const renk = Object.fromEntries(Object.entries(KAS_RENK).map(([k, v]) => [k, new THREE.Color(v)]));
  const ana = new Set((kaslar && kaslar.ana) || []), yardimci = new Set((kaslar && kaslar.yardimci) || []);
  const tur = adlar.map(a => (ana.has(a) ? "ana" : yardimci.has(a) ? "yardimci" : "kas"));
  if (!g.attributes.color) g.setAttribute("color", new THREE.BufferAttribute(new Float32Array(kas.count * 3), 3));
  const hedef = g.attributes.color, c = new THREE.Color();
  for (let i = 0; i < kas.count; i++) {
    const t = tur[kas.getX(i)], kiris = kas.getY(i) / 255, golge = kas.getZ(i) / 255;
    c.copy(renk[t]).lerp(renk.kiris, t === "kas" ? kiris : kiris * 0.75).multiplyScalar(0.25 + 0.75 * golge * golge);
    hedef.setXYZ(i, c.r, c.g, c.b);
  }
  hedef.needsUpdate = true;
}

/* ------------------------------------------------ sahne (tek örnek) */
let sahneSoz = null;
function sahneKur() {
  if (sahneSoz) return sahneSoz;
  sahneSoz = new Promise((coz, reddet) => {
    const tuval = document.createElement("canvas");
    tuval.className = "uc-tuval";
    let renderer;
    try { renderer = new THREE.WebGLRenderer({ canvas: tuval, antialias: true, alpha: true }); }
    catch (e) { reddet(e); return; }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFShadowMap;   // three 0.187 yumuşak gölgeyi kaldırdı, zaten buna düşüyordu

    const sahne = new THREE.Scene();
    const kamera = new THREE.PerspectiveCamera(32, 4 / 3, 0.05, 50);
    const kontrol = new OrbitControls(kamera, tuval);
    kontrol.enableDamping = true;
    kontrol.enablePan = false;
    kontrol.minDistance = 1.6;
    kontrol.maxDistance = 7;
    kontrol.maxPolarAngle = Math.PI * 0.53;

    sahne.add(new THREE.HemisphereLight(0xffffff, 0x8a8f98, 1.6));
    const gunes = new THREE.DirectionalLight(0xffffff, 2.2);
    gunes.position.set(2.5, 4.5, 3);
    gunes.castShadow = true;
    gunes.shadow.mapSize.set(1024, 1024);
    Object.assign(gunes.shadow.camera, { left: -2, right: 2, top: 2.5, bottom: -1, near: 0.5, far: 12 });
    gunes.shadow.bias = -0.0005;
    gunes.shadow.normalBias = 0.015;
    sahne.add(gunes);
    const dolgu = new THREE.DirectionalLight(0xffffff, 1.5);
    dolgu.position.set(-3, 2, -2);
    sahne.add(dolgu);

    // Zemin: yumuşak gölge alan disk ve ince bir ızgara
    const zemin = new THREE.Mesh(new THREE.CircleGeometry(2.4, 64), new THREE.ShadowMaterial({ opacity: 0.18 }));
    zemin.rotation.x = -Math.PI / 2;
    zemin.receiveShadow = true;
    sahne.add(zemin);
    const izgara = new THREE.GridHelper(4.8, 24, 0x9aa3ad, 0x9aa3ad);
    izgara.material.transparent = true;
    izgara.material.opacity = 0.22;
    sahne.add(izgara);

    new GLTFLoader().load(MODEL, gltf => {
      const model = gltf.scene;
      const kemikler = {};
      let figur = null;
      model.traverse(o => {
        if (o.isBone) kemikler[o.name] = o;
        if (o.isMesh) {
          o.castShadow = true; o.receiveShadow = true; o.frustumCulled = false;
          o.material = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.5, metalness: 0, side: THREE.DoubleSide });
          figur = o;
        }
      });
      sahne.add(model);
      model.updateMatrixWorld(true);
      const cozucu = window.AtaFitPoz3D.cozucu(THREE, kemikler);
      coz({ renderer, tuval, sahne, kamera, kontrol, model, figur, cozucu, zemin, izgara });
    }, undefined, reddet);
  });
  return sahneSoz;
}

/* ------------------------------------------------ ekipman */
const RENK = { metal: 0x8d939b, koyu: 0x2a2e34, plaka: 0x1d2024, minder: 0x3a4149, iskelet: 0x5b636d, kablo: 0x20242a };
const malzeme = {};
const mat = ad => malzeme[ad] || (malzeme[ad] = new THREE.MeshStandardMaterial({
  color: RENK[ad], roughness: ad === "metal" ? 0.35 : 0.7, metalness: ad === "metal" ? 0.75 : 0.05 }));
const Y = new THREE.Vector3(0, 1, 0);

// Y ekseni boyunca uzanan silindir; yerlestir ile iki nokta arasına ya da eksene oturtulur
function silindir(r, boy, m, parca = 24) {
  const g = new THREE.Mesh(new THREE.CylinderGeometry(r, r, boy, parca), mat(m));
  g.castShadow = true; g.receiveShadow = true;
  return g;
}
function eksenle(nesne, merkez, eksen) {
  nesne.position.copy(merkez);
  nesne.quaternion.setFromUnitVectors(Y, eksen.clone().normalize());
}
function kutu(b, m) {
  const g = new THREE.Mesh(new THREE.BoxGeometry(...b), mat(m));
  g.castShadow = true; g.receiveShadow = true;
  return g;
}

// Halter: bar, kovanlar ve plakalar tek grup; grup Y ekseninde uzanır
function halterYap(tur) {
  const g = new THREE.Group();
  const ez = tur === "ez";
  const boy = ez ? 1.25 : 2.2, ic = ez ? 0.4 : 0.655, plakaR = ez ? 0.115 : 0.225;
  g.add(silindir(0.0135, boy, "metal"));
  [-1, 1].forEach(s => {
    const kovan = silindir(0.025, boy / 2 - ic, "metal");
    kovan.position.y = s * (ic + (boy / 2 - ic) / 2);
    g.add(kovan);
    const p1 = silindir(plakaR, 0.055, "plaka", 40);
    p1.userData.ad = "plaka";
    p1.position.y = s * (ic + 0.04);
    g.add(p1);
    if (!ez) { const p2 = silindir(plakaR * 0.72, 0.035, "plaka", 40); p2.userData.ad = "plaka"; p2.position.y = s * (ic + 0.1); g.add(p2); }
  });
  return g;
}
function dambilYap() {
  const g = new THREE.Group();
  g.add(silindir(0.017, 0.15, "metal"));
  [-1, 1].forEach(s => { const b = silindir(0.062, 0.07, "plaka", 8); b.position.y = s * 0.11; g.add(b); });
  return g;
}

// Parçalara ad verir (testler çarpışmayı parça parça ölçer; tutulan parçalar elle iç içe olabilir)
function etiket(nesne, ad, tutulan = false) {
  nesne.traverse(o => {
    if (!o.isMesh) return;
    if (o.userData.ad) { o.userData.tutulan = false; return; }   // önceden adlanmış parça (plaka) tutulmaz
    o.userData.ad = ad; o.userData.tutulan = tutulan;
  });
  return nesne;
}

// Ekipman tanımından sahne nesneleri; her biri "guncelle(n)" ile her karede yerleşir
export function ekipmanKur(liste, grup) {
  const parcalar = [];
  (liste || []).forEach(e => {
    if (e.tur === "halter" || e.tur === "ez") {
      const h = etiket(halterYap(e.tur), "halter", true); grup.add(h);
      parcalar.push(n => {
        let merkez, eksen;
        if (e.yer === "sirt") { merkez = n.sirt; eksen = n.sol; }
        else if (e.yer === "kalca") { merkez = n.legen.clone().addScaledVector(n.gogusOn, 0.172).addScaledVector(n.gogusYon, 0.07); eksen = n.sol; }
        else { merkez = n.eller; eksen = n.el_l.clone().sub(n.el_r); }
        eksenle(h, merkez, eksen.lengthSq() > 1e-6 ? eksen : n.sol);
      });
    } else if (e.tur === "dambil") {
      // tutamak: makine kolu (yalnızca tutma yeri)
      ["l", "r"].forEach(y => {
        const d = etiket(e.tutamak ? silindir(0.018, 0.16, "koyu") : dambilYap(), "dambil", true); grup.add(d);
        parcalar.push(n => eksenle(d, n[`el_${y}`], n[`kavrama_${y}`]));
      });
    } else if (e.tur === "dambil_tek") {
      // İki elle tutulan tek dambıl: üst plaka avuçların üstüne oturur, dambıl dikey olarak aşağı sarkar
      const d = etiket(dambilYap(), "dambil", true); grup.add(d);
      const yukari = new THREE.Vector3(0, 1, 0);
      parcalar.push(n => eksenle(d, n.eller.clone().addScaledVector(yukari, -0.075), yukari));
    } else if (e.tur === "tutamak") {
      // Düz bar ya da dar (V) tutamak: dar olanda her elde bir kavrama, ikisi kabloya doğru birleşir
      const ip = etiket(silindir(0.004, 1, "kablo", 8), "kablo"); grup.add(ip);
      const ucNokta = new THREE.Vector3(...e.kablo);
      const makara = etiket(silindir(0.045, 0.03, "koyu"), "makara"); grup.add(makara);
      eksenle(makara, ucNokta, new THREE.Vector3(1, 0, 0));
      const cubuk = (r, boy) => { const c = etiket(silindir(r, boy, "metal"), "tutamak", true); grup.add(c); return c; };
      const bar = e.dar ? null : cubuk(0.014, e.boy || 0.5);
      const kavrama = e.dar ? [cubuk(0.016, 0.12), cubuk(0.016, 0.12)] : [];
      const kol = e.dar ? [cubuk(0.01, 1), cubuk(0.01, 1)] : [];
      parcalar.push(n => {
        let bag = n.eller;
        if (e.dar) {
          bag = n.eller.clone().addScaledVector(ucNokta.clone().sub(n.eller).normalize(), 0.1);
          ["l", "r"].forEach((y, i) => {
            eksenle(kavrama[i], n[`el_${y}`], n[`kavrama_${y}`]);
            const d = bag.clone().sub(n[`el_${y}`]);
            kol[i].scale.set(1, Math.max(d.length(), 0.01), 1);
            eksenle(kol[i], n[`el_${y}`].clone().addScaledVector(d, 0.5), d);
          });
        } else {
          const eksen = n.el_l.clone().sub(n.el_r);
          eksenle(bar, n.eller, eksen.lengthSq() > 1e-6 ? eksen : n.sol);
        }
        const yon = bag.clone().sub(ucNokta);
        ip.scale.set(1, yon.length(), 1);
        eksenle(ip, ucNokta.clone().addScaledVector(yon, 0.5), yon);
      });
    } else if (e.tur === "kol_mil") {
      // Pec deck kolları: her elde dikey tutamak; tutamağın üst ucundan makinenin dönme miline (mil, sağda x aynalanır) bir boru
      ["l", "r"].forEach((y, i) => {
        const tut = etiket(silindir(0.018, 0.16, "koyu"), "tutamak", true); grup.add(tut);
        const kol = etiket(silindir(0.02, 1, "iskelet", 16), "kol"); grup.add(kol);
        const mil = new THREE.Vector3(i ? -e.mil[0] : e.mil[0], e.mil[1], e.mil[2]);
        parcalar.push(n => {
          const el = n[`el_${y}`], eksen = n[`kavrama_${y}`].clone();
          if (eksen.y < 0) eksen.negate();               // tutamağın üst ucu yukarıda
          eksenle(tut, el, eksen);
          const ust = el.clone().addScaledVector(eksen, 0.08), d = mil.clone().sub(ust);
          kol.scale.set(1, Math.max(d.length(), 0.01), 1);
          eksenle(kol, ust.clone().addScaledVector(d, 0.5), d);
        });
      });
    } else if (e.tur === "ped") {
      // Silindir ped: bilek önü/arkası (makine leg extension, leg curl) ya da diz üstü (oturarak calf raise)
      // diz pedinde eller pedin üstünde durur (tutulan: elle temas çarpışma sayılmaz)
      const ped = etiket(silindir(e.r || 0.05, e.boy || 0.42, "minder"), "ped", e.yer === "diz"); grup.add(ped);
      parcalar.push(n => {
        let m;
        if (e.yer === "diz") m = n.diz_l.clone().add(n.diz_r).multiplyScalar(0.5).lerp(n.kalca_l.clone().add(n.kalca_r).multiplyScalar(0.5), 0.18).addScaledVector(n.uylukUst, 0.12);
        else m = n.bilek_l.clone().add(n.bilek_r).multiplyScalar(0.5).lerp(n.diz_l.clone().add(n.diz_r).multiplyScalar(0.5), 0.24).addScaledVector(n.kavalOn, (e.taraf || 1) * 0.11);
        eksenle(ped, m, n.sol);
      });
    } else if (e.tur === "ayaklik") {
      // Leg press ve hack squat platformu: ayak tabanının altında, tabana paralel
      const p = etiket(kutu([0.7, 0.03, 0.5], "iskelet"), "ayaklik"); grup.add(p);
      parcalar.push(n => {
        const t = n.taban;
        const merkez = t.reduce((a, v) => a.add(v), new THREE.Vector3()).multiplyScalar(1 / t.length);
        const boy = t[2].clone().sub(t[0]).normalize();
        // normal ayak bileğinden tabana doğru (platform tabanın dış yüzünde durur)
        const normal = boy.clone().cross(n.sol).normalize();
        if (normal.dot(merkez.clone().sub(n.bilek_l.clone().add(n.bilek_r).multiplyScalar(0.5))) < 0) normal.negate();
        p.position.copy(merkez).addScaledVector(normal, 0.016);
        p.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(n.sol, normal, n.sol.clone().cross(normal)));
      });
    } else if (e.tur === "sirtped") {
      // Hack squat: sırta ve omuzlara dayanan kızak; gövdeyle birlikte hareket eder
      const p = etiket(kutu([0.5, 0.95, 0.07], "minder"), "sirtped"); grup.add(p);
      const omuzluk = [-1, 1].map(() => { const o = etiket(kutu([0.09, 0.07, 0.16], "minder"), "sirtped"); grup.add(o); return o; });
      // omuzluğun yanındaki tutamaklar: eller bunları kavrar, kısa bir boru omuzluğa bağlar
      const kulp = [0, 1].map(() => { const k = etiket(silindir(0.016, 0.12, "koyu"), "tutamak", true); grup.add(k); return k; });
      const bag = [0, 1].map(() => { const k = etiket(silindir(0.012, 1, "iskelet", 12), "boru"); grup.add(k); return k; });
      parcalar.push(n => {
        const yuk = n.gogusYon, geri = n.gogusOn.clone().negate();
        const m = n.legen.clone().lerp(n.boyun, 0.5).addScaledVector(geri, 0.175);
        p.position.copy(m);
        p.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(n.sol, yuk, n.sol.clone().cross(yuk)));
        omuzluk.forEach((o, i) => {
          // omuzluk kürek üstüne, eklemin biraz içine oturur (kol yana açılınca deltoide girmesin)
          o.position.copy(n[i ? "omuz_r" : "omuz_l"]).addScaledVector(yuk, 0.125).addScaledVector(geri, 0.02).addScaledVector(n.sol, i ? 0.02 : -0.02);
          o.quaternion.copy(p.quaternion);
          const y = i ? "r" : "l", el = n[`el_${y}`];
          eksenle(kulp[i], el, n[`kavrama_${y}`]);
          const uc = o.position.clone().addScaledVector(n.sol, i ? -0.045 : 0.045);
          const d = el.clone().addScaledVector(n[`kavrama_${y}`], 0.06).sub(uc);
          bag[i].scale.set(1, Math.max(d.length(), 0.01), 1);
          eksenle(bag[i], uc.clone().addScaledVector(d, 0.5), d);
        });
      });
    } else if (e.tur === "kutu") {
      const k = etiket(kutu(e.b, e.m || "minder"), e.ad || (e.m === "iskelet" ? "iskelet" : "minder"), !!e.tutulan);
      k.position.set(...e.k);
      if (e.ax) k.rotation.x = e.ax * Math.PI / 180;
      grup.add(k);
    } else if (e.tur === "boru") {
      const a = new THREE.Vector3(...e.a), b = new THREE.Vector3(...e.b), d = b.clone().sub(a);
      const s = etiket(silindir(e.r || 0.022, d.length(), e.m || "iskelet", 16), e.ad || "boru", !!e.tutulan);
      eksenle(s, a.clone().addScaledVector(d, 0.5), d);
      grup.add(s);
    }
  });
  return parcalar;
}

/* ------------------------------------------------ kamera */
const GORUNUS = { yan: [1, 0.14, 0.42], on: [0, 0.12, 1], arka: [-0.5, 0.16, -1], capraz: [0.72, 0.28, 0.72], ust: [0.5, 0.75, 0.5] };

/* ------------------------------------------------ oynatıcı */
let aktif = null;   // o an tuvali kullanan oynatıcı

export async function oynatici(kutuEl, h, ad, azHareket) {
  const S = await sahneKur();
  const sahneEl = kutuEl.querySelector(".form-sahne");
  const kay = kutuEl.querySelector(".form-kay"), dugme = kutuEl.querySelector(".form-oyna");
  if (aktif) aktif.birak();
  sahneEl.replaceChildren(S.tuval);
  S.tuval.setAttribute("role", "img");
  S.tuval.setAttribute("aria-label", `${ad}: üç boyutlu hareket gösterimi`);

  // Önceki hareketin ekipmanını kaldır
  if (S.ekipman) { S.sahne.remove(S.ekipman); S.ekipman.traverse(o => { if (o.geometry) o.geometry.dispose(); }); }
  S.ekipman = new THREE.Group();
  S.sahne.add(S.ekipman);
  kasBoya(S.figur, h.kaslar);
  const P = h.poz3d;
  const parcalar = ekipmanKur(P.ekipman, S.ekipman);

  // Kamera: hareketin bütün evrelerinde gövdeyi ve ekipmanı içine alan kutu. Her görünüşte kutunun köşeleri
  // kadraja sığacak kadar uzaklaşır; baş, bar ve ayaklar kesilmez (eski sabit yükseklik sınırı başı kesiyordu).
  const kapsam = new THREE.Box3(), parca = new THREE.Box3(), boyut = new THREE.Vector3();
  const PAY = { el_l: 0.09, el_r: 0.09, dirsek_l: 0.07, dirsek_r: 0.07, omuz_l: 0.09, omuz_r: 0.09, legen: 0.16,
    diz_l: 0.08, diz_r: 0.08, bilek_l: 0.08, bilek_r: 0.08, parmak_l: 0.06, parmak_r: 0.06 };
  for (let i = 0; i <= 8; i++) {
    const p = pozAt(P, i / 8);
    const n = S.cozucu.uygula(p, p.kok || P.kok);
    const ekle = (v, r) => kapsam.union(parca.setFromCenterAndSize(v, boyut.setScalar(2 * r)));
    Object.entries(PAY).forEach(([k, r]) => ekle(n[k], r));
    ekle(n.bas.clone().add(n.bas.clone().sub(n.boyun).normalize().multiplyScalar(0.11)), 0.13);   // başın tepesi
    parcalar.forEach(f => f(n));
    S.ekipman.updateMatrixWorld(true);
    if (S.ekipman.children.length) kapsam.union(parca.setFromObject(S.ekipman));
  }
  const merkez = kapsam.getCenter(new THREE.Vector3());
  const koseler = [0, 1, 2, 3, 4, 5, 6, 7].map(i => new THREE.Vector3(
    i & 1 ? kapsam.max.x : kapsam.min.x, i & 2 ? kapsam.max.y : kapsam.min.y, i & 4 ? kapsam.max.z : kapsam.min.z).sub(merkez));
  const sigdir = v => {
    const sag = new THREE.Vector3(0, 1, 0).cross(v).normalize(), ust = v.clone().cross(sag);
    const tanD = Math.tan(S.kamera.fov * Math.PI / 360), tanY = tanD * S.kamera.aspect;
    return koseler.reduce((d, c) => {
      const z = c.dot(v);
      return Math.max(d, z + Math.abs(c.dot(ust)) / tanD, z + Math.abs(c.dot(sag)) / tanY);
    }, 0) * 1.06;
  };
  const gorunus = ad => {
    const v = new THREE.Vector3(...(GORUNUS[ad] || GORUNUS.yan)).normalize();
    S.kamera.position.copy(merkez).addScaledVector(v, Math.max(2.4, sigdir(v)));
    S.kontrol.target.copy(merkez);
    S.kontrol.update();
    kutuEl.querySelectorAll(".uc-gorunus").forEach(b => b.setAttribute("aria-pressed", b.dataset.gorunus === ad));
  };

  const boyutla = () => {
    const w = sahneEl.clientWidth || 480, hgt = sahneEl.clientHeight || Math.round(w * 0.72);
    S.renderer.setSize(w, hgt, false);
    S.kamera.aspect = w / hgt;
    S.kamera.updateProjectionMatrix();
  };
  boyutla();
  gorunus(P.gorunus || "capraz");
  const gozcu = new ResizeObserver(boyutla);
  gozcu.observe(sahneEl);

  let calisiyor = !azHareket, t0 = null, u = 0, hiz = 1, simdi = 0;
  const kur = () => {
    const p = pozAt(P, yumusat(u));
    const n = S.cozucu.uygula(p, p.kok || P.kok);
    parcalar.forEach(f => f(n));
    kay.value = Math.round(u * 100);
  };
  const kare = zaman => {
    if (aktif !== durum) return;
    if (!kutuEl.isConnected) { durum.birak(); return; }
    const gorunur = kutuEl.getClientRects().length > 0;
    if (calisiyor && gorunur) {
      if (t0 == null) t0 = zaman - simdi * 1000 / hiz;
      simdi = (zaman - t0) / 1000 * hiz;
      u = evre(simdi);
      kur();
    }
    S.kontrol.update();
    if (gorunur) S.renderer.render(S.sahne, S.kamera);
    requestAnimationFrame(kare);
  };
  const oyna = ac => {
    calisiyor = ac; t0 = null;
    dugme.textContent = ac ? "Durdur" : "Oynat";
    dugme.setAttribute("aria-pressed", ac);
  };
  const kayDinle = () => { if (calisiyor) oyna(false); u = kay.value / 100; kur(); };
  const dugmeDinle = () => oyna(!calisiyor);
  const tikDinle = e => {
    const g = e.target.closest(".uc-gorunus");
    if (g) gorunus(g.dataset.gorunus);
    const hz = e.target.closest(".uc-hiz");
    if (hz) {
      hiz = Number(hz.dataset.hiz); t0 = null;
      kutuEl.querySelectorAll(".uc-hiz").forEach(b => b.setAttribute("aria-pressed", b === hz));
    }
  };
  kay.addEventListener("input", kayDinle);
  dugme.addEventListener("click", dugmeDinle);
  kutuEl.addEventListener("click", tikDinle);
  const durum = {
    birak() {
      gozcu.disconnect();
      kay.removeEventListener("input", kayDinle);
      dugme.removeEventListener("click", dugmeDinle);
      kutuEl.removeEventListener("click", tikDinle);
      if (aktif === durum) aktif = null;
    },
  };
  aktif = durum;
  kur(); oyna(calisiyor);
  requestAnimationFrame(kare);
}

// Geliştirme ve testler için: o anki kareyi çizip resim olarak döndürür
export async function _kare() {
  const S = await sahneKur();
  S.kontrol.update();
  S.renderer.render(S.sahne, S.kamera);
  return S.tuval.toDataURL("image/jpeg", 0.8);
}

// WebGL var mı (yoksa arayüz yalnızca metni gösterir)
export function destekli() {
  try {
    const c = document.createElement("canvas");
    return !!(window.WebGLRenderingContext && (c.getContext("webgl2") || c.getContext("webgl")));
  } catch { return false; }
}
