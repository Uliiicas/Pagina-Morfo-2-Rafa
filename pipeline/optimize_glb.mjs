// Optimiza BASE MORFO 2.glb para la web SIN alterar la geometría visible.
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { normals, weldPrimitive, simplifyPrimitive, getBounds, metalRough, dedup, instance, flatten, join, weld, prune, reorder, quantize, meshopt, simplify, textureCompress, resample } from '@gltf-transform/functions';
import { MeshoptEncoder, MeshoptSimplifier } from 'meshoptimizer';
import sharp from 'sharp';
const [,, inp, out, offX='0', offZ='0', simpErr='0.0005'] = process.argv;
await MeshoptEncoder.ready; await MeshoptSimplifier.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptEncoder });
const doc = await io.read(inp);
const root = doc.getRoot();
const tris = () => root.listMeshes().reduce((s,m)=>s+m.listPrimitives().reduce((a,p)=>a+(p.getIndices()?p.getIndices().getCount():p.getAttribute('POSITION').getCount())/3,0),0);
console.log('tris in', tris());
await doc.transform(metalRough());
// nombres únicos de material
const seen = {};
for (const m of root.listMaterials()) {
  let n = m.getName() || 'mat'; if (seen[n] !== undefined) { seen[n]++; n = `${n} #${seen[n]}`; m.setName(n); } else seen[n] = 1;
  const metal = /metal|silver|aluminum/i.test(n);
  m.setMetallicFactor(metal ? 0.9 : 0.0);
  if (!metal) m.setMetallicRoughnessTexture(null);
  if (!m.getRoughnessFactor() || m.getRoughnessFactor() < 0.05) m.setRoughnessFactor(/glass/i.test(n) ? 0.05 : 0.85);
  const a = m.getBaseColorFactor()[3];
  if (/translucent/i.test(n) || a < 0.99) { m.setAlphaMode('BLEND'); } else m.setAlphaMode('OPAQUE');
}
// centrar: desplazar raíz
for (const sc of root.listScenes()) for (const n of sc.listChildren()) { const t = n.getTranslation(); n.setTranslation([t[0]+(+offX), t[1], t[2]+(+offZ)]); }
// UV sólo donde hay textura
for (const mesh of root.listMeshes()) for (const prim of mesh.listPrimitives()) {
  const m = prim.getMaterial();
  const hasTex = m && (m.getBaseColorTexture() || m.getNormalTexture() || m.getOcclusionTexture() || m.getMetallicRoughnessTexture() || m.getEmissiveTexture());
  if (!hasTex && prim.getAttribute('TEXCOORD_0')) prim.setAttribute('TEXCOORD_0', null);
}
await doc.transform(dedup(), instance({ min: 2 }), weld());
// mallas de escaneo (STL, caras sueltas con normal plana: esculturas de Fabriciano): se sueldan por posición,
// se simplifican con la misma tolerancia y se recalculan las normales
for (const mesh of root.listMeshes()) for (const prim of mesh.listPrimitives()) {
  const idx = prim.getIndices(); const n = idx ? idx.getCount() / 3 : prim.getAttribute('POSITION').getCount() / 3;
  if (n < 40000) continue;
  const pos = prim.getAttribute('POSITION');
  if (pos.getCount() < n * 2) continue;            // ya está soldada: no es un escaneo
  prim.setAttribute('NORMAL', null); prim.setAttribute('TEXCOORD_0', null);
  weldPrimitive(prim, {});
  const mn = pos.getMin([]), mx = pos.getMax([]);
  const P = prim.getAttribute('POSITION'); const a = P.getMin([]), b = P.getMax([]);
  const diag = Math.hypot(b[0]-a[0], b[1]-a[1], b[2]-a[2]);
  simplifyPrimitive(prim, { simplifier: MeshoptSimplifier, ratio: 0, error: (+simpErr) / diag, lockBorder: false });
  prim.setAttribute('NORMAL', null);
  console.log('escaneo simplificado', n, '->', prim.getIndices().getCount() / 3);
}
await doc.transform(normals({ overwrite: false }));
// simplificación con tolerancia ABSOLUTA (simpErr metros): sólo quita vértices que no cambian la forma visible
if (+simpErr > 0) for (const mesh of root.listMeshes()) for (const prim of mesh.listPrimitives()) {
  const idx = prim.getIndices(); const n = idx ? idx.getCount() / 3 : 0; if (n < +(process.env.MINTRIS || 3000)) continue;
  const pos = prim.getAttribute('POSITION'); const mn = pos.getMin([]), mx = pos.getMax([]);
  const diag = Math.hypot(mx[0]-mn[0], mx[1]-mn[1], mx[2]-mn[2]); if (!diag) continue;
  simplifyPrimitive(prim, { simplifier: MeshoptSimplifier, ratio: 0, error: (+simpErr) / diag, lockBorder: true });
}
console.log('tris after simplify', tris());
await doc.transform(
  flatten(), join({ keepNamed: false }), weld(), prune(), resample(),
  reorder({ encoder: MeshoptEncoder }),
  quantize({ quantizePosition: 16, quantizeNormal: 10, quantizeTexcoord: 14 }),
  textureCompress({ encoder: sharp, targetFormat: 'webp', resize: [+(process.env.TEX || 2048), +(process.env.TEX || 2048)], quality: 88 }),
  meshopt({ encoder: MeshoptEncoder, level: process.env.LEVEL || 'high' }),
);
console.log('tris out', tris(), 'meshes', root.listMeshes().length, 'nodes', root.listNodes().length, 'mats', root.listMaterials().map(m=>m.getName()).join(' | '));
await io.write(out, doc);
