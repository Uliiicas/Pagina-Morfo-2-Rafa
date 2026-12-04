// Texture cache with progressive (low -> high resolution) loading, LRU eviction and GPU disposal.
import * as THREE from 'three';

export class ResourceCache {
  constructor({ renderer, maxTextures = 6 } = {}) {
    this.renderer = renderer;
    this.maxTextures = maxTextures;
    this.loader = new THREE.TextureLoader();
    this.entries = new Map(); // url -> {promise, texture, used}
  }

  _prepare(tex) {
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.mapping = THREE.EquirectangularReflectionMapping;
    tex.minFilter = THREE.LinearMipmapLinearFilter;
    tex.magFilter = THREE.LinearFilter;
    tex.generateMipmaps = true;
    if (this.renderer) tex.anisotropy = Math.min(8, this.renderer.capabilities.getMaxAnisotropy());
    return tex;
  }

  load(url, onProgress) {
    let e = this.entries.get(url);
    if (e) { e.used = performance.now(); return e.promise; }
    e = { used: performance.now(), texture: null };
    e.promise = new Promise((resolve, reject) => {
      // fetch with progress so the loading screen can show real progress
      fetch(url).then(async (res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status} ${url}`);
        const total = +res.headers.get('Content-Length') || 0;
        const reader = res.body ? res.body.getReader() : null;
        let blob;
        if (reader && total) {
          const chunks = []; let got = 0;
          for (;;) {
            const { done, value } = await reader.read();
            if (done) break;
            chunks.push(value); got += value.length;
            onProgress && onProgress(got / total);
          }
          blob = new Blob(chunks);
        } else {
          blob = await res.blob();
        }
        const objUrl = URL.createObjectURL(blob);
        this.loader.load(objUrl, (tex) => {
          URL.revokeObjectURL(objUrl);
          e.texture = this._prepare(tex);
          resolve(e.texture);
        }, undefined, reject);
      }).catch(reject);
    });
    this.entries.set(url, e);
    this._evict();
    return e.promise;
  }

  has(url) { const e = this.entries.get(url); return !!(e && e.texture); }

  // keep the cache small: dispose least recently used textures (never the pinned ones)
  _evict(pinned = new Set()) {
    if (this.entries.size <= this.maxTextures) return;
    const list = [...this.entries.entries()].filter(([u, e]) => e.texture && !pinned.has(u))
      .sort((a, b) => a[1].used - b[1].used);
    while (this.entries.size > this.maxTextures && list.length) {
      const [u, e] = list.shift();
      e.texture.dispose();
      this.entries.delete(u);
    }
  }

  pin(urls) { this._evict(new Set(urls)); }
}
