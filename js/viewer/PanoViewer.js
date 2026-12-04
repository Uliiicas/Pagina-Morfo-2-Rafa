// Equirectangular panorama viewer (three.js). The camera position is fixed at the sphere centre;
// only orientation (heading / pitch) and field of view change, like Street View.
//
// Conventions (shared with the Blender render pipeline):
//   * image centre (u = 0.5)  = north (+Y in the project's world coordinates)
//   * heading in degrees, clockwise from north (east = 90)
//   * pitch in degrees, positive looking up
import * as THREE from 'three';

const DEG = Math.PI / 180;

export class PanoViewer {
  constructor(container, bus, opts = {}) {
    this.el = container; this.bus = bus;
    this.minFov = opts.minFov ?? 30; this.maxFov = opts.maxFov ?? 100; this.defaultFov = opts.fov ?? 75;
    this.heading = 0; this.pitch = 0; this.fov = this.defaultFov;
    this.velH = 0; this.velP = 0;
    this.dragging = false; this.interacting = false;
    this.anim = null;

    const quality = opts.quality || PanoViewer.detectQuality();
    this.quality = quality;
    this.renderer = new THREE.WebGLRenderer({ antialias: quality !== 'low', powerPreference: 'high-performance' });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, quality === 'high' ? 2 : 1.5));
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.el.appendChild(this.renderer.domElement);
    this.renderer.domElement.classList.add('pano-canvas');

    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(this.fov, 1, 0.1, 2000);
    const seg = quality === 'low' ? 48 : 96;
    this.layers = [0, 1].map((i) => {
      const g = new THREE.SphereGeometry(500, seg, seg / 2); g.scale(-1, 1, 1);
      const m = new THREE.MeshBasicMaterial({ transparent: true, opacity: i === 0 ? 1 : 0, depthWrite: false });
      const mesh = new THREE.Mesh(g, m); mesh.renderOrder = i; mesh.visible = i === 0;
      this.scene.add(mesh); return mesh;
    });
    this.front = 0; // index of the visible layer

    this._bindInput();
    this._resize();
    new ResizeObserver(() => this._resize()).observe(this.el);
    this._last = performance.now();
    this.renderer.setAnimationLoop((t) => this._tick(t));
  }

  static detectQuality() {
    const mem = navigator.deviceMemory || 4;
    const small = Math.min(screen.width, screen.height) < 600;
    if (mem <= 2) return 'low';
    if (small || mem <= 4) return 'medium';
    return 'high';
  }

  // ------------------------------------------------------------------ public API
  setTexture(tex) { // immediate swap (used for low->high resolution refinement)
    const m = this.layers[this.front].material;
    m.map = tex; m.needsUpdate = true;
  }

  /** Cross-fade to a new panorama. `travelHeading` = bearing of the movement (degrees) */
  transitionTo(tex, { travelHeading = null, duration = 1100 } = {}) {
    const from = this.layers[this.front];
    const toIdx = 1 - this.front; const to = this.layers[toIdx];
    to.material.map = tex; to.material.needsUpdate = true; to.material.opacity = 0; to.visible = true;
    to.renderOrder = 1; from.renderOrder = 0;
    const startFov = this.fov; const h0 = this.heading;
    let dh = 0;
    if (travelHeading !== null) { dh = ((travelHeading - h0 + 540) % 360) - 180; if (Math.abs(dh) > 100) dh = 0; }
    return new Promise((resolve) => {
      this.anim = {
        t0: performance.now(), duration,
        step: (k) => {
          const e = k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
          // look a little towards the travel direction and "walk" in with a zoom pulse
          this.heading = h0 + dh * Math.min(1, e * 1.4);
          this.fov = startFov - 16 * Math.sin(Math.PI * k);
          to.material.opacity = Math.min(1, Math.max(0, (k - 0.25) / 0.6));
        },
        done: () => {
          to.material.opacity = 1; from.visible = false; from.material.opacity = 0;
          this.front = toIdx; this.fov = startFov; this.anim = null; resolve();
        },
      };
    });
  }

  lookAt(heading, pitch = 0, fov = this.defaultFov, duration = 700) {
    const h0 = this.heading, p0 = this.pitch, f0 = this.fov;
    const dh = ((heading - h0 + 540) % 360) - 180;
    this.anim = {
      t0: performance.now(), duration,
      step: (k) => {
        const e = 1 - Math.pow(1 - k, 3);
        this.heading = h0 + dh * e; this.pitch = p0 + (pitch - p0) * e; this.fov = f0 + (fov - f0) * e;
      },
      done: () => { this.anim = null; },
    };
  }

  zoomBy(f) { this.fov = THREE.MathUtils.clamp(this.fov * f, this.minFov, this.maxFov); }

  // ------------------------------------------------------------------ input
  _bindInput() {
    const c = this.renderer.domElement;
    c.style.touchAction = 'none';
    const pointers = new Map();
    let lastX = 0, lastY = 0, lastT = 0, pinchD = 0, pinchFov = 0;
    const degPerPx = () => this.fov / this.el.clientHeight;

    c.addEventListener('pointerdown', (e) => {
      c.setPointerCapture(e.pointerId);
      pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      this.anim && this.anim.duration < 1000 && (this.anim = null);
      this.dragging = true; this.velH = this.velP = 0;
      lastX = e.clientX; lastY = e.clientY; lastT = performance.now();
      if (pointers.size === 2) {
        const [a, b] = [...pointers.values()];
        pinchD = Math.hypot(a.x - b.x, a.y - b.y); pinchFov = this.fov;
      }
      this.el.classList.add('grabbing');
    });
    c.addEventListener('pointermove', (e) => {
      if (!pointers.has(e.pointerId)) return;
      pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (pointers.size === 2) {
        const [a, b] = [...pointers.values()];
        const d = Math.hypot(a.x - b.x, a.y - b.y);
        if (pinchD > 0) this.fov = THREE.MathUtils.clamp(pinchFov * pinchD / d, this.minFov, this.maxFov);
        return;
      }
      if (this.anim && this.anim.duration >= 1000) return; // don't fight a transition
      const now = performance.now(); const dt = Math.max(1, now - lastT);
      const dx = e.clientX - lastX, dy = e.clientY - lastY;
      const k = degPerPx();
      this.heading -= dx * k; this.pitch += dy * k;
      this.velH = -dx * k / dt * 16; this.velP = dy * k / dt * 16;
      lastX = e.clientX; lastY = e.clientY; lastT = now;
    });
    const up = (e) => {
      pointers.delete(e.pointerId);
      if (pointers.size < 2) pinchD = 0;
      if (pointers.size === 0) { this.dragging = false; this.el.classList.remove('grabbing'); }
      if (performance.now() - lastT > 80) this.velH = this.velP = 0;
    };
    c.addEventListener('pointerup', up); c.addEventListener('pointercancel', up);
    c.addEventListener('wheel', (e) => {
      e.preventDefault();
      this.zoomBy(Math.exp(e.deltaY * 0.0012));
    }, { passive: false });
    window.addEventListener('keydown', (e) => {
      if (e.target.closest && e.target.closest('input,textarea')) return;
      const k = { ArrowLeft: [-5, 0], ArrowRight: [5, 0], ArrowUp: [0, 4], ArrowDown: [0, -4] }[e.key];
      if (k) { this.heading += k[0]; this.pitch += k[1]; e.preventDefault(); }
      if (e.key === '+' || e.key === '=') this.zoomBy(0.88);
      if (e.key === '-') this.zoomBy(1.13);
    });
  }

  _resize() {
    const w = this.el.clientWidth, h = this.el.clientHeight;
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h; this.camera.updateProjectionMatrix();
  }

  _tick(t) {
    const dt = Math.min(64, t - this._last); this._last = t;
    if (this.anim) {
      const k = Math.min(1, (t - this.anim.t0) / this.anim.duration);
      this.anim.step(k); if (k >= 1) this.anim.done();
    } else if (!this.dragging && (Math.abs(this.velH) > 0.001 || Math.abs(this.velP) > 0.001)) {
      this.heading += this.velH * dt / 16; this.pitch += this.velP * dt / 16;
      const f = Math.pow(0.92, dt / 16); this.velH *= f; this.velP *= f;
    }
    this.pitch = THREE.MathUtils.clamp(this.pitch, -85, 85);
    this.heading = ((this.heading % 360) + 360) % 360;
    const h = this.heading * DEG, p = this.pitch * DEG;
    this.camera.fov = this.fov; this.camera.updateProjectionMatrix();
    this.camera.lookAt(-Math.cos(p) * Math.cos(h), Math.sin(p), -Math.cos(p) * Math.sin(h));
    this.renderer.render(this.scene, this.camera);
    const key = `${this.heading.toFixed(1)}|${this.pitch.toFixed(1)}|${this.fov.toFixed(1)}`;
    if (key !== this._key) { this._key = key; this.bus.emit('view:change', { heading: this.heading, pitch: this.pitch, fov: this.fov }); }
  }
}
