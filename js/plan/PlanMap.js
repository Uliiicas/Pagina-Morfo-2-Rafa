// Interactive architectural plan: pan / zoom, viewpoint markers, current position and a
// Google-Maps-like view cone that rotates with the camera heading in real time.
const SVGNS = 'http://www.w3.org/2000/svg';

export class PlanMap {
  constructor(root, bus, project) {
    this.root = root; this.bus = bus; this.project = project;
    const P = project.plan;
    this.T = P.transform; // world (m) -> plan pixels
    this.W = P.width; this.H = P.height;
    this.scale = 1; this.tx = 0; this.ty = 0;
    this.currentId = null;

    this.viewport = root.querySelector('.plan-viewport');
    this.stage = document.createElement('div'); this.stage.className = 'plan-stage';
    this.stage.style.width = this.W + 'px'; this.stage.style.height = this.H + 'px';
    const img = document.createElement('img'); img.src = P.image; img.alt = 'Planimetría del Parque Urbano Apyra\'y'; img.draggable = false;
    img.width = this.W; img.height = this.H;
    this.stage.appendChild(img);
    this.svg = document.createElementNS(SVGNS, 'svg');
    this.svg.setAttribute('viewBox', `0 0 ${this.W} ${this.H}`); this.svg.setAttribute('width', this.W); this.svg.setAttribute('height', this.H);
    this.stage.appendChild(this.svg);
    this.viewport.appendChild(this.stage);

    // view cone + position (drawn under markers)
    this.cone = document.createElementNS(SVGNS, 'path'); this.cone.setAttribute('class', 'plan-cone');
    this.svg.appendChild(this.cone);
    this.markers = new Map();
    for (const p of project.points) this._marker(p);
    this.me = document.createElementNS(SVGNS, 'g'); this.me.setAttribute('class', 'plan-me');
    const halo = document.createElementNS(SVGNS, 'circle'); halo.setAttribute('r', 15); halo.setAttribute('class', 'plan-me-halo');
    const dot = document.createElementNS(SVGNS, 'circle'); dot.setAttribute('r', 8); dot.setAttribute('class', 'plan-me-dot');
    const inner = document.createElementNS(SVGNS, 'g'); inner.setAttribute('class', 'k');
    inner.append(halo, dot); this.me.append(inner); this.svg.appendChild(this.me);

    this.tip = root.querySelector('.plan-tip');
    this._bind();
    bus.on('viewpoint:enter', ({ point }) => this.setCurrent(point));
    bus.on('view:change', (v) => this.setView(v));
    new ResizeObserver(() => this._clamp(true)).observe(this.viewport);
    requestAnimationFrame(() => this.fit());
  }

  w2p(x, y) { return [this.T.ox + x * this.T.scale, this.T.oy - y * this.T.scale]; }

  _marker(p) {
    const [u, v] = this.w2p(p.x, p.y);
    const g = document.createElementNS(SVGNS, 'g'); g.setAttribute('class', 'plan-pt'); g.setAttribute('transform', `translate(${u},${v})`);
    g.setAttribute('tabindex', '0'); g.setAttribute('role', 'button'); g.setAttribute('aria-label', p.name);
    const hit = document.createElementNS(SVGNS, 'circle'); hit.setAttribute('r', 22); hit.setAttribute('class', 'plan-pt-hit');
    const c = document.createElementNS(SVGNS, 'circle'); c.setAttribute('r', 9); c.setAttribute('class', 'plan-pt-dot');
    const inner = document.createElementNS(SVGNS, 'g'); inner.setAttribute('class', 'k');
    inner.append(hit, c); g.append(inner);
    const go = (e) => { e.stopPropagation(); this.bus.emit('viewpoint:request', { id: p.id }); };
    g.addEventListener('click', go);
    g.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') go(e); });
    g.addEventListener('pointerenter', () => this._showTip(p));
    g.addEventListener('pointerleave', () => this._hideTip());
    g.addEventListener('focus', () => this._showTip(p)); g.addEventListener('blur', () => this._hideTip());
    this.svg.appendChild(g); this.markers.set(p.id, g);
  }

  _showTip(p) {
    const [u, v] = this.w2p(p.x, p.y);
    const r = this.viewport.getBoundingClientRect();
    this.tip.textContent = p.name;
    this.tip.style.left = (u * this.scale + this.tx) + 'px';
    this.tip.style.top = (v * this.scale + this.ty) + 'px';
    this.tip.classList.add('show');
  }
  _hideTip() { this.tip.classList.remove('show'); }

  setCurrent(p) {
    this.currentId = p.id;
    for (const [id, g] of this.markers) g.classList.toggle('active', id === p.id);
    const [u, v] = this.w2p(p.x, p.y);
    this.me.setAttribute('transform', `translate(${u},${v})`);
    this.cur = { u, v };
    this._drawCone();
    if (!this._focused) { this._focused = true; this.focus(u, v); } else this.centerOn(u, v, true);
  }

  setView({ heading, fov }) { this.heading = heading; this.hfov = fov; this._drawCone(); }

