// Materiales: corrección de normales del modelo (SketchUp → glTF), materiales fotográficos
// triplanares (texturas del recorrido anterior) y agua.
import * as THREE from 'three';

// ---------------------------------------------------------------------------------------------
// 1) Normales invertidas. El modelo viene de SketchUp: muchas caras tienen el orden de vértices
//    al revés que su normal, y con doble cara se ven negras. Se orienta la normal hacia la cámara.
const FACE_FIX = /* glsl */`
#include <normal_fragment_begin>
if (dot(normal, normalize(vViewPosition)) < 0.0) normal = -normal;
nonPerturbedNormal = normal;
`;

export function patchFaceForward(material) {
  if (material.userData.ffPatched) return;
  material.userData.ffPatched = true;
  const prev = material.onBeforeCompile;
  material.onBeforeCompile = (shader, r) => {
    prev?.call(material, shader, r);
    shader.fragmentShader = shader.fragmentShader.replace('#include <normal_fragment_begin>', FACE_FIX);
  };
  const key = material.customProgramCacheKey?.bind(material);
  material.customProgramCacheKey = () => (key ? key() : '') + '|ff';
  material.needsUpdate = true;
}

// ---------------------------------------------------------------------------------------------
// 2) Material triplanar en coordenadas de mundo: no depende de las UV del modelo y mantiene la
//    escala real (metros) de cada textura. Incluye mezcla anti-repetición a dos escalas.
const texLoader = new THREE.TextureLoader();
const texCache = new Map();
function loadTex(url, srgb, aniso) {
  if (texCache.has(url)) return texCache.get(url);
  const t = texLoader.load(url);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  t.anisotropy = aniso;
  texCache.set(url, t);
  return t;
}

const TRI_VERT_PARS = /* glsl */`
varying vec3 vTpPos;
`;
const TRI_VERT = /* glsl */`
#include <project_vertex>
{
  vec4 tpW = vec4(transformed, 1.0);
  #ifdef USE_INSTANCING
    tpW = instanceMatrix * tpW;
  #endif
  vTpPos = (modelMatrix * tpW).xyz;
}
`;
const TRI_FRAG_PARS = /* glsl */`
varying vec3 vTpPos;
uniform sampler2D tpDiff; uniform sampler2D tpNor; uniform sampler2D tpRough;
uniform float tpScale; uniform vec3 tpTint; uniform float tpNormalStrength; uniform float tpRoughMul;
vec3 tpW3;
vec3 tpWeights(vec3 n) { vec3 w = pow(abs(n), vec3(6.0)); return w / (w.x + w.y + w.z + 1e-5); }
vec4 tpSample(sampler2D t, vec3 p, vec3 w) {
  return texture2D(t, p.zy) * w.x + texture2D(t, p.xz) * w.y + texture2D(t, p.xy) * w.z;
}
// muestreo a dos escalas para disimular la repetición a distancia
vec4 tpSample2(sampler2D t, vec3 p, vec3 w) {
  vec4 a = tpSample(t, p, w);
  vec4 b = tpSample(t, p * 0.193 + 0.37, w);
  return mix(a, b, 0.28);
}
`;
const TRI_SETUP = /* glsl */`
vec3 tpGeoN = normalize((vec4(normal, 0.0) * viewMatrix).xyz);
tpW3 = tpWeights(tpGeoN);
vec3 tpP = vTpPos / tpScale;
`;
const TRI_MAP = /* glsl */`
vec4 tpC = tpSample2(tpDiff, tpP, tpW3);
diffuseColor.rgb *= tpC.rgb * tpTint;
`;
const TRI_ROUGH = /* glsl */`
float roughnessFactor = clamp(roughness * tpRoughMul * tpSample(tpRough, tpP, tpW3).g, 0.04, 1.0);
`;
const TRI_NORMAL = /* glsl */`
#include <normal_fragment_maps>
{
  vec3 nW = tpGeoN;
  vec3 tx = texture2D(tpNor, tpP.zy).xyz * 2.0 - 1.0;
  vec3 ty = texture2D(tpNor, tpP.xz).xyz * 2.0 - 1.0;
  vec3 tz = texture2D(tpNor, tpP.xy).xyz * 2.0 - 1.0;
  tx.xy *= tpNormalStrength; ty.xy *= tpNormalStrength; tz.xy *= tpNormalStrength;
  // mezcla "whiteout" (Golus)
  tx = vec3(tx.xy + nW.zy, abs(tx.z) * nW.x);
  ty = vec3(ty.xy + nW.xz, abs(ty.z) * nW.y);
  tz = vec3(tz.xy + nW.xy, abs(tz.z) * nW.z);
  vec3 nP = normalize(tx.zyx * tpW3.x + ty.xzy * tpW3.y + tz.xyz * tpW3.z);
  normal = normalize((viewMatrix * vec4(nP, 0.0)).xyz);
}
`;

