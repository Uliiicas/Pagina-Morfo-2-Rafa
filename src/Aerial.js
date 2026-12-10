// Vista aérea al estilo Google Maps 3D: arrastrar para desplazarse, clic derecho (o dos dedos)
// para girar e inclinar, rueda/pellizco para acercarse hacia el puntero.
import * as THREE from 'three';
import { MapControls } from 'three/addons/controls/MapControls.js';

export class Aerial {
  constructor(viewer) {
    this.v = viewer;
    const c = this.controls = new MapControls(viewer.camera, viewer.renderer.domElement);
    c.enableDamping = true; c.dampingFactor = 0.09;
    c.screenSpacePanning = false;          // desplazarse sobre el plano del suelo
    c.zoomToCursor = true;
    c.minDistance = 6; c.maxDistance = 1800;
    c.maxPolarAngle = 84 * Math.PI / 180;
    c.rotateSpeed = 0.6; c.zoomSpeed = 1.2; c.panSpeed = 1.0;
    c.keyPanSpeed = 30;
    c.enabled = false;
    this.enabled = false;
    this._marker();
  }

  // "persona" que marca dónde quedó el recorrido a pie y hacia dónde mira
  _marker() {
    const g = new THREE.Group();
    const mat = new THREE.MeshBasicMaterial({ color: 0xffb02e, depthTest: false, transparent: true });
    const body = new THREE.Mesh(new THREE.CapsuleGeometry(0.45, 1.1, 4, 12), mat); body.position.y = 1.0;
    const head = new THREE.Mesh(new THREE.SphereGeometry(0.38, 16, 12), mat); head.position.y = 2.25;
    const cone = new THREE.Mesh(new THREE.CircleGeometry(6, 24, -Math.PI / 5, Math.PI * 2 / 5).rotateX(-Math.PI / 2),
      new THREE.MeshBasicMaterial({ color: 0xffb02e, transparent: true, opacity: 0.35, depthTest: false, side: THREE.DoubleSide }));
    cone.position.y = 0.15;
    [body, head, cone].forEach((m) => { m.renderOrder = 20; g.add(m); });
    this.cone = cone;
    g.visible = false; this.marker = g; this.v.scene.add(g);
  }
  setMarker(pos, heading) {
    this.marker.position.copy(pos);
    this.cone.rotation.y = -heading * Math.PI / 180;
    const d = this.v.camera.position.distanceTo(pos);
    this.marker.scale.setScalar(THREE.MathUtils.clamp(d / 60, 1, 14));
  }

  enable(on) { this.enabled = on; this.controls.enabled = on; this.marker.visible = on; }
  update() { if (this.enabled) this.controls.update(); }
}
