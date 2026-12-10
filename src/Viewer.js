// Escena 3D: carga BASE MORFO 2 (optimizado), cielo, sol con sombras, agua y materiales.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { Sky } from 'three/addons/objects/Sky.js';
import { computeBoundsTree, disposeBoundsTree, acceleratedRaycast } from 'three-mesh-bvh';
import { patchFaceForward, makeTriplanar, makeWater, makeGround, makeFoliage } from './materials.js';

THREE.BufferGeometry.prototype.computeBoundsTree = computeBoundsTree;
THREE.BufferGeometry.prototype.disposeBoundsTree = disposeBoundsTree;
THREE.Mesh.prototype.raycast = acceleratedRaycast;

const DEG = Math.PI / 180;

// tronco de cada árbol: vértices cerca del eje vertical y en la mitad de abajo (atributo aTrunk 0/1)
function markTrunk(o) {
  const g = o.geometry; if (g.attributes.aTrunk) return;
  // eje vertical del árbol en las coordenadas de la malla (la malla puede venir rotada o cuantizada)
  const M = new THREE.Matrix4(); if (o.isInstancedMesh) o.getMatrixAt(0, M); M.premultiply(o.matrixWorld);
  const up = new THREE.Vector3(0, 1, 0).applyMatrix3(new THREE.Matrix3().setFromMatrix4(M).invert()).normalize();
  const p = g.attributes.position, v = new THREE.Vector3();
  let lo = Infinity, hi = -Infinity; const c = new THREE.Vector3();
  for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i); const h = v.dot(up); lo = Math.min(lo, h); hi = Math.max(hi, h); c.add(v); }
  c.divideScalar(p.count);
  let rmax = 0; const rad = (q) => q.clone().sub(c).addScaledVector(up, -q.clone().sub(c).dot(up)).length();
  for (let i = 0; i < p.count; i++) rmax = Math.max(rmax, rad(v.fromBufferAttribute(p, i)));
  const a = new Float32Array(p.count);
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i); const y = (v.dot(up) - lo) / (hi - lo);
    a[i] = (y < 0.5 && rad(v) < rmax * 0.2) ? 1 : 0;
  }
  g.setAttribute('aTrunk', new THREE.BufferAttribute(a, 1));
}

export class Viewer {
  constructor(container, cfg) {
    this.cfg = cfg;
    this.container = container;
    const q = new URLSearchParams(location.search);
    const mobile = matchMedia('(pointer: coarse)').matches || Math.min(screen.width, screen.height) < 700;
    this.quality = q.get('q') || (mobile ? 'low' : 'high');

    // profundidad invertida: elimina el "parpadeo" (z-fighting) entre superficies cercanas a distancia.
    // Si el navegador no la soporta, se usa profundidad logarítmica.
    const opts = { antialias: true, powerPreference: 'high-performance', preserveDrawingBuffer: q.has('shot'), reversedDepthBuffer: true };
    let r = new THREE.WebGLRenderer(opts);
    if (!r.capabilities.reversedDepthBuffer) { r.forceContextLoss(); r.dispose(); r = new THREE.WebGLRenderer({ ...opts, reversedDepthBuffer: false, logarithmicDepthBuffer: true }); }
    this.renderer = r;
    this.depthMode = r.capabilities.reversedDepthBuffer ? 'reversed' : 'log';
    r.setPixelRatio(Math.min(devicePixelRatio, this.quality === 'low' ? 1.5 : 2));
    r.setSize(container.clientWidth, container.clientHeight);
    r.outputColorSpace = THREE.SRGBColorSpace;
    r.toneMapping = THREE.ACESFilmicToneMapping;
    r.toneMappingExposure = cfg.light?.exposure ?? 0.95;
    r.shadowMap.enabled = true;
    r.shadowMap.type = THREE.PCFShadowMap;
    r.shadowMap.autoUpdate = false;   // la sombra se recalcula sólo cuando cambia la zona (ver updateShadow)
    this.basePR = r.getPixelRatio(); this.pr = this.basePR; this.fixedPR = q.has('shot'); this._fpsT = 0; this._fpsN = 0;
    container.appendChild(r.domElement);
    r.domElement.addEventListener('webglcontextlost', (e) => { e.preventDefault(); this.onContextLost?.(); });
    r.domElement.className = 'gl';

    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(70, container.clientWidth / container.clientHeight, 0.15, 6000);
    this.camera.rotation.order = 'YXZ';
    this.timer = new THREE.Timer(); this.timer.connect?.(document);
    this.waterMats = [];
    this.walkables = [];     // mallas donde se puede pisar / chocar
    this.waterMeshes = new Set();
    this.onFrame = [];

    this._sky();
    this._lights();
    addEventListener('resize', () => this.resize());
  }

  resize() {
    const w = this.container.clientWidth, h = this.container.clientHeight;
    this.renderer.setSize(w, h);
    this.camera.aspect = w / h; this.camera.updateProjectionMatrix();
  }

