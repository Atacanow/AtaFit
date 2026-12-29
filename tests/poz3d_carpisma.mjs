// AtaFit 3B hareketlerinin çarpışma simülasyonu (node). tests/test_atafit.py çağırır.
// Kas figürünün dış yüzeyini (tests/veri/govde.glb: docs/3d/insan.glb ile aynı iskelet ve ağırlıklar, iç içe kaslar yerine
// tek parça kabuk; ikisini de scripts/kas_modeli.py yazar) her karede iskeletle birlikte büker (doğrusal deri bükme, tarayıcıdaki
// gibi) ve ekipmanı (docs/hareket3d.js ekipmanKur) aynı karede yerleştirir. Ölçülenler, metre:
//   ekipman: ekipman vücuda ne kadar giriyor ("parça>bölge"). İki yönden bakılır: ekipman yüzeyinden alınan noktalar
//            derinin içinde mi (üç eksende ışın sayımı, çoğunluk; bar yüzden geçiyor mu) ve derinin köşeleri ekipmanın
//            içinde mi (bank, ped, plaka). Eller tuttukları parçayla (bar, dambıl, tutamak) iç içe olabilir, sayılmaz.
//   yakin:   parça ile bölge arasındaki en kısa uzaklık (bar göğse değiyor mu, deadliftte bar bacağa yakın mı)
//   kendi:   ön kol ve el gövdeye, başa ya da bacağa ne kadar giriyor
//   tutus:   avuç ortası en yakın ekipmana ne kadar uzak
//   zemin:   derinin en alçak noktası;  cene: başın en alçak noktası (ayakta ve asılıyken çene)
// Kullanım: node tests/poz3d_carpisma.mjs [hareket ...]   (AF_POZ ile başka poz dosyası, AF_EVRE ile kare sayısı,
//            AF_YER=1 ile her girişin en derin noktası)
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";
import path from "node:path";

const kok = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const THREE = await import(pathToFileURL(path.join(kok, "docs/vendor/three-paket.js")).href);
const require = createRequire(import.meta.url);
const { cozucu } = require(path.join(kok, "docs/poz3d.js"));
const { pozAt, ekipmanKur } = await import(pathToFileURL(path.join(kok, "docs/hareket3d.js")).href);

// ------------------------------------------------ GLB: iskelet ve deri
const glb = readFileSync(path.join(kok, "tests/veri/govde.glb"));
const jsonUz = glb.readUInt32LE(12);
const J = JSON.parse(glb.subarray(20, 20 + jsonUz).toString("utf8"));
const binBas = 20 + jsonUz + 8;
function erisimci(i) {
  const a = J.accessors[i], bv = J.bufferViews[a.bufferView];
  const bilesen = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 }[a.type];
  const [oku, boy] = { 5126: ["readFloatLE", 4], 5121: ["readUInt8", 1], 5123: ["readUInt16LE", 2], 5125: ["readUInt32LE", 4] }[a.componentType];
  const adim = bv.byteStride || bilesen * boy;
  const cikti = new Float64Array(a.count * bilesen);
  const bas = binBas + (bv.byteOffset || 0) + (a.byteOffset || 0);
  for (let k = 0; k < a.count; k++)
    for (let c = 0; c < bilesen; c++) cikti[k * bilesen + c] = glb[oku](bas + k * adim + c * boy);
  return cikti;
}
const eklemler = new Set(J.skins[0].joints);
const nesne = J.nodes.map((n, i) => {
  const o = eklemler.has(i) ? new THREE.Bone() : new THREE.Group();
  o.name = n.name || "";
  if (n.translation) o.position.fromArray(n.translation);
  if (n.rotation) o.quaternion.fromArray(n.rotation);
  if (n.scale) o.scale.fromArray(n.scale);
  return o;
});
J.nodes.forEach((n, i) => (n.children || []).forEach(c => nesne[i].add(nesne[c])));
const sahne = new THREE.Group();
J.scenes[J.scene || 0].nodes.forEach(i => sahne.add(nesne[i]));
sahne.updateMatrixWorld(true);
const kemikler = {};
nesne.forEach(o => { if (o.isBone) kemikler[o.name] = o; });
const deriKemik = J.skins[0].joints.map(i => nesne[i]);
const ibmDizi = erisimci(J.skins[0].inverseBindMatrices);
const IBM = deriKemik.map((_, k) => new THREE.Matrix4().fromArray(ibmDizi.slice(k * 16, k * 16 + 16)));
const ilkel = J.meshes[0].primitives[0];
const KON = erisimci(ilkel.attributes.POSITION), NOR = erisimci(ilkel.attributes.NORMAL);
const EK = erisimci(ilkel.attributes.JOINTS_0), AG = erisimci(ilkel.attributes.WEIGHTS_0);
const UC = erisimci(ilkel.indices);
const N = KON.length / 3, T = UC.length / 3;

