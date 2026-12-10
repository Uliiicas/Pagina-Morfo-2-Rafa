// Recorrido 3D del Parque Urbano Apyra'y a partir de BASE MORFO 2.glb.
import * as THREE from 'three';
import { Viewer } from './Viewer.js';
import { Walk } from './Walk.js';
import { Aerial } from './Aerial.js';
import { Minimap } from './Minimap.js';

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const DEG = Math.PI / 180;
const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
const q = new URLSearchParams(location.search);

class App {
  async start() {
    const cfg = this.cfg = await (await fetch('data/tour.json')).json();
    const v = this.v = new Viewer($('.viewer'), cfg);
    v.onContextLost = () => { $('.loader')?.classList.remove('done'); const l = $('.loader-label'); if (l) l.textContent = 'El navegador se quedó sin memoria de video. Cerrá otras pestañas y recargá la página (o probá con ?q=low).'; };
    document.body.classList.toggle('q-low', v.quality === 'low');
    this.walk = new Walk(v, this);
    this.aerial = new Aerial(v);
    this.mode = null; this.tween = null;

    const bar = $('.loader-bar span'), lbl = $('.loader-label');
    const prog = (k, t) => { bar.style.width = `${Math.round(k * 100)}%`; if (t) lbl.textContent = t; };
    prog(0.02, 'Descargando el modelo 3D…');
    await v.load(cfg.model.url, (k, got) => prog(0.02 + 0.8 * k, `Descargando el modelo 3D… ${(got / 1048576).toFixed(0)} MB`));
    prog(0.85, 'Preparando materiales, luz y sombras…');
    await new Promise((r) => setTimeout(r, 30));

    // lugares: asentar cada uno sobre el piso real del modelo (o el punto pisable más cercano)
    for (const p of cfg.places) this._snapPlace(p);

    this.map = new Minimap($('.map'), v, { ...cfg.map, places: cfg.places }, {
      onGo: (x, z) => this.goToXZ(x, z),
      onPlace: (p) => this.goToPlace(p),
    });
    this.map.hide = [this.walk.cursor, this.walk.bad, this.aerial.marker];
    prog(0.92, 'Cargando el plano…');
    await new Promise((r) => setTimeout(r, 30));
    await this.map.build();

    this._hud();
    this._places();
    this.matTour = true;

    // estado inicial: desde la URL (#x=..&z=..&h=..) o el primer lugar
    const h = new URLSearchParams(location.hash.slice(1));
    const first = cfg.places.find((p) => p.id === h.get('p')) || cfg.places.find((p) => p.id === (cfg.start ?? 'pabellon')) || cfg.places[0];
    if (h.has('x') && h.has('z')) { const p = { x: +h.get('x'), z: +h.get('z') }; this._snapPlace(p); this.walk.place(p.x, p.z, +(h.get('h') ?? 0)); }
    else this.walk.place(first.x, first.z, first.heading);
    if (h.get('m') === 'aereo') { this.setMode('walk', true); this.setMode('aerial', true); } else this.setMode('walk', true);
    if (q.has('fov')) this.walk.fov = +q.get('fov');
    if (q.has('pitch')) this.walk.pitch = +q.get('pitch');
    if (q.get('mat') === 'modelo') this.toggleMaterials(false);

    prog(1, 'Listo');
    v.renderer.compile(v.scene, v.camera);
    this._loop();
    if (q.has('shot')) $('.loader').remove(); else setTimeout(() => $('.loader').classList.add('done'), 150);
    if (!localStorage.getItem('apyray-help-v1') && !q.has('shot')) { this.help(true); localStorage.setItem('apyray-help-v1', '1'); }
    window.__done = true;
  }

