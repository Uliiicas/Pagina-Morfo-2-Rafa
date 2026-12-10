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

  // Render cenital ortográfico. Norte (+X del modelo) hacia arriba, este (+Z) a la derecha.
  build() {
    const R = this.cfg.region; // {x0,x1,z0,z1} en metros
    const ppm = this.cfg.pxPerMeter ?? 2;
    const W = Math.round((R.z1 - R.z0) * ppm), H = Math.round((R.x1 - R.x0) * ppm);
    const cam = new THREE.OrthographicCamera(-(R.z1 - R.z0) / 2, (R.z1 - R.z0) / 2, (R.x1 - R.x0) / 2, -(R.x1 - R.x0) / 2, 1, 2000);
    cam.position.set((R.x0 + R.x1) / 2, 900, (R.z0 + R.z1) / 2);
    cam.up.set(1, 0, 0); cam.lookAt((R.x0 + R.x1) / 2, 0, (R.z0 + R.z1) / 2);
    const r = this.v.renderer;
    const max = Math.min(r.capabilities.maxTextureSize, 4096);
    const k = Math.min(1, max / Math.max(W, H));
    const w = Math.round(W * k), h = Math.round(H * k);
    // se dibuja en el lienzo principal (con el mismo tono y color que la vista) y se copia de inmediato
    const fog = this.v.scene.fog; this.v.scene.fog = null;
    const sky = this.v.sky.visible; this.v.sky.visible = false;
    const bg = this.v.scene.background; this.v.scene.background = new THREE.Color('#d9d4c4');
    const vis = (this.hide || []).map((o) => [o, o.visible]); vis.forEach(([o]) => { o.visible = false; });
    const sh = { ...this.v.sun.shadow.camera }; const half = this.v.shadowHalf;
    this.v.setShadowExtent(Math.max(R.x1 - R.x0, R.z1 - R.z0) / 2 + 20);
    this.v.updateShadow(new THREE.Vector3((R.x0 + R.x1) / 2, 0, (R.z0 + R.z1) / 2));
    const pr = r.getPixelRatio(); const size = r.getSize(new THREE.Vector2());
    r.setPixelRatio(1); r.setSize(w, h, false);
    r.render(this.v.scene, cam);
    this.canvas.width = w; this.canvas.height = h;
    this.canvas.getContext('2d').drawImage(r.domElement, 0, 0, w, h);
    r.setPixelRatio(pr); r.setSize(size.x, size.y, false);
    vis.forEach(([o, v]) => { o.visible = v; });
    this.v.scene.fog = fog; this.v.sky.visible = sky; this.v.scene.background = bg; this.v.setShadowExtent(half);
    this.W = w; this.H = h; this.ppm = ppm * k;
    this.overlay.setAttribute('viewBox', `0 0 ${w} ${h}`); this.overlay.setAttribute('width', w); this.overlay.setAttribute('height', h);
    this.canvas.style.width = w + 'px'; this.canvas.style.height = h + 'px';
    this._drawPlaces();
    this.fit();
  }

  w2p(x, z) { const R = this.cfg.region; return [(z - R.z0) * this.ppm, (R.x1 - x) * this.ppm]; }
  p2w(u, v) { const R = this.cfg.region; return [R.x1 - v / this.ppm, R.z0 + u / this.ppm]; }

  _drawPlaces() {
    const ns = 'http://www.w3.org/2000/svg';
    this.overlay.innerHTML = '';
    const gp = document.createElementNS(ns, 'g'); gp.classList.add('map-places');
    for (const p of this.cfg.places) {
      const [u, v] = this.w2p(p.x, p.z);
      const g = document.createElementNS(ns, 'g'); g.classList.add('map-pt'); g.setAttribute('transform', `translate(${u},${v})`);
      g.innerHTML = `<circle r="7" class="pt-halo"/><circle r="4.2" class="pt-dot"/><title>${p.name}</title>`;
      g.addEventListener('click', (e) => { e.stopPropagation(); this.onPlace(p); });
      gp.append(g);
    }
    this.overlay.append(gp);
    const me = this.me = document.createElementNS(ns, 'g'); me.classList.add('map-me');
    me.innerHTML = '<path class="me-cone" d="M0 0 L-26 -46 A53 53 0 0 1 26 -46 Z"/><circle r="8" class="me-halo"/><circle r="5.5" class="me-dot"/>';
    this.overlay.append(me);
  }

  // posición y orientación (heading geográfico, 0 = norte = arriba en el plano)
  update(pos, heading, fov) {
    if (!this.me) return;
    const [u, v] = this.w2p(pos.x, pos.z);
    const s = 1 / this.zoom;
    this.me.setAttribute('transform', `translate(${u},${v}) scale(${Math.max(s, 0.35)})`);
    const cone = this.me.querySelector('.me-cone');
    const half = Math.min(fov ?? 70, 120) / 2 * Math.PI / 180; const L = 40;
    const a = (heading) * Math.PI / 180;
    const p1 = [Math.sin(a - half) * L, -Math.cos(a - half) * L], p2 = [Math.sin(a + half) * L, -Math.cos(a + half) * L];
    cone.setAttribute('d', `M0 0 L${p1[0].toFixed(1)} ${p1[1].toFixed(1)} A${L} ${L} 0 0 1 ${p2[0].toFixed(1)} ${p2[1].toFixed(1)} Z`);
    this.overlay.style.setProperty('--inv', 1 / this.zoom);
    if (this.follow) this.center(u, v);
  }

  _apply(anim) {
    this.stage.classList.toggle('animate', !!anim);
    this.stage.style.transform = `translate(${this.tx}px,${this.ty}px) scale(${this.zoom})`;
    this.overlay.style.setProperty('--inv', 1 / this.zoom);
  }
  fit() {
    const r = this.vp.getBoundingClientRect(); if (!r.width) return;
    this.zoom = Math.min(r.width / this.W, r.height / this.H) * 0.98;
    this.tx = (r.width - this.W * this.zoom) / 2; this.ty = (r.height - this.H * this.zoom) / 2; this._apply(true);
  }
  center(u, v) { const r = this.vp.getBoundingClientRect(); this.tx = r.width / 2 - u * this.zoom; this.ty = r.height / 2 - v * this.zoom; this._apply(false); }
  zoomBy(f, cx, cy) {
    const r = this.vp.getBoundingClientRect(); cx ??= r.width / 2; cy ??= r.height / 2;
    const nz = THREE.MathUtils.clamp(this.zoom * f, 0.1, 8);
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
