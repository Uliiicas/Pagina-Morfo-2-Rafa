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
const NOISE = /* glsl */`
float tpHash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float tpNoise(vec2 p) {
  vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(tpHash(i), tpHash(i + vec2(1, 0)), f.x), mix(tpHash(i + vec2(0, 1)), tpHash(i + vec2(1, 1)), f.x), f.y);
}
`;
const TRI_FRAG_PARS = NOISE + /* glsl */`
varying vec3 vTpPos; uniform float tpMacro;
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
// variación de tono a gran escala (manchas de humedad, desgaste) para que no se vea uniforme
float tpM = tpNoise(vTpPos.xz / 9.0 + vTpPos.y / 13.0) * 0.6 + tpNoise(vTpPos.xz / 31.0 - vTpPos.y / 29.0) * 0.4;
diffuseColor.rgb *= tpC.rgb * tpTint * (1.0 + (tpM - 0.5) * tpMacro);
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
    tpMacro: { value: spec.macro ?? 0.25 },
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

export function makeWater(base, spec = {}) {
  const u = { wTime: { value: 0 }, wNor: { value: makeWaterNormals() } };
  const m = new THREE.MeshStandardMaterial({
    name: 'Agua (' + base.name + ')',
    color: spec.color ? new THREE.Color(spec.color) : base.color.clone().multiplyScalar(0.62),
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

// ---------------------------------------------------------------------------------------------
// 4) Suelo: el GLB usa el mismo material ("Hierba - Marrón") para el césped y para las calles.
//    Una máscara de calles, calculada desde el propio modelo visto desde arriba
//    (pipeline/ground_mask.py), decide dónde va asfalto y dónde césped. Proyección plana (más liviana).
export function makeGround(base, spec, { aniso = 8, root = '', suffix = '' } = {}) {
  const m = new THREE.MeshStandardMaterial({ name: base.name + ' · suelo', color: 0xffffff, roughness: 1, metalness: 0, side: THREE.DoubleSide });
  const T = (n, k, srgb) => loadTex(`${root}assets/tex/${n}_${k}${suffix}.webp`, srgb, aniso);
  const mask = texLoader.load(`${root}${spec.mask.url}`);
  mask.flipY = false; mask.colorSpace = THREE.NoColorSpace; mask.minFilter = THREE.LinearFilter; mask.generateMipmaps = false;
  const u = {
    gA: { value: T(spec.texture, 'diff', true) }, gAn: { value: T(spec.texture, 'nor') }, gAr: { value: T(spec.texture, 'rough') },
    gB: { value: T(spec.texture2, 'diff', true) }, gBn: { value: T(spec.texture2, 'nor') },
    gC: { value: T(spec.street, 'diff', true) }, gCn: { value: T(spec.street, 'nor') }, gCr: { value: T(spec.street, 'rough') },
    gS: { value: new THREE.Vector3(spec.scale ?? 2.5, spec.scale2 ?? 3, spec.streetScale ?? 4) },
    gTA: { value: new THREE.Color(spec.tint ?? '#ffffff') }, gTB: { value: new THREE.Color(spec.tint2 ?? '#ffffff') }, gTC: { value: new THREE.Color(spec.streetTint ?? '#ffffff') },
    gMask: { value: mask }, gMaskR: { value: new THREE.Vector4(...spec.mask.rect) },
  };
  m.userData.ground = u;
  m.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, u);
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\n' + TRI_VERT_PARS)
      .replace('#include <project_vertex>', TRI_VERT);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', '#include <common>\n' + NOISE + /* glsl */`
        varying vec3 vTpPos;
        uniform sampler2D gA, gAn, gAr, gB, gBn, gC, gCn, gCr, gMask; uniform vec3 gS, gTA, gTB, gTC; uniform vec4 gMaskR;
        vec4 g2(sampler2D t, vec2 p) { return mix(texture2D(t, p), texture2D(t, p * 0.193 + 0.37), 0.3); }
        float gStreet, gMix; vec2 gP;`)
      .replace('#include <normal_fragment_begin>', FACE_FIX + /* glsl */`
        gP = vTpPos.xz;
        gStreet = texture2D(gMask, (gP - gMaskR.xy) / gMaskR.zw).r;
        float gn = tpNoise(gP / 17.0) * 0.65 + tpNoise(gP / 5.0) * 0.35;
        gMix = smoothstep(0.42, 0.72, gn);`)
      .replace('#include <map_fragment>', '')
      .replace('#include <roughnessmap_fragment>', '')
      .replace('#include <normal_fragment_maps>', /* glsl */`
        {
          vec3 na = mix(texture2D(gAn, gP / gS.x).xyz, texture2D(gBn, gP / gS.y).xyz, gMix) * 2.0 - 1.0;
          vec3 nc = texture2D(gCn, gP / gS.z).xyz * 2.0 - 1.0;
          vec3 t = normalize(mix(na, nc, gStreet));
          vec3 nW = vec3(t.x, abs(t.z), t.y);
          if (dot(normal, (viewMatrix * vec4(0.0, 1.0, 0.0, 0.0)).xyz) > 0.5) normal = normalize((viewMatrix * vec4(nW, 0.0)).xyz);
        }`)
      .replace('#include <emissivemap_fragment>', /* glsl */`
        {
          vec3 ca = g2(gA, gP / gS.x).rgb * gTA, cb = g2(gB, gP / gS.y).rgb * gTB;
          vec3 cg = mix(ca, cb, gMix) * (0.85 + 0.3 * tpNoise(gP / 41.0));
          vec3 cs = g2(gC, gP / gS.z).rgb * gTC * (0.9 + 0.2 * tpNoise(gP / 23.0));
          diffuseColor.rgb *= mix(cg, cs, gStreet);
        }
        float roughnessFactor = mix(texture2D(gAr, gP / gS.x).g, texture2D(gCr, gP / gS.z).g, gStreet);
        #include <emissivemap_fragment>`);
  };
  m.customProgramCacheKey = () => 'ground';
  m.userData.ffPatched = true;
  return m;
}