  _snapPlace(p) {
    const w = this.walk;
    // desde 4 m: queda bajo las cubiertas y no sobre ellas. Además el punto tiene que estar libre:
    // sin una copa de árbol encima ni una pared pegada a los ojos.
    const ok = (x, z) => { const g = w.findGround(x, z, 4, 30); return g !== null && this._clear(x, g, z) ? g : null; };
    let g = ok(p.x, p.z);
    if (g === null) {
      // buscar en espiral el punto libre más cercano
      outer: for (let r = 1.5; r <= 40; r += 1.5) for (let a = 0; a < 360; a += 20) {
        const x = p.x + Math.cos(a * DEG) * r, z = p.z + Math.sin(a * DEG) * r;
        const gg = ok(x, z); if (gg !== null) { p.x = +x.toFixed(2); p.z = +z.toFixed(2); g = gg; break outer; }
      }
    }
    p.y = g ?? w.findGround(p.x, p.z, 4, 30) ?? 0.4;
    if (p.heading !== undefined) this._openHeading(p);
  }

  _clear(x, y, z) {
    const v = this.v;
    if (!this._treeBoxes) {
      // caja de cada árbol (copa y tronco), una por instancia
      this._treeBoxes = []; const M = new THREE.Matrix4();
      v.model.traverse((o) => {
        if (!o.userData.tree) return; o.geometry.computeBoundingBox();
        for (let i = 0; i < o.count; i++) { o.getMatrixAt(i, M); M.premultiply(o.matrixWorld); this._treeBoxes.push(o.geometry.boundingBox.clone().applyMatrix4(M).expandByScalar(0.4)); }
      });
    }
    const eye = new THREE.Vector3(x, y + 1.65, z);
    for (const b of this._treeBoxes) if (b.containsPoint(eye) || b.containsPoint(eye.clone().setY(y + 0.5))) return false;
    for (let a = 0; a < 360; a += 45) {
      const h = v.hit(eye, new THREE.Vector3(Math.cos(a * DEG), 0, Math.sin(a * DEG)), 1.2, false);
      if (h) return false;
    }
    return true;
  }

  // si la vista inicial de un lugar choca contra una pared cercana, mirar hacia el lado más abierto
  _openHeading(p) {
    const eye = new THREE.Vector3(p.x, p.y + 1.65, p.z);
    const free = (a) => this.v.hit(eye, new THREE.Vector3(Math.cos(a * DEG), 0, Math.sin(a * DEG)), 60, false)?.distance ?? 60;
    if (free(p.heading) >= 8) return;
    let best = p.heading, bd = 0;
    for (let a = 0; a < 360; a += 15) { const d = free(p.heading + a); if (d > bd + 0.01) { bd = d; best = (p.heading + a) % 360; } }
    p.heading = best;
  }