// Her köşenin bölgesi: en büyük ağırlıklı kemiğe göre
const bolgeAd = ad => {
  if (/^(omuz|kolust|dirsek)_/.test(ad)) return "ustkol";      // yardımcı kemikler (docs/poz3d.js yardimciKur)
  if (/^onkolust_/.test(ad)) return "onkol";
  if (/^(kalca|dizy)_/.test(ad)) return "bacak";
  if (/^head/.test(ad)) return "bas";
  if (/^neck/.test(ad)) return "boyun";
  if (/^(pelvis|spine|root)/.test(ad)) return "govde";
  if (/^(clavicle|upperarm)/.test(ad)) return "ustkol";
  if (/^lowerarm/.test(ad)) return "onkol";
  if (/^(hand|index|middle|ring|pinky|thumb)/.test(ad)) return "el";
  if (/^(thigh|calf)/.test(ad)) return "bacak";
  return "ayak";
};
const BOLGE = new Array(N);
for (let v = 0; v < N; v++) {
  let en = 0;
  for (let c = 1; c < 4; c++) if (AG[v * 4 + c] > AG[v * 4 + en]) en = c;
  BOLGE[v] = bolgeAd(deriKemik[EK[v * 4 + en]].name);
}
// Köşeye komşu üçgenler (aynı konumdaki köşeler, doku dikişleri, birleştirilir)
const konumNo = new Map(), KNO = new Int32Array(N);
for (let v = 0; v < N; v++) {
  const k = `${Math.round(KON[v * 3] * 1e5)},${Math.round(KON[v * 3 + 1] * 1e5)},${Math.round(KON[v * 3 + 2] * 1e5)}`;
  if (!konumNo.has(k)) konumNo.set(k, konumNo.size);
  KNO[v] = konumNo.get(k);
}
const komsuKonum = Array.from({ length: konumNo.size }, () => []);
for (let t = 0; t < T; t++) for (let e = 0; e < 3; e++) komsuKonum[KNO[UC[t * 3 + e]]].push(t);

const c = cozucu(THREE, kemikler);
const deri = new Float64Array(N * 3), deriN = new Float64Array(N * 3);
function deriBuk() {
  const M = deriKemik.map((b, k) => new THREE.Matrix4().multiplyMatrices(b.matrixWorld, IBM[k]).elements);
  for (let v = 0; v < N; v++) {
    const x = KON[v * 3], y = KON[v * 3 + 1], z = KON[v * 3 + 2];
    const nx = NOR[v * 3], ny = NOR[v * 3 + 1], nz = NOR[v * 3 + 2];
    let px = 0, py = 0, pz = 0, qx = 0, qy = 0, qz = 0;
    for (let c2 = 0; c2 < 4; c2++) {
      const w = AG[v * 4 + c2];
      if (!w) continue;
      const e = M[EK[v * 4 + c2]];
      px += w * (e[0] * x + e[4] * y + e[8] * z + e[12]);
      py += w * (e[1] * x + e[5] * y + e[9] * z + e[13]);
      pz += w * (e[2] * x + e[6] * y + e[10] * z + e[14]);
      qx += w * (e[0] * nx + e[4] * ny + e[8] * nz);
      qy += w * (e[1] * nx + e[5] * ny + e[9] * nz);
      qz += w * (e[2] * nx + e[6] * ny + e[10] * nz);
    }
    const l = Math.hypot(qx, qy, qz) || 1;
    deri[v * 3] = px; deri[v * 3 + 1] = py; deri[v * 3 + 2] = pz;
    deriN[v * 3] = qx / l; deriN[v * 3 + 1] = qy / l; deriN[v * 3 + 2] = qz / l;
  }
}