export function makeTriplanar(base, spec, { aniso = 8, root = '', suffix = '' } = {}) {
  const m = new THREE.MeshStandardMaterial({
    name: base.name + ' · ' + spec.texture,
    color: 0xffffff,
    roughness: spec.roughness ?? 1.0,
    metalness: 0,
    side: THREE.DoubleSide,
  });
  const u = {
    tpDiff: { value: loadTex(`${root}assets/tex/${spec.texture}_diff${suffix}.webp`, true, aniso) },
    tpNor: { value: loadTex(`${root}assets/tex/${spec.texture}_nor${suffix}.webp`, false, aniso) },
    tpRough: { value: loadTex(`${root}assets/tex/${spec.texture}_rough${suffix}.webp`, false, aniso) },
    tpScale: { value: spec.scale ?? 3 },
    tpTint: { value: new THREE.Color(spec.tint ?? '#ffffff') },
    tpNormalStrength: { value: spec.normal ?? 1.0 },
    tpRoughMul: { value: 1.0 },
  };
  m.userData.tp = u;
  m.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, u);
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\n' + TRI_VERT_PARS)
      .replace('#include <project_vertex>', TRI_VERT);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', '#include <common>\n' + TRI_FRAG_PARS)
      .replace('#include <normal_fragment_begin>', FACE_FIX + TRI_SETUP)
      .replace('#include <map_fragment>', '')
      .replace('#include <roughnessmap_fragment>', '')
      .replace('#include <normal_fragment_maps>', TRI_NORMAL)
      // el color se aplica después de conocer la normal geométrica
      .replace('#include <emissivemap_fragment>', TRI_MAP + TRI_ROUGH + '\n#include <emissivemap_fragment>');
  };
  m.customProgramCacheKey = () => 'triplanar';
  m.userData.ffPatched = true;
  return m;
}

// ---------------------------------------------------------------------------------------------
// 3) Agua: superficie reflejante con ondas animadas (normal procedural, sin texturas externas).
function makeWaterNormals(size = 256) {
  const data = new Uint8Array(size * size * 4);
  const h = new Float32Array(size * size);
  const waves = [];
  let seed = 7; const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  for (let i = 0; i < 28; i++) {
    const kx = Math.round((rnd() * 2 - 1) * 9), ky = Math.round((rnd() * 2 - 1) * 9);
    if (!kx && !ky) continue;
    waves.push([kx, ky, rnd() * Math.PI * 2, 1 / Math.hypot(kx, ky)]);
  }
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    let v = 0; for (const [kx, ky, ph, a] of waves) v += a * Math.sin((kx * x + ky * y) / size * Math.PI * 2 + ph);
    h[y * size + x] = v;
  }
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    const hx = h[y * size + ((x + 1) % size)] - h[y * size + ((x - 1 + size) % size)];
    const hy = h[((y + 1) % size) * size + x] - h[((y - 1 + size) % size) * size + x];
    const n = new THREE.Vector3(-hx * 1.6, -hy * 1.6, 1).normalize();
    const i = (y * size + x) * 4;
    data[i] = (n.x * 0.5 + 0.5) * 255; data[i + 1] = (n.y * 0.5 + 0.5) * 255; data[i + 2] = (n.z * 0.5 + 0.5) * 255; data[i + 3] = 255;
  }
  const t = new THREE.DataTexture(data, size, size, THREE.RGBAFormat);
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter;
  t.needsUpdate = true;
  return t;
}

export function makeWater(base) {
  const u = { wTime: { value: 0 }, wNor: { value: makeWaterNormals() } };
  const m = new THREE.MeshStandardMaterial({
    name: 'Agua (' + base.name + ')',
    color: base.color.clone().multiplyScalar(0.62),
    roughness: 0.035, metalness: 0.0, envMapIntensity: 1.15,
    side: THREE.DoubleSide,
  });
  m.userData.water = u;
  m.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, u);
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\n' + TRI_VERT_PARS)
      .replace('#include <project_vertex>', TRI_VERT);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vTpPos; uniform float wTime; uniform sampler2D wNor;')
      .replace('#include <normal_fragment_begin>', FACE_FIX)
      .replace('#include <normal_fragment_maps>', /* glsl */`
        vec2 wp = vTpPos.xz;
        vec3 n1 = texture2D(wNor, wp / 23.0 + vec2(wTime * 0.010, wTime * 0.006)).xyz * 2.0 - 1.0;
        vec3 n2 = texture2D(wNor, wp / 9.0 + vec2(-wTime * 0.013, wTime * 0.017)).xyz * 2.0 - 1.0;
        vec3 n3 = texture2D(wNor, wp / 61.0 + vec2(wTime * 0.004, -wTime * 0.003)).xyz * 2.0 - 1.0;
        vec3 nn = normalize(vec3((n1.xy + n2.xy * 0.6 + n3.xy * 0.8) * 0.22, 1.0));
        vec3 nWorld = normalize(vec3(nn.x, nn.z, nn.y));
        normal = normalize((viewMatrix * vec4(nWorld, 0.0)).xyz);
      `)
      // Fresnel: el agua refleja más el cielo en ángulos rasantes y deja ver su color al mirar hacia abajo
      .replace('#include <opaque_fragment>', /* glsl */`
        float fres = pow(1.0 - clamp(dot(normal, normalize(vViewPosition)), 0.0, 1.0), 4.0);
        outgoingLight = mix(outgoingLight, outgoingLight * 1.35 + vec3(0.02, 0.03, 0.035), fres);
        #include <opaque_fragment>`);
  };
  m.customProgramCacheKey = () => 'water';
  m.userData.ffPatched = true;
  return m;
}
