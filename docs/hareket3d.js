/* AtaFit 3B hareket gösterimi.
   Gerçek oranlı bir insan modeli (Mesh2Motion, CC0) hareketin iki ucu arasında oynatılır. Pozlar atafit/form.py
   içindeki POZ3D'den veri/atafit.json ile gelir; iskelet docs/poz3d.js ile kurulur (testler aynı çözücüyü kullanır).
   Ekipman (halter, dambıl, kablo, bank, makine) her karede vücudun noktalarına göre yerleştirilir.
   Sahne tek: hangi kutuda açılırsa tuval oraya taşınır. */
import * as THREE from "./vendor/three-paket.js";

const { GLTFLoader, OrbitControls } = THREE;
const MODEL = "3d/insan.glb";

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
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;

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
    sahne.add(gunes);
    const dolgu = new THREE.DirectionalLight(0xffffff, 0.6);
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
      model.traverse(o => {
        if (o.isBone) kemikler[o.name] = o;
        if (o.isMesh) {
          o.castShadow = true; o.receiveShadow = true; o.frustumCulled = false;
          o.material = new THREE.MeshStandardMaterial({ color: 0xc9ccd1, roughness: 0.62, metalness: 0.02 });
        }
      });
      sahne.add(model);
      model.updateMatrixWorld(true);
      const cozucu = window.AtaFitPoz3D.cozucu(THREE, kemikler);
      coz({ renderer, tuval, sahne, kamera, kontrol, model, cozucu, zemin, izgara });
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
    p1.position.y = s * (ic + 0.04);
    g.add(p1);
    if (!ez) { const p2 = silindir(plakaR * 0.72, 0.035, "plaka", 40); p2.position.y = s * (ic + 0.1); g.add(p2); }
  });
  return g;
}
function dambilYap() {
  const g = new THREE.Group();
  g.add(silindir(0.017, 0.15, "metal"));
  [-1, 1].forEach(s => { const b = silindir(0.062, 0.07, "plaka", 8); b.position.y = s * 0.11; g.add(b); });
  return g;
}