// ------------------------------------------------ içeride mi: üç eksende ışın sayımı
// Her eksen için deri, 5 mm aralıklı sütunlara bölünür; her sütunun deriyi kestiği noktalar sıralı tutulur. Nokta, kendi
// sütununda kendisinden ileride tek sayıda kesişim varsa o eksene göre içeridedir; üç eksenin çoğunluğu karar verir
// (deride 26 açık kenar var, tek eksen yanılabilir).
const SUTUN = 0.005;
const no2 = (i, k) => (i + 1000) * 2000 + (k + 1000);
const EKSEN = [[1, 2], [2, 0], [0, 1]];
let sutunlar = [], araSutun = [];          // eksen -> Map(no2 -> Float64Array sıralı kesişimler)
function isinKur(suzgec) {
  return [0, 1, 2].map(ek => {
    const [b, d] = EKSEN[ek];
    const m = new Map();
    for (let t = 0; t < T; t++) {
      if (suzgec && !suzgec(t)) continue;
      const A = UC[t * 3] * 3, B = UC[t * 3 + 1] * 3, C = UC[t * 3 + 2] * 3;
      const ab = deri[A + b], ad = deri[A + d], bb = deri[B + b], bd = deri[B + d], cb = deri[C + b], cd = deri[C + d];
      const det = (bd - cd) * (ab - cb) + (cb - bb) * (ad - cd);
      if (Math.abs(det) < 1e-14) continue;
      const i0 = Math.ceil(Math.min(ab, bb, cb) / SUTUN), i1 = Math.floor(Math.max(ab, bb, cb) / SUTUN);
      const k0 = Math.ceil(Math.min(ad, bd, cd) / SUTUN), k1 = Math.floor(Math.max(ad, bd, cd) / SUTUN);
      for (let i = i0; i <= i1; i++) for (let k = k0; k <= k1; k++) {
        const pb = i * SUTUN + 1.37e-7, pd = k * SUTUN + 2.91e-7;      // kenara tam denk gelmesin
        const l1 = ((bd - cd) * (pb - cb) + (cb - bb) * (pd - cd)) / det;
        const l2 = ((cd - ad) * (pb - cb) + (ab - cb) * (pd - cd)) / det;
        const l3 = 1 - l1 - l2;
        if (l1 < 0 || l2 < 0 || l3 < 0) continue;
        const a = no2(i, k);
        (m.get(a) || m.set(a, []).get(a)).push(l1 * deri[A + ek] + l2 * deri[B + ek] + l3 * deri[C + ek]);
      }
    }
    for (const [a, l] of m) m.set(a, Float64Array.from(l).sort());
    return m;
  });
}
function tekCift(p, ek, s = sutunlar) {
  const [b, d] = EKSEN[ek];
  const l = s[ek].get(no2(Math.round(p[b] / SUTUN), Math.round(p[d] / SUTUN)));
  if (!l) return 0;
  let lo = 0, hi = l.length;                 // p'den büyük ilk kesişim
  while (lo < hi) { const m = (lo + hi) >> 1; if (l[m] <= p[ek]) lo = m + 1; else hi = m; }
  return (l.length - lo) % 2;
}
// Hızlı eleme: derinin 0,15 m yakınında olmayan nokta içeride olamaz (kaba ızgara, 3 hücre genişletilmiş)
const KABA = 0.05;
const noK = (i, j, k) => ((i + 100) * 200 + (j + 100)) * 200 + (k + 100);
let kaba = new Set();
function kabaKur() {
  const ham = new Set();
  for (let v = 0; v < N; v++) ham.add(noK(Math.floor(deri[v * 3] / KABA), Math.floor(deri[v * 3 + 1] / KABA), Math.floor(deri[v * 3 + 2] / KABA)));
  kaba = new Set();
  for (const h of ham) {
    const k = h % 200 - 100, j = Math.floor(h / 200) % 200 - 100, i = Math.floor(h / 40000) - 100;
    for (let a = -3; a <= 3; a++) for (let b = -3; b <= 3; b++) for (let d = -3; d <= 3; d++) kaba.add(noK(i + a, j + b, k + d));
  }
}
const yakinda = p => kaba.has(noK(Math.floor(p[0] / KABA), Math.floor(p[1] / KABA), Math.floor(p[2] / KABA)));
const icerde = (p, s = sutunlar) => {
  if (!yakinda(p)) return false;
  const a = tekCift(p, 0, s), b = tekCift(p, 1, s);
  return a === b ? a === 1 : tekCift(p, 2, s) === 1;
};