// ---------------------------------------------------------------------------------------------
// 5) Copas de los árboles: el GLB no les asigna material (se ven blancas). Follaje triplanar con un
//    color por árbol: verdes variados, lapachos rosados y amarillos y algún ceibo, como en los renders.
export function makeFoliage(base, spec, { aniso = 8, root = '', suffix = '' } = {}) {
  const m = new THREE.MeshStandardMaterial({ name: 'Follaje', color: 0xffffff, roughness: 0.85, metalness: 0, side: THREE.DoubleSide });
  const u = {
    fD: { value: loadTex(`${root}assets/tex/${spec.texture}_diff${suffix}.webp`, false, aniso) },
    fN: { value: loadTex(`${root}assets/tex/${spec.texture}_nor${suffix}.webp`, false, aniso) },
    fS: { value: spec.scale ?? 3 },
    fPal: { value: (spec.palette ?? ['#4f7a35', '#3d6a2f', '#6b8f3a', '#2f5a2a', '#e99cbd', '#f0c93a', '#c4563c']).map((c) => new THREE.Color(c)) },
    fW: { value: new THREE.Vector4(...(spec.weights ?? [0.8, 0.92, 0.97, 1.0])) },
  };
  m.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, u);
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\n' + TRI_VERT_PARS + '\nvarying float vFolH; attribute float aTrunk; varying float vTrunk;')
      .replace('#include <project_vertex>', TRI_VERT + /* glsl */`
        {
          #ifdef USE_INSTANCING
            vec3 ip = (modelMatrix * instanceMatrix * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
          #else
            vec3 ip = (modelMatrix * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
          #endif
          vFolH = fract(sin(dot(floor(ip.xz * 2.0), vec2(12.9898, 78.233))) * 43758.5453);
          vTrunk = aTrunk;
        }`);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', '#include <common>\n' + NOISE + /* glsl */`
        varying vec3 vTpPos; varying float vFolH; varying float vTrunk;
        uniform sampler2D fD, fN; uniform float fS; uniform vec3 fPal[7]; uniform vec4 fW;
        vec3 fW3; vec3 fGeoN;`)
      .replace('#include <normal_fragment_begin>', FACE_FIX + /* glsl */`
        fGeoN = normalize((vec4(normal, 0.0) * viewMatrix).xyz);
        { vec3 w = pow(abs(fGeoN), vec3(4.0)); fW3 = w / (w.x + w.y + w.z + 1e-5); }`)
      .replace('#include <map_fragment>', '')
      .replace('#include <normal_fragment_maps>', /* glsl */`
        {
          vec3 p = vTpPos / fS;
          vec3 tx = texture2D(fN, p.zy).xyz * 2.0 - 1.0, ty = texture2D(fN, p.xz).xyz * 2.0 - 1.0, tz = texture2D(fN, p.xy).xyz * 2.0 - 1.0;
          vec3 nW = fGeoN;
          tx = vec3(tx.xy + nW.zy, abs(tx.z) * nW.x); ty = vec3(ty.xy + nW.xz, abs(ty.z) * nW.y); tz = vec3(tz.xy + nW.xy, abs(tz.z) * nW.z);
          vec3 nP = normalize(tx.zyx * fW3.x + ty.xzy * fW3.y + tz.xyz * fW3.z);
          normal = normalize((viewMatrix * vec4(nP, 0.0)).xyz);
        }`)
      .replace('#include <emissivemap_fragment>', /* glsl */`
        {
          vec3 p = vTpPos / fS;
          float t = texture2D(fD, p.zy).r * fW3.x + texture2D(fD, p.xz).r * fW3.y + texture2D(fD, p.xy).r * fW3.z;
          float h = vFolH; vec3 c;
          if (h < fW.x) { float k = fract(h * 13.7); c = k < 0.25 ? fPal[0] : k < 0.5 ? fPal[1] : k < 0.75 ? fPal[2] : fPal[3]; }
          else if (h < fW.y) c = fPal[4]; else if (h < fW.z) c = fPal[5]; else c = fPal[6];
          // matas de hojas más claras y más oscuras, y sombra propia hacia abajo de la copa
          float clump = 0.8 + 0.4 * tpNoise(vTpPos.xz * 1.3 + vTpPos.y * 0.9);
          float ao = mix(0.45, 1.0, smoothstep(-0.8, 0.7, fGeoN.y));
          diffuseColor.rgb = c * (0.35 + 1.25 * t) * clump * ao;
          // tronco y ramas: corteza marrón
          float bark = 0.7 + 0.6 * texture2D(fD, vec2(atan(fGeoN.z, fGeoN.x) * 0.6, vTpPos.y * 0.15)).r;
          diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.105, 0.072, 0.048) * bark, step(0.5, vTrunk));
        }
        #include <emissivemap_fragment>`);
  };
  m.customProgramCacheKey = () => 'foliage';
  m.userData.ffPatched = true;
  return m;
}
