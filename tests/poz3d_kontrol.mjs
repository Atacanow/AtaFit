// AtaFit 3B pozlarının fiziksel denetimi (node). tests/test_atafit.py çağırır.
// Modelin iskeletini GLB'den kurar, her hareketin her pozunu docs/poz3d.js ile uygular ve ölçüleri JSON olarak yazar.
// Kullanım: node tests/poz3d_kontrol.mjs [hareket anahtarı ...]
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";
import path from "node:path";

const kok = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const THREE = await import(pathToFileURL(path.join(kok, "docs/vendor/three-paket.js")).href);
const require = createRequire(import.meta.url);
const { cozucu } = require(path.join(kok, "docs/poz3d.js"));
const { pozAt } = await import(pathToFileURL(path.join(kok, "docs/hareket3d.js")).href);   // tarayıcıyla aynı ara değer

// GLB'nin JSON bölümünden kemik ağacını kur
function iskeletKur() {
  const b = readFileSync(path.join(kok, "docs/3d/insan.glb"));
  const uz = b.readUInt32LE(12);
  const j = JSON.parse(b.subarray(20, 20 + uz).toString("utf8"));
  const eklemler = new Set(j.skins[0].joints);
  const nesne = j.nodes.map((n, i) => {
    const o = eklemler.has(i) ? new THREE.Bone() : new THREE.Group();
    o.name = n.name || "";
    if (n.translation) o.position.fromArray(n.translation);
    if (n.rotation) o.quaternion.fromArray(n.rotation);
    if (n.scale) o.scale.fromArray(n.scale);
    return o;
  });
  j.nodes.forEach((n, i) => (n.children || []).forEach(c => nesne[i].add(nesne[c])));
  const sahne = new THREE.Group();
  j.scenes[j.scene || 0].nodes.forEach(i => sahne.add(nesne[i]));
  sahne.updateMatrixWorld(true);
  const kemikler = {};
  nesne.forEach(o => { if (o.isBone) kemikler[o.name] = o; });
  return kemikler;
}

const paket = JSON.parse(readFileSync(path.join(kok, "docs/veri/atafit.json"), "utf8"));
const POZ = process.env.AF_POZ ? JSON.parse(readFileSync(process.env.AF_POZ, "utf8"))
  : Object.fromEntries(Object.entries(paket.kurallar.form.hareketler).map(([k, v]) => [k, v.poz3d]));
const EVRELER = [0, 0.125, 0.25, 0.375, 0.5, 0.625, 0.75, 0.875, 1];   // her hareket bu evrelerde kurulur (0 başlangıç, 1 bitiş)
const istenen = process.argv.slice(2);
const kemikler = iskeletKur();
const c = cozucu(THREE, kemikler);
const yuvarla = v => Math.round(v * 1000) / 1000;
const xyz = v => [yuvarla(v.x), yuvarla(v.y), yuvarla(v.z)];

const sonuc = {};
for (const [anahtar, h] of Object.entries(POZ)) {
  if (istenen.length && !istenen.includes(anahtar)) continue;
  sonuc[anahtar] = [];
  for (const u of EVRELER) {
    const poz = pozAt(h, u);
    const n = c.uygula(poz, poz.kok || h.kok);
    const a = c.acilar();
    const o = { acilar: Object.fromEntries(Object.entries(a).map(([k, v]) => [k, Math.round(v)])),
                el_l: xyz(n.el_l), el_r: xyz(n.el_r), eller: xyz(n.eller), sirt: xyz(n.sirt),
                bilek_l: xyz(n.bilek_l), bilek_r: xyz(n.bilek_r), parmak_l: xyz(n.parmak_l), parmak_r: xyz(n.parmak_r),
                omuz_l: xyz(n.omuz_l), kalca_l: xyz(n.kalca_l), diz_l: xyz(n.diz_l), dirsek_l: xyz(n.dirsek_l),
                bas: xyz(n.bas), legen: xyz(n.legen), taban: n.taban.map(xyz), kavrama_l: xyz(n.kavrama_l),
                fark: Object.fromEntries(Object.entries(n.fark).map(([k, v]) => [k, yuvarla(v)])) };
    // En alçak vücut noktası (zeminin altına girmemeli)
    const t = n.taban;   // [topuk, parmak kökü, parmak ucu] sol, sonra sağ
    o.orta_ayak = yuvarla((t[0].z + t[2].z + t[3].z + t[5].z) / 4);
    o.topuk_z = yuvarla(Math.min(t[0].z, t[3].z));
    o.parmak_ucu_z = yuvarla(Math.max(t[2].z, t[5].z));
    o.taban_alt = yuvarla(Math.min(...t.map(p => p.y)));
    o.u = u;
    o.en_alt = yuvarla(Math.min(...Object.values(kemikler).filter(k => k.name !== "root").map(k => k.getWorldPosition(new THREE.Vector3()).y)));
    sonuc[anahtar].push(o);
  }
}
process.stdout.write(JSON.stringify({ uzunluk: Object.fromEntries(Object.entries(c.uzunluk).map(([k, v]) => [k, yuvarla(v)])),
                                      bilekYuk: yuvarla(c.bilekYuk), sonuc }));