// ------------------------------------------------ en yakın köşe ve yüzey uzaklığı
const HUCRE = 0.03;
const no3 = (x, y, z) => ((Math.floor(x / HUCRE) + 300) * 600 + (Math.floor(y / HUCRE) + 300)) * 600 + (Math.floor(z / HUCRE) + 300);
function izgaraKur(suzgec) {
  const g = new Map();
  for (let v = 0; v < N; v++) {
    if (suzgec && !suzgec(v)) continue;
    const k = no3(deri[v * 3], deri[v * 3 + 1], deri[v * 3 + 2]);
    (g.get(k) || g.set(k, []).get(k)).push(v);
  }
  return g;
}
function enYakinKose(g, p, enCok = 7) {
  const ix = Math.floor(p[0] / HUCRE), iy = Math.floor(p[1] / HUCRE), iz = Math.floor(p[2] / HUCRE);
  let en = -1, enU = Infinity;
  for (let r = 1; r <= enCok; r++) {
    for (let a = -r; a <= r; a++) for (let b = -r; b <= r; b++) for (let d = -r; d <= r; d++) {
      if (r > 1 && Math.max(Math.abs(a), Math.abs(b), Math.abs(d)) < r) continue;   // iç kabuklara bakıldı
      const l = g.get(((ix + a + 300) * 600 + (iy + b + 300)) * 600 + (iz + d + 300));
      if (!l) continue;
      for (const v of l) {
        const u = (p[0] - deri[v * 3]) ** 2 + (p[1] - deri[v * 3 + 1]) ** 2 + (p[2] - deri[v * 3 + 2]) ** 2;
        if (u < enU) { enU = u; en = v; }
      }
    }
    if (en >= 0 && Math.sqrt(enU) <= r * HUCRE) break;
  }
  return en;
}
// Noktanın üçgene uzaklığı (Ericson, en yakın nokta)
function ucgenUzak(p, t) {
  const a = UC[t * 3] * 3, b = UC[t * 3 + 1] * 3, cc = UC[t * 3 + 2] * 3;
  const A = [deri[a], deri[a + 1], deri[a + 2]], B = [deri[b], deri[b + 1], deri[b + 2]], C = [deri[cc], deri[cc + 1], deri[cc + 2]];
  const s = (u, v) => [u[0] - v[0], u[1] - v[1], u[2] - v[2]], n = (u, v) => u[0] * v[0] + u[1] * v[1] + u[2] * v[2];
  const ab = s(B, A), ac = s(C, A), ap = s(p, A);
  const d1 = n(ab, ap), d2 = n(ac, ap);
  let q;
  if (d1 <= 0 && d2 <= 0) q = A;
  else {
    const bp = s(p, B), d3 = n(ab, bp), d4 = n(ac, bp);
    const cp = s(p, C), d5 = n(ab, cp), d6 = n(ac, cp);
    const vc = d1 * d4 - d3 * d2, vb = d5 * d2 - d1 * d6, va = d3 * d6 - d5 * d4;
    if (d3 >= 0 && d4 <= d3) q = B;
    else if (d6 >= 0 && d5 <= d6) q = C;
    else if (vc <= 0 && d1 >= 0 && d3 <= 0) { const v = d1 / (d1 - d3); q = [A[0] + v * ab[0], A[1] + v * ab[1], A[2] + v * ab[2]]; }
    else if (vb <= 0 && d2 >= 0 && d6 <= 0) { const w = d2 / (d2 - d6); q = [A[0] + w * ac[0], A[1] + w * ac[1], A[2] + w * ac[2]]; }
    else if (va <= 0 && d4 - d3 >= 0 && d5 - d6 >= 0) {
      const w = (d4 - d3) / ((d4 - d3) + (d5 - d6)); q = [B[0] + w * (C[0] - B[0]), B[1] + w * (C[1] - B[1]), B[2] + w * (C[2] - B[2])];
    } else {
      const den = 1 / (va + vb + vc), v = vb * den, w = vc * den;
      q = [A[0] + ab[0] * v + ac[0] * w, A[1] + ab[1] * v + ac[1] * w, A[2] + ab[2] * v + ac[2] * w];
    }
  }
  return Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]);
}
function yuzeyUzak(p, v) {
  let en = Math.hypot(p[0] - deri[v * 3], p[1] - deri[v * 3 + 1], p[2] - deri[v * 3 + 2]);
  for (const t of komsuKonum[KNO[v]]) en = Math.min(en, ucgenUzak(p, t));
  return en;
}