// Ekipman tanımından sahne nesneleri; her biri "guncelle(n)" ile her karede yerleşir
function ekipmanKur(liste, grup) {
  const parcalar = [];
  (liste || []).forEach(e => {
    if (e.tur === "halter" || e.tur === "ez") {
      const h = halterYap(e.tur); grup.add(h);
      parcalar.push(n => {
        let merkez, eksen;
        if (e.yer === "sirt") { merkez = n.sirt; eksen = n.sol; }
        else if (e.yer === "kalca") { merkez = n.legen.clone().addScaledVector(n.gogusOn, 0.16).addScaledVector(n.gogusYon, 0.06); eksen = n.sol; }
        else { merkez = n.eller; eksen = n.el_l.clone().sub(n.el_r); }
        eksenle(h, merkez, eksen.lengthSq() > 1e-6 ? eksen : n.sol);
      });
    } else if (e.tur === "dambil") {
      // tutamak: makine kolu (yalnızca tutma yeri)
      ["l", "r"].forEach(y => {
        const d = e.tutamak ? silindir(0.018, 0.16, "koyu") : dambilYap(); grup.add(d);
        parcalar.push(n => eksenle(d, n[`el_${y}`], n[`kavrama_${y}`]));
      });
    } else if (e.tur === "dambil_tek") {
      // İki elle tutulan tek dambıl: ön kollar boyunca durur
      const d = dambilYap(); grup.add(d);
      parcalar.push(n => eksenle(d, n.eller, n.onKol_l.clone().add(n.onKol_r)));
    } else if (e.tur === "tutamak") {
      const boy = e.boy || 0.5;
      const bar = silindir(0.014, boy, "metal"); grup.add(bar);
      const ip = silindir(0.004, 1, "kablo", 8); grup.add(ip);
      const ucNokta = new THREE.Vector3(...e.kablo);
      const makara = silindir(0.045, 0.03, "koyu"); grup.add(makara);
      eksenle(makara, ucNokta, new THREE.Vector3(1, 0, 0));
      parcalar.push(n => {
        const eksen = e.dar ? n.ileri.clone() : n.el_l.clone().sub(n.el_r);
        eksenle(bar, n.eller, eksen.lengthSq() > 1e-6 ? eksen : n.sol);
        const yon = n.eller.clone().sub(ucNokta);
        ip.scale.set(1, yon.length(), 1);
        eksenle(ip, ucNokta.clone().addScaledVector(yon, 0.5), yon);
      });
    } else if (e.tur === "ped") {
      // Silindir ped: bilek önü/arkası (makine leg extension, leg curl) ya da diz üstü (oturarak calf raise)
      const ped = silindir(e.r || 0.05, e.boy || 0.42, "minder"); grup.add(ped);
      parcalar.push(n => {
        let m;
        if (e.yer === "diz") m = n.diz_l.clone().add(n.diz_r).multiplyScalar(0.5).lerp(n.kalca_l.clone().add(n.kalca_r).multiplyScalar(0.5), 0.18).addScaledVector(n.uylukUst, 0.1);
        else m = n.bilek_l.clone().add(n.bilek_r).multiplyScalar(0.5).lerp(n.diz_l.clone().add(n.diz_r).multiplyScalar(0.5), 0.12).addScaledVector(n.kavalOn, (e.taraf || 1) * 0.085);
        eksenle(ped, m, n.sol);
      });
    } else if (e.tur === "ayaklik") {
      // Leg press ve hack squat platformu: ayak tabanının altında, tabana paralel
      const p = kutu([0.7, 0.03, 0.5], "iskelet"); grup.add(p);
      parcalar.push(n => {
        const t = n.taban;
        const merkez = t.reduce((a, v) => a.add(v), new THREE.Vector3()).multiplyScalar(1 / t.length);
        const boy = t[2].clone().sub(t[0]).normalize();
        const normal = boy.clone().cross(n.sol).normalize().negate();
        p.position.copy(merkez).addScaledVector(normal, -0.02);
        p.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(n.sol, normal, n.sol.clone().cross(normal)));
      });
    } else if (e.tur === "sirtped") {
      // Hack squat: sırta ve omuzlara dayanan kızak; gövdeyle birlikte hareket eder
      const p = kutu([0.5, 0.95, 0.07], "minder"); grup.add(p);
      const omuzluk = [-1, 1].map(() => { const o = kutu([0.11, 0.07, 0.16], "minder"); grup.add(o); return o; });
      parcalar.push(n => {
        const yuk = n.gogusYon, geri = n.gogusOn.clone().negate();
        const m = n.legen.clone().lerp(n.boyun, 0.5).addScaledVector(geri, 0.15);
        p.position.copy(m);
        p.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(n.sol, yuk, n.sol.clone().cross(yuk)));
        omuzluk.forEach((o, i) => {
          o.position.copy(n[i ? "omuz_r" : "omuz_l"]).addScaledVector(yuk, 0.09).addScaledVector(geri, 0.02);
          o.quaternion.copy(p.quaternion);
        });
      });
    } else if (e.tur === "kutu") {
      const k = kutu(e.b, e.m || "minder");
      k.position.set(...e.k);
      if (e.ax) k.rotation.x = e.ax * Math.PI / 180;
      grup.add(k);
    } else if (e.tur === "boru") {
      const a = new THREE.Vector3(...e.a), b = new THREE.Vector3(...e.b), d = b.clone().sub(a);
      const s = silindir(e.r || 0.022, d.length(), e.m || "iskelet", 16);
      eksenle(s, a.clone().addScaledVector(d, 0.5), d);
      grup.add(s);
    }
  });
  return parcalar;
}

/* ------------------------------------------------ kamera */
const GORUNUS = { yan: [1, 0.14, 0.42], on: [0, 0.12, 1], capraz: [0.72, 0.28, 0.72], ust: [0.5, 0.75, 0.5] };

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
  const P = h.poz3d;
  const parcalar = ekipmanKur(P.ekipman, S.ekipman);

  // Kamera hedefi: iki pozun gövde merkezlerinin ortası
  const merkez = new THREE.Vector3();
  [P.baslangic, P.bitis].forEach(p => {
    const n = S.cozucu.uygula(p, p.kok || P.kok);
    merkez.add(n.legen.clone().lerp(n.boyun, 0.3)).add(n.eller.clone().lerp(n.legen, 0.5));
  });
  merkez.multiplyScalar(0.25);
  merkez.y = Math.max(0.55, Math.min(1.1, merkez.y));
  const gorunus = ad => {
    const v = GORUNUS[ad] || GORUNUS.yan, uz = P.uzaklik || 3.6;
    S.kamera.position.copy(merkez).add(new THREE.Vector3(...v).normalize().multiplyScalar(uz));
    S.kontrol.target.copy(merkez);
    S.kontrol.update();
    kutuEl.querySelectorAll(".uc-gorunus").forEach(b => b.setAttribute("aria-pressed", b.dataset.gorunus === ad));
  };
  gorunus(P.gorunus || "capraz");

  const boyutla = () => {
    const w = sahneEl.clientWidth || 480, hgt = sahneEl.clientHeight || Math.round(w * 0.72);
    S.renderer.setSize(w, hgt, false);
    S.kamera.aspect = w / hgt;
    S.kamera.updateProjectionMatrix();
  };
  boyutla();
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
