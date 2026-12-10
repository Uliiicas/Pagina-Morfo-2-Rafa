// Plano: vista cenital del propio modelo (se genera al cargar, así coincide exactamente con el GLB),
// con norte arriba, posición actual, cono de visión, lugares y clic para ir.
import * as THREE from 'three';

export class Minimap {
  constructor(root, viewer, cfg, { onGo, onPlace }) {
    this.root = root; this.v = viewer; this.cfg = cfg; this.onGo = onGo; this.onPlace = onPlace;
    this.vp = root.querySelector('.map-viewport');
    this.canvas = document.createElement('canvas'); this.canvas.className = 'map-img';
    this.overlay = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); this.overlay.classList.add('map-svg');
    this.stage = document.createElement('div'); this.stage.className = 'map-stage';
    this.stage.append(this.canvas, this.overlay); this.vp.append(this.stage);
    this.zoom = 1; this.tx = 0; this.ty = 0;
    this._events();
  }

  // Planimetría de la lámina, alineada con el GLB (afín calculada con los espejos de agua).
  async build() {
    const A = this.cfg.affine;
    this.A = A;
    const det = A.px[0] * A.py[1] - A.px[1] * A.py[0];
    this.Ai = { det };
    const img = new Image(); img.decoding = 'async'; img.src = this.cfg.image; img.className = 'map-img';
    await img.decode().catch(() => new Promise((r) => { img.onload = r; img.onerror = r; }));
    this.canvas.replaceWith(img); this.canvas = img;
    const w = this.cfg.width, h = this.cfg.height;
    this.W = w; this.H = h;
    img.style.width = w + 'px'; img.style.height = h + 'px';
    this.overlay.setAttribute('viewBox', `0 0 ${w} ${h}`); this.overlay.setAttribute('width', w); this.overlay.setAttribute('height', h);
    this._drawPlaces();
    this.fit();
  }

  w2p(x, z) { const A = this.A; return [A.px[0] * x + A.px[1] * z + A.px[2], A.py[0] * x + A.py[1] * z + A.py[2]]; }
  p2w(u, v) {
    const A = this.A; const du = u - A.px[2], dv = v - A.py[2]; const d = this.Ai.det;
    return [(A.py[1] * du - A.px[1] * dv) / d, (-A.py[0] * du + A.px[0] * dv) / d];
  }

  _drawPlaces() {
    const ns = 'http://www.w3.org/2000/svg';
    this.overlay.innerHTML = '';
    const gp = document.createElementNS(ns, 'g'); gp.classList.add('map-places');
    for (const p of this.cfg.places) {
      const [u, v] = this.w2p(p.x, p.z);
      const g = document.createElementNS(ns, 'g'); g.classList.add('map-pt'); g.setAttribute('transform', `translate(${u},${v})`);
      g.innerHTML = `<circle r="10" class="pt-halo"/><circle r="6.5" class="pt-dot"/><title>${p.name}</title>`;
      g.addEventListener('click', (e) => { e.stopPropagation(); this.onPlace(p); });
      gp.append(g);
    }
    this.overlay.append(gp);
    const me = this.me = document.createElementNS(ns, 'g'); me.classList.add('map-me');
    me.innerHTML = '<path class="me-cone" d=""/><circle r="18" class="me-halo"/><circle r="11" class="me-dot"/>';
    this.overlay.append(me);
  }

  // posición y orientación (heading geográfico, 0 = norte = arriba en el plano)
  update(pos, heading, fov) {
    if (!this.me) return;
    const [u, v] = this.w2p(pos.x, pos.z);
    const s = 1 / this.zoom;
    this.me.setAttribute('transform', `translate(${u},${v}) scale(${s * 0.55})`);
    const cone = this.me.querySelector('.me-cone');
    const half = Math.min(fov ?? 70, 120) / 2 * Math.PI / 180; const L = 110;
    const hr = heading * Math.PI / 180; const A = this.A;
    const du = A.px[0] * Math.cos(hr) + A.px[1] * Math.sin(hr), dv = A.py[0] * Math.cos(hr) + A.py[1] * Math.sin(hr);
    const a = Math.atan2(du, -dv);
    const p1 = [Math.sin(a - half) * L, -Math.cos(a - half) * L], p2 = [Math.sin(a + half) * L, -Math.cos(a + half) * L];
    cone.setAttribute('d', `M0 0 L${p1[0].toFixed(1)} ${p1[1].toFixed(1)} A${L} ${L} 0 0 1 ${p2[0].toFixed(1)} ${p2[1].toFixed(1)} Z`);
    if (this.follow) this.center(u, v);
  }

  _apply(anim) {
    this.stage.classList.toggle('animate', !!anim);
    this.stage.style.transform = `translate(${this.tx}px,${this.ty}px) scale(${this.zoom})`;
    this.overlay.style.setProperty('--inv', 1 / this.zoom);
  }
  fit() {
    const r = this.vp.getBoundingClientRect(); if (!r.width) return;
    // encuadre: el parque (todos los lugares) con margen
    let u0 = 1e9, v0 = 1e9, u1 = -1e9, v1 = -1e9;
    for (const p of this.cfg.places) { const [u, v] = this.w2p(p.x, p.z); u0 = Math.min(u0, u); u1 = Math.max(u1, u); v0 = Math.min(v0, v); v1 = Math.max(v1, v); }
    const m = 120; u0 -= m; v0 -= m; u1 += m; v1 += m;
    this.zoom = Math.min(r.width / (u1 - u0), r.height / (v1 - v0));
    this.tx = r.width / 2 - (u0 + u1) / 2 * this.zoom; this.ty = r.height / 2 - (v0 + v1) / 2 * this.zoom; this._apply(true);
  }
  center(u, v) { const r = this.vp.getBoundingClientRect(); this.tx = r.width / 2 - u * this.zoom; this.ty = r.height / 2 - v * this.zoom; this._apply(false); }
  zoomBy(f, cx, cy) {
    const r = this.vp.getBoundingClientRect(); cx ??= r.width / 2; cy ??= r.height / 2;
    const nz = THREE.MathUtils.clamp(this.zoom * f, 0.05, 3);
    this.tx = cx - (cx - this.tx) * nz / this.zoom; this.ty = cy - (cy - this.ty) * nz / this.zoom; this.zoom = nz; this._apply(false);
  }

  _events() {
    let d = null; const ptrs = new Map(); let pinch = null;
    this.vp.addEventListener('pointerdown', (e) => {
      this.vp.setPointerCapture(e.pointerId); ptrs.set(e.pointerId, [e.clientX, e.clientY]);
      if (ptrs.size === 1) d = { x: e.clientX, y: e.clientY, tx: this.tx, ty: this.ty, moved: 0 };
      if (ptrs.size === 2) { const [a, b] = [...ptrs.values()]; pinch = { d: Math.hypot(a[0] - b[0], a[1] - b[1]), z: this.zoom }; d = null; }
    });
    this.vp.addEventListener('pointermove', (e) => {
      if (!ptrs.has(e.pointerId)) return; ptrs.set(e.pointerId, [e.clientX, e.clientY]);
      if (pinch && ptrs.size === 2) { const [a, b] = [...ptrs.values()]; const dd = Math.hypot(a[0] - b[0], a[1] - b[1]); this.zoomBy(pinch.z * dd / pinch.d / this.zoom); return; }
      if (!d) return; const dx = e.clientX - d.x, dy = e.clientY - d.y; d.moved = Math.max(d.moved, Math.hypot(dx, dy));
      if (d.moved > 3) { this.tx = d.tx + dx; this.ty = d.ty + dy; this._apply(false); this.follow = false; }
    });
    const up = (e) => {
      if (!ptrs.has(e.pointerId)) return; ptrs.delete(e.pointerId); if (ptrs.size < 2) pinch = null;
      if (d && d.moved <= 3 && e.type === 'pointerup' && !e.target.closest('.map-pt')) {
        const r = this.vp.getBoundingClientRect();
        const u = (e.clientX - r.left - this.tx) / this.zoom, v = (e.clientY - r.top - this.ty) / this.zoom;
        const [x, z] = this.p2w(u, v); this.onGo(x, z);
      }
      if (!ptrs.size) d = null;
    };
    this.vp.addEventListener('pointerup', up); this.vp.addEventListener('pointercancel', up);
    this.vp.addEventListener('wheel', (e) => { e.preventDefault(); const r = this.vp.getBoundingClientRect(); this.zoomBy(Math.exp(-e.deltaY * 0.0015), e.clientX - r.left, e.clientY - r.top); }, { passive: false });
  }
}