  // -------------------------------------------------------------------------------- modos
  setMode(m, instant = false) {
    if (m === this.mode) return;
    const v = this.v, w = this.walk, a = this.aerial, cam = v.camera;
    document.body.dataset.mode = m;
    $$('[data-mode]').forEach((b) => b.classList.toggle('on', b.dataset.mode === m));
    if (m === 'aerial') {
      w.enabled = false; w.cursor.visible = false; w.bad.visible = false;
      const tgt = w.pos.clone();
      const back = new THREE.Vector3(Math.cos(w.heading * DEG), 0, Math.sin(w.heading * DEG)).multiplyScalar(-150);
      const endPos = tgt.clone().add(back).setY(tgt.y + 140);
      const startPos = cam.position.clone(), startQ = cam.quaternion.clone();
      const endQ = new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().lookAt(endPos, tgt, new THREE.Vector3(0, 1, 0)));
      a.controls.target.copy(tgt);
      this.mode = 'aerial'; v.setShadowExtent(420);
      const fin = () => { cam.fov = 50; cam.updateProjectionMatrix(); cam.position.copy(endPos); a.enable(true); };
      if (instant) fin();
      else this._animate(1.3, (k) => { cam.position.lerpVectors(startPos, endPos, k); cam.quaternion.slerpQuaternions(startQ, endQ, k); cam.fov = THREE.MathUtils.lerp(w.fov, 50, k); cam.updateProjectionMatrix(); }, fin);
    } else {
      a.enable(false);
      this.mode = 'walk'; v.setShadowExtent(90);
      if (instant) { w.enabled = true; w.applyCamera(); return; }
      this._descend(w.pos.clone(), w.heading);
    }
    this._syncHash();
  }

  // bajar de la vista aérea (o "volar") hasta un punto a pie
  _descend(dest, heading) {
    const v = this.v, w = this.walk, cam = v.camera;
    const startPos = cam.position.clone(), startQ = cam.quaternion.clone(), f0 = cam.fov;
    const endPos = new THREE.Vector3(dest.x, dest.y + w.eye, dest.z);
    const e = new THREE.Euler(0, -(heading + 90) * DEG, 0, 'YXZ'); const endQ = new THREE.Quaternion().setFromEuler(e);
    w.enabled = false;
    const dist = startPos.distanceTo(endPos);
    this._animate(THREE.MathUtils.clamp(0.8 + dist / 260, 1, 2.6), (k) => {
      const kk = ease(k);
      cam.position.lerpVectors(startPos, endPos, kk);
      cam.quaternion.slerpQuaternions(startQ, endQ, Math.min(1, k * 1.25));
      cam.fov = THREE.MathUtils.lerp(f0, w.fov, kk); cam.updateProjectionMatrix();
    }, () => { w.pos.copy(dest); w.heading = heading; w.pitch = 0; w.target = null; w.enabled = this.mode === 'walk'; w.applyCamera(); this._syncHash(); });
  }

  // vuelo en arco entre dos puntos a pie (lugares lejanos)
  _flyWalk(dest, heading) {
    const v = this.v, w = this.walk, cam = v.camera;
    const p0 = cam.position.clone(), p1 = new THREE.Vector3(dest.x, dest.y + w.eye, dest.z);
    const d = p0.distanceTo(p1);
    if (d < 25) { w.target = null; w.pos.copy(dest); this._turnTo(heading); return; }
    const h0 = w.heading, pitch0 = w.pitch; const dh = ((heading - h0 + 540) % 360) - 180;
    const lift = Math.min(12 + d * 0.28, 160);
    w.enabled = false;
    this._animate(THREE.MathUtils.clamp(1.1 + d / 300, 1.3, 3.2), (k) => {
      const kk = ease(k);
      cam.position.lerpVectors(p0, p1, kk); cam.position.y += Math.sin(kk * Math.PI) * lift;
      const yaw = h0 + dh * kk; const pitch = THREE.MathUtils.lerp(pitch0, 0, kk) - Math.sin(kk * Math.PI) * 28;
      cam.rotation.set(pitch * DEG, -(yaw + 90) * DEG, 0, 'YXZ');
    }, () => { w.pos.copy(dest); w.heading = heading; w.pitch = 0; w.target = null; w.enabled = true; w.applyCamera(); this._syncHash(); });
  }

  _turnTo(heading) {
    const w = this.walk; const h0 = w.heading, p0 = w.pitch; const dh = ((heading - h0 + 540) % 360) - 180;
    this._animate(0.7, (k) => { w.heading = h0 + dh * ease(k); w.pitch = p0 * (1 - ease(k)); });
  }

  _animate(dur, step, done) {
    this.tween = { t: 0, dur, step, done };
  }

  goToPlace(p) {
    this._closeDrawers();
    const dest = new THREE.Vector3(p.x, p.y, p.z);
    this.toast(p.name);
    if (this.mode === 'aerial') { this.mode = 'walk'; this.aerial.enable(false); document.body.dataset.mode = 'walk'; $$('[data-mode]').forEach((b) => b.classList.toggle('on', b.dataset.mode === 'walk')); this.v.setShadowExtent(90); this._descend(dest, p.heading); }
    else this._flyWalk(dest, p.heading);
  }

  goToXZ(x, z) {
    let g = this.walk.findGround(x, z, 4, 30) ?? this.walk.findGround(x, z);
    if (g === null) {
      // agua o vacío: ir al punto pisable más cercano
      const p = { x, z }; this._snapPlace(p);
      if (p.x === x && p.z === z) { this.toast('Ahí no se puede pisar'); return; }
      x = p.x; z = p.z; g = p.y; this.toast('Te llevo a la orilla más cercana');
    }
    const dest = new THREE.Vector3(x, g, z);
    if (this.mode === 'aerial') this.goToPlace({ x, y: g, z, heading: this.walk.heading, name: 'A pie' });
    else this._flyWalk(dest, this.walk.heading);
  }

  toggleMaterials(on = !this.matTour) {
    this.matTour = on; this.v.setMaterialSet(on);
    $('[data-act="materials"]').classList.toggle('on', on);
    $('.mat-label').textContent = on ? 'Texturas del recorrido' : 'Materiales del GLB';
    this.toast(on ? 'Texturas fotográficas del recorrido (hormigón, terracota, solados)' : 'Materiales originales del archivo GLB');
  }

  // -------------------------------------------------------------------------------- bucle
  _loop() {
    const v = this.v, w = this.walk, a = this.aerial;
    v.onFrame.push((dt) => {
      if (this.tween) {
        const t = this.tween; t.t += dt; const k = Math.min(t.t / t.dur, 1); t.step(k);
        if (k >= 1) { this.tween = null; t.done?.(); }
      } else if (this.mode === 'walk') w.update(dt);
      else a.update();
      // orientación actual (para brújula y plano)
      const cam = v.camera; const fwd = cam.getWorldDirection(new THREE.Vector3());
      const heading = (Math.atan2(fwd.z, fwd.x) / DEG + 360) % 360;
      this.heading = heading;
      let focus;
      if (this.mode === 'aerial' && !this.tween) { focus = a.controls.target; a.setMarker(w.pos, w.heading); }
      else focus = cam.position;
      v.updateShadow(focus);
      this.map.update(this.mode === 'aerial' && !this.tween ? a.controls.target : cam.position, heading, this.mode === 'walk' ? cam.fov * cam.aspect : 70);
      $('.compass-dial').style.transform = `rotate(${-heading}deg)`;
      this._nearest(this.mode === 'aerial' && !this.tween ? a.controls.target : w.pos);
      this._hashT = (this._hashT ?? 0) + dt; if (this._hashT > 1) { this._hashT = 0; this._syncHash(); }
    });
    const tick = () => { v.render(); requestAnimationFrame(tick); };
    tick();
  }

  _nearest(pos) {
    let best = null, bd = 1e9;
    for (const p of this.cfg.places) { const d = Math.hypot(p.x - pos.x, p.z - pos.z); if (d < bd) { bd = d; best = p; } }
    const label = bd < 70 ? best.name : 'Parque Urbano Apyra\'y';
    if (label !== this._lastLabel) {
      this._lastLabel = label; $('.place-name').textContent = label;
      $('.place-desc').textContent = bd < 70 ? best.desc : '';
      $$('.places-list li').forEach((li) => li.classList.toggle('on', bd < 70 && li.dataset.id === best.id));
    }
  }

  _syncHash() {
    if (q.has('shot')) return;
    const w = this.walk;
    const s = `x=${w.pos.x.toFixed(1)}&z=${w.pos.z.toFixed(1)}&h=${((w.heading % 360 + 360) % 360).toFixed(0)}${this.mode === 'aerial' ? '&m=aereo' : ''}`;
    history.replaceState(null, '', '#' + s);
  }

  // -------------------------------------------------------------------------------- interfaz
  _hud() {
    const v = this.v;
    document.addEventListener('click', (e) => {
      const b = e.target.closest('[data-act],[data-mode]'); if (!b) return;
      if (b.dataset.mode) { this.setMode(b.dataset.mode); return; }
      switch (b.dataset.act) {
        case 'north': if (this.mode === 'walk') this._turnTo(0); else this._aerialNorth(); break;
        case 'zoom-in': if (this.mode === 'walk') this.walk.setFov(this.walk.fov / 1.25); else this._aerialZoom(0.7); break;
        case 'zoom-out': if (this.mode === 'walk') this.walk.setFov(this.walk.fov * 1.25); else this._aerialZoom(1.4); break;
        case 'places': $('.places').classList.toggle('open'); break;
        case 'places-close': $('.places').classList.remove('open'); break;
        case 'materials': this.toggleMaterials(); break;
        case 'help': this.help(true); break;
        case 'help-close': this.help(false); break;
        case 'hide-ui': document.body.classList.add('ui-hidden'); break;
        case 'show-ui': document.body.classList.remove('ui-hidden'); break;
        case 'fullscreen': if (!document.fullscreenElement) document.documentElement.requestFullscreen?.(); else document.exitFullscreen?.(); break;
        case 'map-in': this.map.zoomBy(1.4); break;
        case 'map-out': this.map.zoomBy(1 / 1.4); break;
        case 'map-fit': this.map.follow = false; this.map.fit(); break;
        case 'map-follow': this.map.follow = !this.map.follow; b.classList.toggle('on', this.map.follow); break;
        case 'map-min': $('.map').classList.add('minimized'); $('.map-open').classList.add('show'); break;
        case 'map-open': $('.map').classList.remove('minimized'); $('.map-open').classList.remove('show'); break;
        case 'map-expand': $('.map').classList.toggle('expanded'); setTimeout(() => this.map.fit(), 380); break;
        case 'walk-here': this._walkHere(); break;
        default:
      }
    });
    document.addEventListener('fullscreenchange', () => document.body.classList.toggle('is-fs', !!document.fullscreenElement));
    addEventListener('keydown', (e) => {
      if (e.target.closest('input,textarea')) return;
      const k = e.key.toLowerCase();
      if (k === 'h') document.body.classList.toggle('ui-hidden');
      else if (k === 'm') this.setMode(this.mode === 'walk' ? 'aerial' : 'walk');
      else if (k === 'l') $('.places').classList.toggle('open');
      else if (k === 't') this.toggleMaterials();
      else if (k === '?' || k === 'f1') this.help(true);
      else if (k === 'escape') { this.help(false); this._closeDrawers(); }
    });
    // vista aérea: doble clic en el piso = bajar a caminar ahí
    v.renderer.domElement.addEventListener('dblclick', (e) => {
      if (this.mode !== 'aerial') return;
      const r = v.renderer.domElement.getBoundingClientRect();
      const h = v.hitScreen(new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1));
      if (!h) return;
      this.goToXZ(h.point.x, h.point.z);
    });
  }

  _walkHere() {
    const a = this.aerial.controls.target;
    this.goToXZ(a.x, a.z);
  }
  _aerialNorth() {
    const c = this.aerial.controls; const cam = this.v.camera;
    const off = cam.position.clone().sub(c.target); const r = Math.hypot(off.x, off.z);
    const start = Math.atan2(off.z, off.x); const end = Math.PI; // cámara al sur del objetivo, mirando al norte
    const d = ((end - start + Math.PI * 3) % (Math.PI * 2)) - Math.PI;
    this._animate(0.8, (k) => { const a = start + d * ease(k); cam.position.set(c.target.x + Math.cos(a) * r, cam.position.y, c.target.z + Math.sin(a) * r); cam.lookAt(c.target); }, () => c.update());
  }
  _aerialZoom(f) {
    const c = this.aerial.controls; const cam = this.v.camera;
    const p0 = cam.position.clone(); const p1 = c.target.clone().add(p0.clone().sub(c.target).multiplyScalar(f));
    this._animate(0.4, (k) => { cam.position.lerpVectors(p0, p1, ease(k)); }, () => c.update());
  }

  _places() {
    const ul = $('.places-list');
    ul.innerHTML = this.cfg.places.map((p, i) => `<li data-id="${p.id}"><button><span class="n">${String(i + 1).padStart(2, '0')}</span><span class="t"><b>${p.name}</b><small>${p.desc}</small></span></button></li>`).join('');
    ul.addEventListener('click', (e) => { const li = e.target.closest('li'); if (!li) return; this.goToPlace(this.cfg.places.find((p) => p.id === li.dataset.id)); });
  }
  _closeDrawers() { if (matchMedia('(max-width: 760px)').matches) $('.places').classList.remove('open'); }

  help(on) { $('.help').classList.toggle('open', on); }
  toast(msg) {
    const t = $('.toast'); t.textContent = msg; t.classList.add('show');
    clearTimeout(this._tt); this._tt = setTimeout(() => t.classList.remove('show'), 2200);
  }
}

const app = new App();
window.app = app;
app.start().catch((e) => { console.error(e); $('.loader-label').textContent = 'No se pudo cargar el modelo: ' + e.message; });
