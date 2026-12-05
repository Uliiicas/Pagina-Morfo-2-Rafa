// Application shell: wires the panorama viewer, the interactive plan and the HUD together.
import { EventBus } from '../core/EventBus.js';
import { ResourceCache } from '../core/ResourceCache.js';
import { PanoViewer } from '../viewer/PanoViewer.js';
import { PlanMap } from '../plan/PlanMap.js';

const $ = (s, r = document) => r.querySelector(s);

export class App {
  constructor(project) {
    this.p = project; this.bus = new EventBus();
    this.points = project.points; this.byId = new Map(this.points.map((p) => [p.id, p]));
    this.current = null; this.busy = false;
    this.viewer = new PanoViewer($('.viewer'), this.bus, { fov: project.viewer?.fov ?? 75 });
    this.cache = new ResourceCache({ renderer: this.viewer.renderer, maxTextures: this.viewer.quality === 'low' ? 3 : 5 });
    this.plan = new PlanMap($('.plan'), this.bus, project);
    this._hud();
    this.bus.on('viewpoint:request', ({ id }) => this.go(id));
    this.bus.on('view:change', (v) => this._compass(v));
  }

  // pick the best resolution for this device among the ones the project provides
  panoUrl(p, preview = false) {
    const res = p.pano; const order = ['8k', '4k', '2k', '1k'];
    if (preview) return res['1k'] || res['2k'];
    const maxTex = this.viewer.renderer.capabilities.maxTextureSize;
    const q = this.viewer.quality;
    for (const k of order) {
      if (!res[k]) continue;
      if (k === '8k' && !this.allow8k) continue;
      if (k === '4k' && (q === 'low' || maxTex < 4096)) continue;
      return res[k];
    }
    return res['1k'];
  }

  // 8K (≈23 px por grado: nítido a pantalla completa en escritorio) sólo en equipos que lo soportan.
  get allow8k() {
    if (this._allow8k !== undefined) return this._allow8k;
    const forced = new URLSearchParams(location.search).get('res');
    const maxTex = this.viewer.renderer.capabilities.maxTextureSize;
    const small = Math.min(screen.width, screen.height) < 700;
    const mem = navigator.deviceMemory ?? 8;
    this._allow8k = forced ? forced === '8k' : (maxTex >= 8192 && !small && mem >= 4 && this.viewer.quality !== 'low');
    return this._allow8k;
  }

  async start() {
    const hash = new URLSearchParams(location.hash.slice(1));
    const first = this.byId.get(hash.get('p')) || this.points[0];
    const loadEl = $('.loader');
    const bar = $('.loader-bar span'); const lbl = $('.loader-label');
    const prog = (k, label) => { bar.style.width = `${Math.round(k * 100)}%`; if (label) lbl.textContent = label; };
    prog(0.05, 'Cargando planimetría…');
    await new Promise((r) => { const i = new Image(); i.onload = i.onerror = r; i.src = this.p.plan.image; });
    prog(0.2, `Cargando ${first.name}…`);
    const tex = await this.cache.load(this.panoUrl(first, true), (k) => prog(0.2 + 0.75 * k));
    this.viewer.setTexture(tex);
    const h = parseFloat(hash.get('h'));
    this.viewer.heading = Number.isFinite(h) ? h : first.heading; this.viewer.pitch = 0;
    this._enter(first, null);
    prog(1, 'Listo');
    loadEl.classList.add('done'); setTimeout(() => loadEl.remove(), 900);
    this._refine(first);
  }

  // swap the preview for the full-resolution panorama once it arrives
  async _refine(p) {
    const url = this.panoUrl(p);
    if (url === this.panoUrl(p, true)) return;
    try {
      // 8K: primero 4K (rápido) y después 8K, para no esperar con la vista previa borrosa
      if (url === p.pano['8k'] && p.pano['4k'] && !this.cache.has(url)) {
        const mid = await this.cache.load(p.pano['4k']);
        if (this.current === p) this.viewer.setTexture(mid);
      }
      const tex = await this.cache.load(url);
      if (this.current === p) this.viewer.setTexture(tex);
    } catch (e) { console.warn(e); }
  }

  _bearing(a, b) { return (Math.atan2(b.x - a.x, b.y - a.y) * 180 / Math.PI + 360) % 360; }

