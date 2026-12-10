// Mapa de materiales del GLB visto desde arriba (0,35 m/px), para pipeline/ground_mask.py.
// Requiere el sitio servido en http://localhost:8765 y Playwright. Uso: node pipeline/ground_idmap.cjs idmap.png
const { chromium } = require('playwright'); const fs=require('fs');
(async () => {
  const b = await chromium.launch({ args: ['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'] });
  const p = await b.newPage({ viewport: { width: 800, height: 500 } });
  p.on('pageerror', e => console.log('PAGEERR', e.message));
  await p.goto('http://localhost:8765/?shot=1#p=san_expedito&m=aereo');
  await p.waitForFunction(() => window.__done, null, { timeout: 400000 });
  const r = await p.evaluate(async () => {
    const T = await import('./node_modules/three/build/three.module.js');
    const v = app.v; const res = 0.35;
    const x0=-640,x1=670,z0=-530,z1=390; const W=Math.round((x1-x0)/res), H=Math.round((z1-z0)/res);
    const cat = (n) => n==='Hierba - Marrón'||n==='Hierba - Marrón #2' ? 0xff0000 : n==='[Concrete Scored Jointless]' ? 0x00ff00 : n==='Pavimento - Asfalto Oscuro' ? 0x0000ff : n==='Glass_Sky Reflection_01' ? 0x00ffff : n==='[Asphalt New]' ? 0xff00ff : 0xffffff;
    const scene = new T.Scene(); scene.background = new T.Color(0);
    v.model.traverse(o => { if (!o.isMesh) return; const n = v.originals.get(o).name || '(none)'; if (n==='(none)') { o.visible=false; return; }
      const m = new T.MeshBasicMaterial({ color: cat(n), side: 2 }); if (cat(n)===0xff0000) { m.polygonOffset=true; m.polygonOffsetFactor=1.5; m.polygonOffsetUnits=2; } o.material = m; });
    v.model.updateMatrixWorld(true);
    const parent = v.model.parent; scene.add(v.model);
    // ortho camera looking down; image x = world x, image y = world z
    const cam = new T.OrthographicCamera(x0, x1, -z0, -z1, 1, 2000); cam.position.set(0, 900, 0); cam.up.set(0,0,-1); cam.lookAt(0,0,0);
    // with up=(0,0,-1): screen-right = +x, screen-up = -z  → top = -z ... set frustum accordingly
    cam.left=x0; cam.right=x1; cam.top=-z0; cam.bottom=-z1; cam.updateProjectionMatrix();
    const rt = new T.WebGLRenderTarget(W, H); const r = v.renderer; const prev = r.getRenderTarget();
    const pr=r.getPixelRatio(); r.setRenderTarget(rt); r.render(scene, cam);
    const buf = new Uint8Array(W*H*4); r.readRenderTargetPixels(rt, 0, 0, W, H, buf); r.setRenderTarget(prev);
    parent.add(v.model);
    const c = document.createElement('canvas'); c.width=W; c.height=H; const ctx=c.getContext('2d'); const id=ctx.createImageData(W,H);
    for (let y=0;y<H;y++) id.data.set(buf.subarray((H-1-y)*W*4,(H-y)*W*4), y*W*4);
    ctx.putImageData(id,0,0); return { W,H,x0,z0,res, url: c.toDataURL('image/png') };
  });
  fs.writeFileSync(process.argv[2] || 'idmap.png', Buffer.from(r.url.split(',')[1],'base64'));
  console.log(r.W,r.H,r.x0,r.z0,r.res);
  await b.close();
})();