  _drawCone() {
    if (!this.cur || this.heading === undefined) return;
    const { u, v } = this.cur;
    const vp = this.root.closest('.app') ? document.querySelector('.viewer') : null;
    const aspect = vp ? vp.clientWidth / Math.max(1, vp.clientHeight) : 1.6;
    // horizontal fov from vertical fov
    const hf = 2 * Math.atan(Math.tan((this.hfov || 75) * Math.PI / 360) * aspect) * 180 / Math.PI;
    const half = Math.min(80, hf / 2) * Math.PI / 180;
    const R = 58 / this.scale;
    const h = this.heading * Math.PI / 180;
    const a1 = h - half, a2 = h + half;
    // heading clockwise from north: x = sin, y = -cos (screen y down)
    const p1 = [u + R * Math.sin(a1), v - R * Math.cos(a1)], p2 = [u + R * Math.sin(a2), v - R * Math.cos(a2)];
    this.cone.setAttribute('d', `M${u},${v} L${p1[0]},${p1[1]} A${R},${R} 0 0 1 ${p2[0]},${p2[1]} Z`);
  }

  // ------------------------------------------------------------------ pan / zoom
  _apply() {
    this.stage.style.transform = `translate(${this.tx}px,${this.ty}px) scale(${this.scale})`;
    this.svg.style.setProperty('--inv', 1 / this.scale);
    this.root.style.setProperty('--plan-inv', 1 / this.scale);
    this._drawCone();
  }
  _minScale() {
    const r = this.viewport.getBoundingClientRect();
    return Math.min(r.width / this.W, r.height / this.H) * 0.9;
  }
  _clamp(apply) {
    const r = this.viewport.getBoundingClientRect();
    const sw = this.W * this.scale, sh = this.H * this.scale;
    const mx = r.width * 0.5, my = r.height * 0.5;
    this.tx = Math.min(mx, Math.max(r.width - sw - mx, this.tx));
    this.ty = Math.min(my, Math.max(r.height - sh - my, this.ty));
    if (apply) this._apply();
  }
  fit() {
    const r = this.viewport.getBoundingClientRect();
    if (!r.width) return;
    // fit the park (bounding box of viewpoints) rather than the whole sheet
    const us = [], vs = [];
    for (const p of this.project.points) { const [u, v] = this.w2p(p.x, p.y); us.push(u); vs.push(v); }
    const pad = 60;
    const bw = Math.max(...us) - Math.min(...us) + pad * 2, bh = Math.max(...vs) - Math.min(...vs) + pad * 2;
    this.scale = Math.min(r.width / bw, r.height / bh);
    this.tx = r.width / 2 - (Math.min(...us) + Math.max(...us)) / 2 * this.scale;
    this.ty = r.height / 2 - (Math.min(...vs) + Math.max(...vs)) / 2 * this.scale;
    this._apply();
  }
  // comfortable reading scale around a plan point
  focus(u, v, minScale = 0.3) {
    if (this.scale < minScale) this.scale = minScale;
    this.centerOn(u, v);
  }
  centerOn(u, v, onlyIfOutside = false) {
    const r = this.viewport.getBoundingClientRect();
    const sx = u * this.scale + this.tx, sy = v * this.scale + this.ty;
    if (onlyIfOutside && sx > r.width * 0.15 && sx < r.width * 0.85 && sy > r.height * 0.15 && sy < r.height * 0.85) return;
    this.tx = r.width / 2 - u * this.scale; this.ty = r.height / 2 - v * this.scale;
    this.stage.classList.add('animate'); this._apply();
    setTimeout(() => this.stage.classList.remove('animate'), 350);
  }
  zoomAt(f, cx, cy) {
    const r = this.viewport.getBoundingClientRect();
    if (cx === undefined) { cx = r.width / 2; cy = r.height / 2; }
    const ns = Math.min(4, Math.max(this._minScale(), this.scale * f));
    const k = ns / this.scale;
    this.tx = cx - (cx - this.tx) * k; this.ty = cy - (cy - this.ty) * k; this.scale = ns;
    this._clamp(true);
  }

  _bind() {
    const vp = this.viewport; vp.style.touchAction = 'none';
    const pts = new Map(); let lx = 0, ly = 0, pd = 0, moved = 0;
    vp.addEventListener('pointerdown', (e) => {
      if (e.target.closest('.plan-pt')) return;
      vp.setPointerCapture(e.pointerId); pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
      lx = e.clientX; ly = e.clientY; moved = 0;
      if (pts.size === 2) { const [a, b] = [...pts.values()]; pd = Math.hypot(a.x - b.x, a.y - b.y); }
    });
    vp.addEventListener('pointermove', (e) => {
      if (!pts.has(e.pointerId)) return;
      pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (pts.size === 2) {
        const [a, b] = [...pts.values()]; const d = Math.hypot(a.x - b.x, a.y - b.y);
        const r = vp.getBoundingClientRect();
        if (pd) this.zoomAt(d / pd, (a.x + b.x) / 2 - r.left, (a.y + b.y) / 2 - r.top);
        pd = d; return;
      }
      this.tx += e.clientX - lx; this.ty += e.clientY - ly; moved += Math.abs(e.clientX - lx) + Math.abs(e.clientY - ly);
      lx = e.clientX; ly = e.clientY; this._clamp(true);
    });
    const up = (e) => { pts.delete(e.pointerId); if (pts.size < 2) pd = 0; };
    vp.addEventListener('pointerup', up); vp.addEventListener('pointercancel', up);
    vp.addEventListener('wheel', (e) => {
      e.preventDefault(); const r = vp.getBoundingClientRect();
      this.zoomAt(Math.exp(-e.deltaY * 0.0015), e.clientX - r.left, e.clientY - r.top);
    }, { passive: false });
  }
}