  // ------------------------------------------------------------------------------------ cielo
  _sky() {
    const L = this.cfg.light || {};
    const sky = this.sky = new Sky();
    sky.scale.setScalar(4500);
    const u = sky.material.uniforms;
    u.turbidity.value = L.turbidity ?? 5.5; u.rayleigh.value = L.rayleigh ?? 1.5;
    u.mieCoefficient.value = 0.004; u.mieDirectionalG.value = 0.82;
    // azimut geográfico: 0 = norte (+X), 90 = este (+Z)
    const el = (L.sunElevation ?? 32) * DEG, az = (L.sunAzimuth ?? 305) * DEG;
    this.sunDir = new THREE.Vector3(Math.cos(el) * Math.cos(az), Math.sin(el), Math.cos(el) * Math.sin(az)).normalize();
    u.sunPosition.value.copy(this.sunDir);
    this.scene.add(sky);

    // entorno (reflejos y luz ambiente) generado a partir del mismo cielo
    const pm = new THREE.PMREMGenerator(this.renderer);
    const envScene = new THREE.Scene();
    const sky2 = new Sky(); sky2.scale.setScalar(1000);
    Object.keys(u).forEach((k) => { if (sky2.material.uniforms[k]) sky2.material.uniforms[k].value = u[k].value?.clone?.() ?? u[k].value; });
    envScene.add(sky2);
    // suelo del entorno: evita reflejos de cielo "por debajo" del horizonte
    const g = new THREE.Mesh(new THREE.CircleGeometry(900, 32).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0xa89e84 }));
    g.position.y = -5; envScene.add(g);
    this.scene.environment = pm.fromScene(envScene, 0.02).texture;
    this.scene.environmentIntensity = L.envIntensity ?? 0.75;
    const hz = new THREE.Color(L.fog ?? '#c9d6e0');
    this.scene.fog = new THREE.Fog(hz, 500, 3200);
  }

  _lights() {
    const L = this.cfg.light || {};
    const sun = this.sun = new THREE.DirectionalLight(L.sunColor ?? '#ffeedd', L.sunIntensity ?? 3.1);
    sun.castShadow = true;
    const size = this.quality === 'low' ? 2048 : 4096;
    sun.shadow.mapSize.set(size, size);
    sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.04;
    this.setShadowExtent(90);
    this.scene.add(sun, sun.target);
    this.hemi = new THREE.HemisphereLight(L.skyColor ?? '#cfe0ff', L.groundColor ?? '#6b604c', L.hemiIntensity ?? 0.55);
    this.scene.add(this.hemi);
  }

  setShadowExtent(half) {
    const c = this.sun.shadow.camera;
    c.left = -half; c.right = half; c.top = half; c.bottom = -half; c.near = 1; c.far = 1400;
    c.updateProjectionMatrix();
    this.shadowHalf = half; this.renderer.shadowMap.needsUpdate = true;
  }

  // la sombra sigue al punto de interés, encajada a la grilla de texels para que no "titile"
  updateShadow(focus) {
    const texel = (this.shadowHalf * 2) / this.sun.shadow.mapSize.x;
    const step = Math.max(texel, this.shadowHalf / 12);   // moverse unos metros no obliga a rehacer la sombra
    const f = new THREE.Vector3(Math.round(focus.x / step) * step, 0, Math.round(focus.z / step) * step);
    if (this._shF && this._shF.equals(f) && this._shH === this.shadowHalf) return;
    this._shF = f.clone(); this._shH = this.shadowHalf;
    this.sun.target.position.copy(f);
    this.sun.position.copy(f).addScaledVector(this.sunDir, 600);
    this.sun.target.updateMatrixWorld(); this.sun.updateMatrixWorld();
    this.renderer.shadowMap.needsUpdate = true;
  }

  // ------------------------------------------------------------------------------------ modelo
  async load(url, onProgress) {
    const res = await fetch(url);
    const total = +res.headers.get('content-length') || this.cfg.model?.bytes || 0;
    const reader = res.body.getReader(); const chunks = []; let got = 0;
    for (;;) {
      const { done, value } = await reader.read(); if (done) break;
      chunks.push(value); got += value.length; onProgress?.(total ? Math.min(got / total, 1) : 0, got);
    }
    const buf = new Uint8Array(got); let o = 0; for (const c of chunks) { buf.set(c, o); o += c.length; }
    const loader = new GLTFLoader(); loader.setMeshoptDecoder(MeshoptDecoder);
    const gltf = await loader.parseAsync(buf.buffer, '');
    this.model = gltf.scene;
    this.scene.add(this.model);
    this._prepare();
    return this.model;
  }

  _prepare() {
    const M = this.cfg.materials || {};
    const aniso = Math.min(this.renderer.capabilities.getMaxAnisotropy(), this.quality === 'low' ? 4 : 12);
    this.originals = new Map(); this.overrides = new Map();
    const box = new THREE.Box3();
    this.model.updateMatrixWorld(true);
    this.model.traverse((o) => {
      if (!o.isMesh) return;
      const mat = o.material; const name = mat.name || '';
      this.originals.set(o, mat);
      patchFaceForward(mat);
      if (mat.map) mat.map.anisotropy = aniso;
      // árboles: mallas instanciadas sin material en el GLB
      const tree = !name && o.isInstancedMesh;
      const key = tree ? '(árboles)' : name;
      const spec = M[key];
      if (tree) { o.userData.tree = true; markTrunk(o); }
      const opts = { aniso, suffix: this.quality === 'low' ? '_1k' : '' };
      if (spec?.water) {
        let w = this.overrides.get(key); if (!w) { w = makeWater(mat, spec); this.overrides.set(key, w); this.waterMats.push(w); }
        o.material = w; o.userData.water = true; this.waterMeshes.add(o);
      } else if (spec?.texture && this.quality !== 'flat') {
        let t = this.overrides.get(key);
        if (!t) {
          t = spec.kind === 'ground' ? makeGround(mat, spec, opts) : spec.kind === 'foliage' ? makeFoliage(mat, spec, opts) : makeTriplanar(mat, spec, opts);
          this.overrides.set(key, t);
        }
        o.userData.override = t; o.material = t;
      }
      if (spec?.color && !spec.texture) { mat.color.set(spec.color); if (mat.map && spec.dropMap) mat.map = null; }
      if (spec?.roughness !== undefined && !spec.texture) mat.roughness = spec.roughness;
      // superficies "de base" (césped, calles): ceden ante solados y bordes coplanares → sin parpadeo
      if (spec?.under) for (const m of [mat, o.material]) { m.polygonOffset = true; m.polygonOffsetFactor = 1.5; m.polygonOffsetUnits = 2; }
      if (spec?.over) for (const m of [mat, o.material]) { m.polygonOffset = true; m.polygonOffsetFactor = -1; m.polygonOffsetUnits = -2; }
      // sombras: todo recibe; proyectan los elementos con volumen
      o.receiveShadow = !o.userData.water;
      box.setFromObject(o);
      const sz = box.getSize(new THREE.Vector3());
      o.castShadow = !o.userData.water && sz.y > 0.25;
      // las copas de los árboles no son pisables (antes algunos lugares quedaban encima de un árbol)
      if (!o.userData.water && !o.userData.tree) this.walkables.push(o);
      o.geometry.computeBoundsTree();
    });
    this.bounds = new THREE.Box3().setFromObject(this.model);

    // suelo neutro muy por fuera y por debajo del modelo: evita ver el "vacío" en huecos y bordes
    const gm = new THREE.MeshStandardMaterial({ color: this.cfg.groundColor ?? '#7d7a5c', roughness: 1 });
    const g = new THREE.Mesh(new THREE.CircleGeometry(5000, 48).rotateX(-Math.PI / 2), gm);
    g.position.y = this.cfg.groundY ?? -0.6; g.receiveShadow = true; g.name = 'suelo-exterior';
    this.scene.add(g);
  }

  setMaterialSet(useTour) {
    this.model.traverse((o) => {
      if (!o.isMesh || o.userData.water) return;
      o.material = (useTour && o.userData.override) ? o.userData.override : this.originals.get(o);
    });
  }

  // ------------------------------------------------------------------------------------ rayos
  raycaster = new THREE.Raycaster();
  hit(origin, dir, far = 1e4, includeWater = true) {
    const rc = this.raycaster; rc.set(origin, dir); rc.far = far; rc.firstHitOnly = true;
    const list = includeWater ? this._all ??= [...this.walkables, ...this.waterMeshes] : this.walkables;
    const h = rc.intersectObjects(list, false);
    return h[0] || null;
  }
  hitScreen(ndc, includeWater = true) {
    const rc = this.raycaster; rc.setFromCamera(ndc, this.camera); rc.far = 1e4; rc.firstHitOnly = true;
    const h = rc.intersectObjects(includeWater ? (this._all ??= [...this.walkables, ...this.waterMeshes]) : this.walkables, false);
    return h[0] || null;
  }
  // altura del piso bajo (x,z) buscando desde 'fromY' hacia abajo
  groundAt(x, z, fromY = 200, maxDrop = 400) {
    const h = this.hit(new THREE.Vector3(x, fromY, z), new THREE.Vector3(0, -1, 0), maxDrop);
    return h;
  }

  render() {
    this.timer.update();
    const dt = Math.min(this.timer.getDelta(), 0.1);
    const t = this.timer.getElapsed();
    for (const w of this.waterMats) w.userData.water.wTime.value = t;
    for (const f of this.onFrame) f(dt, t);
    this.renderer.render(this.scene, this.camera);
    // resolución adaptativa: si la placa no llega a ~45 fps, baja la resolución; si sobra, la sube
    this._fpsT += dt; this._fpsN++;
    if (this._fpsT > 1.5 && !this.fixedPR) {
      const fps = this._fpsN / this._fpsT; this._fpsT = 0; this._fpsN = 0;
      let pr = this.pr;
      if (fps < 42) pr = Math.max(0.6, pr - 0.15); else if (fps > 58 && pr < this.basePR) pr = Math.min(this.basePR, pr + 0.1);
      if (pr !== this.pr) { this.pr = pr; this.renderer.setPixelRatio(pr); this.resize(); }
    }
  }
}