// ------------------------------------------------ ekipman: örnek noktalar ve işaretli uzaklık
function ornekler(mesh) {
  const p = mesh.geometry.parameters, o = [];
  const ADIM = 0.015;
  if (mesh.geometry.type === "CylinderGeometry") {
    const r = p.radiusTop, h = p.height;
    const nh = Math.max(2, Math.ceil(h / ADIM)), nc = Math.max(8, Math.ceil(2 * Math.PI * r / ADIM));
    for (let i = 0; i <= nh; i++) {
      o.push([0, -h / 2 + h * i / nh, 0]);                                    // eksen
      for (let k = 0; k < nc; k++) { const a = 2 * Math.PI * k / nc; o.push([r * Math.cos(a), -h / 2 + h * i / nh, r * Math.sin(a)]); }
    }
    for (const yy of [-h / 2, h / 2]) for (let rr = ADIM; rr < r; rr += ADIM) {
      const n2 = Math.max(6, Math.ceil(2 * Math.PI * rr / ADIM));
      for (let k = 0; k < n2; k++) { const a = 2 * Math.PI * k / n2; o.push([rr * Math.cos(a), yy, rr * Math.sin(a)]); }
    }
  } else if (mesh.geometry.type === "BoxGeometry") {
    const b = [p.width, p.height, p.depth];
    for (let ek = 0; ek < 3; ek++) for (const s of [-1, 1]) {
      const [e1, e2] = [0, 1, 2].filter(e => e !== ek);
      const n1 = Math.max(1, Math.ceil(b[e1] / ADIM)), n2 = Math.max(1, Math.ceil(b[e2] / ADIM));
      for (let i = 0; i <= n1; i++) for (let k = 0; k <= n2; k++) {
        const q = [0, 0, 0];
        q[ek] = s * b[ek] / 2; q[e1] = -b[e1] / 2 + b[e1] * i / n1; q[e2] = -b[e2] / 2 + b[e2] * k / n2;
        o.push(q);
      }
    }
  }
  return o;
}
// Yerel koordinattaki noktanın parçaya işaretli uzaklığı (negatif: içinde); ölçek yok
function parcaUzak(mesh, q) {
  const p = mesh.geometry.parameters;
  if (mesh.geometry.type === "CylinderGeometry") {
    const r = p.radiusTop, h2 = p.height / 2;
    const dr = Math.hypot(q[0], q[2]) - r, dy = Math.abs(q[1]) - h2;
    return Math.min(Math.max(dr, dy), 0) + Math.hypot(Math.max(dr, 0), Math.max(dy, 0));
  }
  const d = [Math.abs(q[0]) - p.width / 2, Math.abs(q[1]) - p.height / 2, Math.abs(q[2]) - p.depth / 2];
  return Math.min(Math.max(...d), 0) + Math.hypot(...d.map(x => Math.max(x, 0)));
}

// ------------------------------------------------ hareketler
const paket = JSON.parse(readFileSync(path.join(kok, "docs/veri/atafit.json"), "utf8"));
const POZ = process.env.AF_POZ ? JSON.parse(readFileSync(process.env.AF_POZ, "utf8"))
  : Object.fromEntries(Object.entries(paket.kurallar.form.hareketler).map(([k, v]) => [k, v.poz3d]));
const KARE = Number(process.env.AF_EVRE || 17);
const EVRELER = Array.from({ length: KARE }, (_, i) => i / (KARE - 1));
const istenen = process.argv.slice(2);
const yuv = v => Math.round(v * 1000) / 1000;
const V = new THREE.Vector3(), Mt = new THREE.Matrix4();
const ARA = new Set(["govde", "boyun", "bas", "bacak"]);

