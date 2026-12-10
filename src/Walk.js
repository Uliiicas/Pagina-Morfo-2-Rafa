// Recorrido a pie, como Street View: arrastrar para mirar, clic en el piso para caminar hasta ahí,
// teclado (WASD / flechas) para caminar libremente. Mantiene la altura de ojos sobre rampas,
// escalones y pasarelas, y no atraviesa paredes ni el agua.
import * as THREE from 'three';

const DEG = Math.PI / 180;
const UP = new THREE.Vector3(0, 1, 0), DOWN = new THREE.Vector3(0, -1, 0);
const tmp = new THREE.Vector3(), tmp2 = new THREE.Vector3();

export class Walk {
  constructor(viewer, ui) {
    this.v = viewer; this.ui = ui;
    this.eye = 1.65;            // altura de ojos (m)
    this.step = 0.55;           // escalón máximo que se sube caminando
    this.radius = 0.35;         // "cuerpo" para chocar con paredes
    this.speed = 1.6;           // m/s caminando (×2,6 con Shift)
    this.pos = new THREE.Vector3();   // pies
    // orientación real (suavizada) y orientación objetivo (lo que pide el usuario)
    this._h = 0; this._p = 0; this._f = 72; this.hT = 0; this.pT = 0; this.fT = 72;
    this.vh = 0; this.vp = 0;        // inercia al soltar (grados/s)
    this.vel = new THREE.Vector2();  // velocidad de marcha suavizada (m/s)
    this.dragging = false;
    this.target = null;         // destino de un clic
    this.keys = new Set();
    this.enabled = false;
    this.vy = 0;
    this._cursor();
    this._events();
  }

  // escribir heading/pitch/fov desde afuera = salto inmediato (sin suavizado)
  get heading() { return this._h; } set heading(v) { this._h = this.hT = v; this.vh = 0; }
  get pitch() { return this._p; } set pitch(v) { this._p = this.pT = v; this.vp = 0; }
  get fov() { return this._f; } set fov(v) { this._f = this.fT = v; }

  // -------------------------------------------------------------------------------- cámara
  get dir() { const h = this._h * DEG; return tmp.set(Math.cos(h), 0, Math.sin(h)); }
  applyCamera() {
    const c = this.v.camera;
    c.position.set(this.pos.x, this.pos.y + this.eye, this.pos.z);
    c.rotation.set(this._p * DEG, -(this._h + 90) * DEG, 0, 'YXZ');
    if (Math.abs(c.fov - this._f) > 1e-3) { c.fov = this._f; c.updateProjectionMatrix(); }
  }

  place(x, z, heading, y) {
    const g = this.findGround(x, z, y);
    this.pos.set(x, g ?? (y ?? 0.4), z);
    if (heading !== undefined) this.heading = heading;
    this.pitch = 0; this.target = null; this.vy = 0;
  }

  // piso bajo (x,z): primera superficie pisable desde 'fromY' (o desde arriba de todo) hacia abajo
  findGround(x, z, fromY, maxDrop = 60) {
    const top = fromY !== undefined ? fromY + this.step : 120;
    const h = this.v.hit(tmp2.set(x, top, z), DOWN, fromY !== undefined ? maxDrop + this.step : 400);
    if (!h) return null;
    if (h.object.userData.water) return null;
    return h.point.y;
  }

