// kas_modeli.py için: iskeletin nötr duruştaki (dik gövde, sarkık kollar) kemik matrisleri, JSON olarak
import {readFileSync} from 'node:fs';
import {createRequire} from 'node:module';
const require=createRequire(import.meta.url);

const T=await import('../docs/vendor/three-paket.js');const {cozucu}=require('../docs/poz3d.js');
const b=readFileSync(new URL('../docs/3d/insan.glb',import.meta.url)),J=JSON.parse(b.subarray(20,20+b.readUInt32LE(12)));const js=new Set(J.skins[0].joints);
const N=J.nodes.map((n,i)=>{const o=js.has(i)?new T.Bone():new T.Group();o.name=n.name;n.translation&&o.position.fromArray(n.translation);n.rotation&&o.quaternion.fromArray(n.rotation);return o});
J.nodes.forEach((n,i)=>(n.children||[]).forEach(c=>N[i].add(N[c])));const s=new T.Group();J.scenes[0].nodes.forEach(i=>s.add(N[i]));s.updateMatrixWorld(true);
const k={};N.forEach(o=>{if(o.isBone)k[o.name]=o});const c=cozucu(T,k);c.uygula({kol:{tut:0}},null);s.updateMatrixWorld(true);
console.log(JSON.stringify(Object.fromEntries(Object.entries(k).map(([n,o])=>[n,o.matrixWorld.elements]))));
