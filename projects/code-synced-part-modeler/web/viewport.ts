import * as THREE from "three";
import type { Solid } from "../src/lang";

const COLOR = { box: 0x8fa9c9, cylinder: 0xb9c6d8, hole: 0x1c2430 } as const;
const SELECTED = 0xff9d2e;

export class Viewport {
  private renderer: THREE.WebGLRenderer;
  private scene = new THREE.Scene();
  private camera = new THREE.PerspectiveCamera(35, 1, 1, 5000);
  private meshes = new Map<string, { mesh: THREE.Mesh<THREE.BufferGeometry, THREE.MeshStandardMaterial>; key: string; shape: Solid["shape"] }>();
  private angle = -1.1;
  private tilt = 0.75;
  private distance = 210;
  private selected: string | undefined;
  private observer: ResizeObserver;

  constructor(private canvas: HTMLCanvasElement, onPick: (id: string | undefined) => void) {
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    this.camera.up.set(0, 0, 1);
    this.scene.background = new THREE.Color(0x10151d);
    this.scene.add(new THREE.HemisphereLight(0xffffff, 0x334455, 2.2));
    const sun = new THREE.DirectionalLight(0xffffff, 1.4);
    sun.position.set(60, -80, 140);
    this.scene.add(sun);
    const grid = new THREE.GridHelper(240, 24, 0x2c3a4d, 0x1d2735);
    grid.rotation.x = Math.PI / 2;
    this.scene.add(grid);

    let start: { x: number; y: number } | undefined;
    let moved = 0;
    canvas.onpointerdown = (e) => { start = { x: e.clientX, y: e.clientY }; moved = 0; canvas.setPointerCapture(e.pointerId); };
    canvas.onpointermove = (e) => {
      if (!start) return;
      const dx = e.clientX - start.x, dy = e.clientY - start.y;
      moved += Math.abs(dx) + Math.abs(dy);
      start = { x: e.clientX, y: e.clientY };
      this.angle -= dx * 0.01;
      this.tilt = Math.min(1.45, Math.max(0.1, this.tilt + dy * 0.01));
      this.draw();
    };
    canvas.onpointerup = (e) => {
      start = undefined;
      if (moved > 4) return;
      const r = canvas.getBoundingClientRect();
      const point = new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
      const ray = new THREE.Raycaster();
      ray.setFromCamera(point, this.camera);
      const hit = ray.intersectObjects([...this.meshes.values()].map((m) => m.mesh), false)[0];
      onPick(hit?.object.name);
    };
    this.observer = new ResizeObserver(() => this.draw());
    this.observer.observe(canvas);
  }

  // Only shapes whose values changed get new geometry.
  update(solids: Solid[]): { rebuilt: number; reused: number } {
    let rebuilt = 0, reused = 0;
    const seen = new Set<string>();
    for (const s of solids) {
      seen.add(s.id);
      const key = JSON.stringify(s);
      const old = this.meshes.get(s.id);
      if (old?.key === key) { reused++; continue; }
      if (old) this.remove(s.id);
      const geometry = s.shape === "box"
        ? new THREE.BoxGeometry(s.width, s.depth, s.height)
        : new THREE.CylinderGeometry(s.radius, s.radius, s.height, 48).rotateX(Math.PI / 2);
      const mesh = new THREE.Mesh(geometry, new THREE.MeshStandardMaterial({ roughness: 0.55, metalness: 0.25 }));
      mesh.name = s.id;
      mesh.position.set(s.x, s.y, s.z + s.height / 2);
      mesh.add(new THREE.LineSegments(new THREE.EdgesGeometry(geometry, 30), new THREE.LineBasicMaterial({ color: 0x0b0f15 })));
      this.scene.add(mesh);
      this.meshes.set(s.id, { mesh, key, shape: s.shape });
      rebuilt++;
    }
    for (const id of [...this.meshes.keys()]) if (!seen.has(id)) this.remove(id);
    this.draw();
    return { rebuilt, reused };
  }

  select(id: string | undefined) {
    this.selected = id;
    this.draw();
  }

  private remove(id: string) {
    const { mesh } = this.meshes.get(id)!;
    this.scene.remove(mesh);
    for (const child of mesh.children as THREE.LineSegments[]) {
      child.geometry.dispose();
      (child.material as THREE.Material).dispose();
    }
    mesh.geometry.dispose();
    mesh.material.dispose();
    this.meshes.delete(id);
  }

  private draw() {
    const { clientWidth: w, clientHeight: h } = this.canvas;
    if (!w || !h) return;
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    const flat = Math.cos(this.tilt) * this.distance;
    this.camera.position.set(Math.cos(this.angle) * flat, Math.sin(this.angle) * flat, Math.sin(this.tilt) * this.distance);
    this.camera.lookAt(0, 0, 10);
    for (const [id, m] of this.meshes) m.mesh.material.color.setHex(id === this.selected ? SELECTED : COLOR[m.shape]);
    this.renderer.render(this.scene, this.camera);
  }

  dispose() {
    this.observer.disconnect();
    this.renderer.dispose();
  }
}