  // -------------------------------------------------------------------------------- cursor (disco tipo Street View)
  _cursor() {
    const g = new THREE.Group();
    const ring = new THREE.Mesh(new THREE.RingGeometry(0.55, 0.68, 48), new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.95, depthWrite: false }));
    const disc = new THREE.Mesh(new THREE.CircleGeometry(0.55, 48), new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.22, depthWrite: false }));
    [ring, disc].forEach((m) => { m.renderOrder = 10; g.add(m); });
    g.visible = false;
    this.cursor = g;
    this.v.scene.add(g);
    this.bad = new THREE.Mesh(new THREE.RingGeometry(0.4, 0.5, 32), new THREE.MeshBasicMaterial({ color: 0xff7766, transparent: true, opacity: 0.8, depthWrite: false }));
    this.bad.visible = false; this.bad.renderOrder = 10; this.v.scene.add(this.bad);
  }

  _placeCursor(h) {
    this.cursor.visible = false; this.bad.visible = false;
    if (!h || !this.enabled) return;
    const n = h.face ? h.face.normal.clone().transformDirection(h.object.matrixWorld) : UP.clone();
    if (n.dot(tmp.copy(this.v.camera.position).sub(h.point)) < 0) n.negate();
    const walk = !h.object.userData.water && n.y > 0.55;
    const d = h.point.distanceTo(this.v.camera.position);
    const s = THREE.MathUtils.clamp(d / 9, 0.55, 6);
    const obj = walk ? this.cursor : this.bad;
    obj.visible = true; obj.position.copy(h.point).addScaledVector(n, 0.03);
    obj.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), n); obj.scale.setScalar(s);
    this.hoverWalkable = walk;
  }

  // -------------------------------------------------------------------------------- eventos
  _events() {
    const el = this.v.renderer.domElement;
    const pointers = new Map(); let drag = null; let pinch = null;
    const ndc = (e) => { const r = el.getBoundingClientRect(); return new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1); };
    el.addEventListener('pointerdown', (e) => {
      if (!this.enabled) return;
      el.setPointerCapture(e.pointerId);
      pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (pointers.size === 1) { drag = { x: e.clientX, y: e.clientY, h: this.hT, p: this.pT, moved: 0, t: performance.now(), btn: e.button, hist: [] }; this.vh = this.vp = 0; }
      else if (pointers.size === 2) { const [a, b] = [...pointers.values()]; pinch = { d: Math.hypot(a.x - b.x, a.y - b.y), fov: this.fT }; drag = null; this.dragging = false; }
    });
    el.addEventListener('pointermove', (e) => {
      if (!this.enabled) return;
      if (pointers.has(e.pointerId)) pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (pinch && pointers.size === 2) {
        const [a, b] = [...pointers.values()]; const d = Math.hypot(a.x - b.x, a.y - b.y);
        this.setFov(pinch.fov * pinch.d / Math.max(d, 1)); return;
      }
      if (drag) {
        const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
        drag.moved = Math.max(drag.moved, Math.hypot(dx, dy));
        if (drag.moved > 4) {
          // "agarrar el paisaje": el punto bajo el dedo acompaña al puntero (como Street View)
          const k = this._f / el.clientHeight;
          this.hT = drag.h - dx * k;
          this.pT = THREE.MathUtils.clamp(drag.p + dy * k, -85, 85);
          this.dragging = true;
          const now = performance.now(); drag.hist.push([now, this.hT, this.pT]);
          while (drag.hist.length > 2 && now - drag.hist[0][0] > 90) drag.hist.shift();
          el.classList.add('grabbing'); this.cursor.visible = false; this.bad.visible = false;
          this.target = null;
          return;
        }
      }
      if (e.pointerType === 'mouse') this._placeCursor(this.v.hitScreen(ndc(e)));
    });
    const end = (e) => {
      if (!pointers.has(e.pointerId)) return;
      pointers.delete(e.pointerId);
      el.classList.remove('grabbing');
      if (pointers.size < 2) pinch = null;
      if (drag && drag.moved <= 4 && pointers.size === 0 && e.type === 'pointerup' && drag.btn === 0) this.clickTo(ndc(e));
      // inercia: velocidad de los últimos ~90 ms del arrastre
      if (drag && drag.hist.length > 1 && pointers.size === 0) {
        const a = drag.hist[0], b = drag.hist[drag.hist.length - 1]; const dt = (b[0] - a[0]) / 1000;
        if (dt > 0.008 && performance.now() - b[0] < 60) { this.vh = THREE.MathUtils.clamp((b[1] - a[1]) / dt, -400, 400); this.vp = THREE.MathUtils.clamp((b[2] - a[2]) / dt, -300, 300); }
      }
      if (pointers.size === 0) this.dragging = false;
      if (pointers.size === 0) drag = null;
    };
    el.addEventListener('pointerup', end); el.addEventListener('pointercancel', end);
    el.addEventListener('pointerleave', () => { this.cursor.visible = false; this.bad.visible = false; });
    el.addEventListener('wheel', (e) => { if (!this.enabled) return; e.preventDefault(); this.setFov(this.fT * Math.exp(e.deltaY * 0.0012)); }, { passive: false });
    el.addEventListener('dblclick', (e) => { if (!this.enabled) return; e.preventDefault(); });
    addEventListener('keydown', (e) => {
      if (!this.enabled || e.target.closest('input,textarea,select')) return;
      const k = e.key.toLowerCase();
      if (['w', 'a', 's', 'd', 'arrowup', 'arrowdown', 'arrowleft', 'arrowright', 'shift', 'q', 'e'].includes(k)) { this.keys.add(k); this.target = null; if (k.startsWith('arrow')) e.preventDefault(); }
    });
    addEventListener('keyup', (e) => this.keys.delete(e.key.toLowerCase()));
    addEventListener('blur', () => this.keys.clear());
  }

  setFov(f) { this.fT = THREE.MathUtils.clamp(f, 20, 95); }

  clickTo(p) {
    const h = this.v.hitScreen(p);
    if (!h) return;
    let n = h.face ? h.face.normal.clone().transformDirection(h.object.matrixWorld) : UP.clone();
    if (n.dot(tmp.copy(this.v.camera.position).sub(h.point)) < 0) n.negate();
    if (h.object.userData.water) { this.ui?.toast('No se puede caminar sobre el agua'); return; }
    let dest = h.point.clone();
    // un toque cerca del horizonte no debe lanzarte a cientos de metros: máximo 120 m por toque
    const dd = Math.hypot(dest.x - this.pos.x, dest.z - this.pos.z);
    if (dd > 120) {
      const k = 120 / dd; const x = this.pos.x + (dest.x - this.pos.x) * k, z = this.pos.z + (dest.z - this.pos.z) * k;
      const g = this.findGround(x, z, this.pos.y + 3, 30); if (g === null) { this.ui?.toast('Acercate un poco más o usá el plano'); return; }
      dest.set(x, g, z); n = UP.clone();
    }
    if (n.y < 0.55) {
      // clic en una pared o una cubierta: caminar hasta su pie, del lado de la cámara
      const back = tmp.copy(this.v.camera.position).sub(h.point).setY(0).normalize();
      dest.addScaledVector(back, 0.9);
      const g = this.findGround(dest.x, dest.z, Math.min(dest.y, this.pos.y + 3));
      if (g === null) return;
      dest.y = g;
    }
    this.goTo(dest);
  }

  goTo(dest) { this.target = dest.clone(); }

  // -------------------------------------------------------------------------------- simulación
  // mueve horizontalmente con colisión contra paredes; deslizamiento a lo largo de la pared
  _move(dx, dz) {
    const len = Math.hypot(dx, dz); if (len < 1e-5) return 0;
    const d = tmp.set(dx / len, 0, dz / len);
    let moved = len;
    for (const hgt of [this.step + 0.05, 1.1, 1.75]) {
      const o = tmp2.set(this.pos.x, this.pos.y + hgt, this.pos.z);
      const h = this.v.hit(o, d, len + this.radius, true);
      if (h) {
        const n = h.face ? h.face.normal.clone().transformDirection(h.object.matrixWorld) : d.clone().negate();
        if (Math.abs(n.y) < 0.6 || h.object.userData.water) {
          moved = Math.min(moved, Math.max(0, h.distance - this.radius));
          if (moved < len * 0.5 && !this._sliding) {
            // deslizar
            n.y = 0; n.normalize(); if (n.dot(d) > 0) n.negate();
            const along = new THREE.Vector3(dx, 0, dz).addScaledVector(n, -n.dot(new THREE.Vector3(dx, 0, dz)));
            this._sliding = true; const m = this._move(along.x * 0.9, along.z * 0.9); this._sliding = false;
            return m;
          }
        }
      }
    }
    const nx = this.pos.x + d.x * moved, nz = this.pos.z + d.z * moved;
    const g = this.findGround(nx, nz, this.pos.y, 40);
    if (g === null) return 0;                         // agua o vacío: no avanzar
    if (g > this.pos.y + this.step) return 0;          // escalón demasiado alto
    this.pos.x = nx; this.pos.z = nz;
    if (g < this.pos.y - 0.02) { this._fallTo = g; } else { this.pos.y = g; this._fallTo = null; }
    return moved;
  }

  update(dt) {
    if (!this.enabled) return;
    const K = this.keys;
    // giro con flechas laterales
    const turn = (K.has('arrowleft') || K.has('q') ? -1 : 0) + (K.has('arrowright') || K.has('e') ? 1 : 0);
    this.hT += turn * 80 * dt;
    const fwd = (K.has('w') || K.has('arrowup') ? 1 : 0) - (K.has('s') || K.has('arrowdown') ? 1 : 0);
    const side = (K.has('d') ? 1 : 0) - (K.has('a') ? 1 : 0);
    const run = K.has('shift') ? 2.6 : 1;
    // marcha con aceleración y frenado suaves
    let want = new THREE.Vector2();
    if (fwd || side) {
      const h = this._h * DEG;
      want.set(Math.cos(h) * fwd - Math.sin(h) * side, Math.sin(h) * fwd + Math.cos(h) * side).normalize().multiplyScalar(this.speed * run);
    }
    this.vel.lerp(want, 1 - Math.exp(-dt * 9));
    if (this.vel.lengthSq() > 1e-4) {
      const m = this._move(this.vel.x * dt, this.vel.y * dt);
      if (m === 0 && !(fwd || side)) this.vel.set(0, 0);
    } else if (this.target) {
      const dx = this.target.x - this.pos.x, dz = this.target.z - this.pos.z; const dist = Math.hypot(dx, dz);
      if (dist < 0.08) { this.target = null; }
      else {
        // al estilo Street View: desplazamiento rápido y suave, más veloz en distancias largas
        const sp = Math.max(4, Math.min(dist * 3.2, 60)) * dt;
        const st = Math.min(sp, dist);
        const m = this._move(dx / dist * st, dz / dist * st);
        if (m < st * 0.2) {
          // obstáculo: intentar teletransporte suave si hay piso en el destino
          if (dist < 400) { const g = this.findGround(this.target.x, this.target.z, this.target.y + 0.3, 2); if (g !== null) { this.pos.set(this.target.x, g, this.target.z); } }
          this.target = null;
        }
      }
    }
    // gravedad suave hacia el piso (bajar escalones / rampas)
    if (this._fallTo !== null && this._fallTo !== undefined) {
      this.vy += 9.8 * dt; const ny = this.pos.y - Math.max(this.vy * dt, 2.5 * dt);
      if (ny <= this._fallTo) { this.pos.y = this._fallTo; this._fallTo = null; this.vy = 0; } else this.pos.y = ny;
    } else this.vy = 0;
    // inercia del giro y suavizado de la orientación
    if (!this.dragging && (Math.abs(this.vh) > 0.5 || Math.abs(this.vp) > 0.5)) {
      this.hT += this.vh * dt; this.pT = THREE.MathUtils.clamp(this.pT + this.vp * dt, -85, 85);
      const decay = Math.exp(-dt * 4.5); this.vh *= decay; this.vp *= decay;
    }
    const k = 1 - Math.exp(-dt * (this.dragging ? 22 : 14));
    this._h += (this.hT - this._h) * k; this._p += (this.pT - this._p) * k;
    this._f += (this.fT - this._f) * (1 - Math.exp(-dt * 12));
    this.applyCamera();
  }
}