  async go(id) {
    const p = this.byId.get(id);
    if (!p || p === this.current || this.busy) return;
    this.busy = true; document.body.classList.add('traveling');
    const from = this.current;
    const full = this.panoUrl(p);
    let tex;
    try {
      tex = this.cache.has(full) ? await this.cache.load(full) : await this.cache.load(this.panoUrl(p, true));
    } catch (e) { console.error(e); this.busy = false; document.body.classList.remove('traveling'); return; }
    const travel = from ? this._bearing(from, p) : null;
    await this.viewer.transitionTo(tex, { travelHeading: travel });
    this._enter(p, from);
    this.busy = false; document.body.classList.remove('traveling');
    this._refine(p);
  }

  _enter(p, from) {
    this.current = p;
    this.bus.emit('viewpoint:enter', { point: p, from });
    $('.place-name').textContent = p.name;
    $('.place-index').textContent = `${this.points.indexOf(p) + 1} / ${this.points.length}`;
    $('.place-desc').textContent = p.desc || '';
    history.replaceState(null, '', `#p=${p.id}`);
    // preload the nearest viewpoints (previews) so the next jump is instant
    const near = this.points.filter((q) => q !== p)
      .sort((a, b) => Math.hypot(a.x - p.x, a.y - p.y) - Math.hypot(b.x - p.x, b.y - p.y)).slice(0, 2);
    const order = [this.points[(this.points.indexOf(p) + 1) % this.points.length], ...near];
    const keep = [this.panoUrl(p), this.panoUrl(p, true)];
    for (const q of order) { const u = this.panoUrl(q, true); keep.push(u); this.cache.load(u).catch(() => {}); }
    this.cache.pin(keep);
  }

  _compass({ heading }) {
    $('.compass-dial').style.transform = `rotate(${-heading}deg)`;
    const dirs = ['N', 'NE', 'E', 'SE', 'S', 'SO', 'O', 'NO'];
    $('.compass-label').textContent = dirs[Math.round(heading / 45) % 8];
  }

  _hud() {
    const v = this.viewer;
    $('[data-act=zoom-in]').onclick = () => v.zoomBy(0.8);
    $('[data-act=zoom-out]').onclick = () => v.zoomBy(1.25);
    $('[data-act=reset]').onclick = () => v.lookAt(this.current?.heading ?? 0, 0, v.defaultFov);
    $('[data-act=north]').onclick = () => v.lookAt(0, v.pitch, v.fov);
    $('[data-act=prev]').onclick = () => this._step(-1);
    $('[data-act=next]').onclick = () => this._step(1);
    const fs = $('[data-act=fullscreen]');
    const canFs = document.fullscreenEnabled || document.webkitFullscreenEnabled;
    if (!canFs) fs.remove();
    else fs.onclick = () => {
      const el = document.documentElement;
      if (document.fullscreenElement || document.webkitFullscreenElement) (document.exitFullscreen || document.webkitExitFullscreen).call(document);
      else (el.requestFullscreen || el.webkitRequestFullscreen).call(el);
    };
    document.addEventListener('fullscreenchange', () => document.body.classList.toggle('is-fs', !!document.fullscreenElement));
    const toggleUi = () => document.body.classList.toggle('ui-hidden');
    $('[data-act=hide-ui]').onclick = toggleUi;
    $('[data-act=show-ui]').onclick = toggleUi;
    const plan = $('.plan');
    $('[data-act=plan-expand]').onclick = () => { plan.classList.toggle('expanded'); plan.classList.remove('minimized'); setTimeout(() => this.plan.fit(), 360); };
    $('[data-act=plan-min]').onclick = () => { plan.classList.add('minimized'); plan.classList.remove('expanded'); };
    $('[data-act=plan-open]').onclick = () => { plan.classList.remove('minimized'); setTimeout(() => this.plan.fit(), 360); };
    $('[data-act=plan-zoom-in]').onclick = () => this.plan.zoomAt(1.4);
    $('[data-act=plan-zoom-out]').onclick = () => this.plan.zoomAt(1 / 1.4);
    $('[data-act=plan-fit]').onclick = () => this.plan.fit();
    const info = $('.info');
    $('[data-act=info]').onclick = () => info.showModal();
    $('[data-act=info-close]').onclick = () => info.close();
    info.addEventListener('click', (e) => { if (e.target === info) info.close(); });
    window.addEventListener('keydown', (e) => {
      if (e.target.closest && e.target.closest('input,textarea,dialog[open]')) return;
      if (e.key === 'h' || e.key === 'H') toggleUi();
      if (e.key === 'n' || e.key === 'N') this._step(1);
      if (e.key === 'p' || e.key === 'P') this._step(-1);
      if (e.key === 'r' || e.key === 'R') $('[data-act=reset]').click();
    });
  }

  _step(d) {
    const i = this.points.indexOf(this.current);
    this.go(this.points[(i + d + this.points.length) % this.points.length].id);
  }
}