const sonuc = {};
for (const [ad, P] of Object.entries(POZ)) {
  if (istenen.length && !istenen.includes(ad)) continue;
  const grup = new THREE.Group();
  const parcalar = ekipmanKur(P.ekipman, grup);
  const meshler = [];
  grup.traverse(o => { if (o.isMesh) meshler.push({ m: o, ad: o.userData.ad || "?", tutulan: !!o.userData.tutulan, yerel: ornekler(o) }); });
  const kareler = [];
  for (const u of EVRELER) {
    const poz = pozAt(P, u);
    const n = c.uygula(poz, poz.kok || P.kok);
    parcalar.forEach(f => f(n));
    grup.updateMatrixWorld(true);
    sahne.updateMatrixWorld(true);
    deriBuk();
    sutunlar = isinKur();
    // kol ve elsiz deri (gövde, boyun, baş, bacak): ön kolun gövdeye girişi bununla ölçülür, eller birbirine değince sayılmaz
    araSutun = isinKur(t => [0, 1, 2].every(e => ARA.has(BOLGE[UC[t * 3 + e]])));
    kabaKur();
    const tumu = izgaraKur();
    const avuc = [n.el_l, n.el_r];
    const ekipman = {}, yakin = {};
    const tutus = [Infinity, Infinity];
    const yer = {};          // AF_YER ile en derin girişin yeri (hata ayıklama)
    const isle = (k, v, p) => { if (v > (ekipman[k] || 0)) { ekipman[k] = v; if (p) yer[k] = p.map(yuv); } };
    for (const { m, ad: pad, tutulan, yerel } of meshler) {
      if (!m.visible) continue;
      // 1) ekipmandan deriye
      for (const q of yerel) {
        V.set(q[0], q[1], q[2]).applyMatrix4(m.matrixWorld);
        avuc.forEach((a, i) => { const d = a.distanceTo(V); if (d < tutus[i]) tutus[i] = d; });
        const p = [V.x, V.y, V.z];
        if (!icerde(p)) continue;
        const v = enYakinKose(tumu, p);
        if (v < 0) continue;
        const b = BOLGE[v];
        if ((tutulan || b === "el") && avuc.some(a => a.distanceTo(V) < 0.07)) continue;   // kavrama
        if (tutulan && b === "el") continue;
        const der = yuzeyUzak(p, v);
        if (der > 0.004) isle(`${pad}>${b}`, der, p);
      }
      // 2) deriden ekipmana: köşeler parçanın içinde mi, en yakın uzaklık
      Mt.copy(m.matrixWorld).invert();
      for (let v = 0; v < N; v++) {
        V.set(deri[v * 3], deri[v * 3 + 1], deri[v * 3 + 2]).applyMatrix4(Mt);
        const d = parcaUzak(m, [V.x, V.y, V.z]);
        if (d > 0.25) continue;
        const b = BOLGE[v];
        const k = `${pad}>${b}`;
        if (!(k in yakin) || d < yakin[k]) yakin[k] = d;
        if (d < -0.004 && !(tutulan && b === "el")) {
          const kavrar = avuc.some(a => Math.hypot(a.x - deri[v * 3], a.y - deri[v * 3 + 1], a.z - deri[v * 3 + 2]) < 0.07);
          if (kavrar && (tutulan || b === "el")) continue;
          isle(k, -d, [deri[v * 3], deri[v * 3 + 1], deri[v * 3 + 2]]);
        }
      }
    }
    // Ön kol ve el gövdeye, boyna, başa ya da bacağa giriyor mu (kolsuz derinin içinde kalan köşeler)
    const ara = izgaraKur(v => ARA.has(BOLGE[v]));
    const kendi = {};
    for (let v = 0; v < N; v++) {
      if (BOLGE[v] !== "onkol" && BOLGE[v] !== "el") continue;
      const p = [deri[v * 3], deri[v * 3 + 1], deri[v * 3 + 2]];
      if (!icerde(p, araSutun)) continue;
      const w = enYakinKose(ara, p, 4);
      if (w < 0) continue;
      const der = yuzeyUzak(p, w);
      if (der < 0.006) continue;
      const k = `${BOLGE[v]}>${BOLGE[w]}`;
      kendi[k] = Math.max(kendi[k] || 0, der);
    }
    let zemin = Infinity, cene = Infinity;
    for (let v = 0; v < N; v++) {
      zemin = Math.min(zemin, deri[v * 3 + 1]);
      if (BOLGE[v] === "bas") cene = Math.min(cene, deri[v * 3 + 1]);
    }
    const yu = o => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, yuv(v)]));
    kareler.push({ u: yuv(u), ekipman: yu(ekipman), yakin: yu(yakin), kendi: yu(kendi), tutus: tutus.map(yuv), zemin: yuv(zemin), cene: yuv(cene), ...(process.env.AF_YER ? { yer } : {}) });
  }
  sonuc[ad] = kareler;
}
process.stdout.write(JSON.stringify(sonuc));
