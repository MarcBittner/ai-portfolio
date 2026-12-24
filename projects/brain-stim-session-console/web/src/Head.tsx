import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { position } from "./view";

const COLOR = { good: 0x1f9d55, warn: 0xd97706, bad: 0xd12f2f };
// Millimetres to scene units, drawn three times larger so a few millimetres can be seen.
const MM = 0.01 * 3;
const SCALE = new THREE.Vector3(0.8, 1, 0.95);

const normal = new THREE.Vector3(0.52, 0.66, 0.54).normalize();
const target = normal.clone().multiply(SCALE);
const out = new THREE.Vector3(target.x / SCALE.x ** 2, target.y / SCALE.y ** 2, target.z / SCALE.z ** 2).normalize();
const forward = new THREE.Vector3(0, 0, 1).addScaledVector(out, -out.z).normalize();
const up = new THREE.Vector3(0, 1, 0).addScaledVector(out, -out.y).normalize();

function scene3d() {
  const scene = new THREE.Scene();
  const skin = new THREE.MeshStandardMaterial({ color: 0xd9c2b0, roughness: 0.85 });
  const add = (geometry: THREE.BufferGeometry, material: THREE.Material, x = 0, y = 0, z = 0) => {
    const mesh = new THREE.Mesh(geometry, material);
    mesh.position.set(x, y, z);
    scene.add(mesh);
    return mesh;
  };
  add(new THREE.SphereGeometry(1, 48, 32), skin).scale.copy(SCALE);
  add(new THREE.ConeGeometry(0.13, 0.32, 16), skin, 0, -0.12, 0.98).rotation.x = Math.PI / 2;
  for (const side of [-1, 1]) add(new THREE.SphereGeometry(0.2, 16, 12), skin, side * 0.8, -0.1, 0).scale.set(0.35, 1, 0.65);
  add(new THREE.CylinderGeometry(0.36, 0.42, 0.6, 24), skin, 0, -1.05, -0.12);
  for (const side of [-1, 1]) add(new THREE.SphereGeometry(0.07, 12, 10), new THREE.MeshStandardMaterial({ color: 0x3b4252 }), side * 0.26, 0.12, 0.9);

  // Cap grid lines.
  const line = new THREE.LineBasicMaterial({ color: 0x64748b, transparent: true, opacity: 0.45 });
  const ring = (at: (a: number) => THREE.Vector3, from: number, to: number) => {
    const pts = Array.from({ length: 61 }, (_, i) => at(from + ((to - from) * i) / 60).multiply(SCALE).multiplyScalar(1.006));
    scene.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), line));
  };
  for (const lat of [0.25, 0.65, 1.05]) ring((a) => new THREE.Vector3(Math.cos(lat) * Math.sin(a), Math.sin(lat), Math.cos(lat) * Math.cos(a)), 0, Math.PI * 2);
  for (const lon of [-1.2, -0.6, 0, 0.6, 1.2]) ring((a) => new THREE.Vector3(Math.cos(a) * Math.sin(lon), Math.sin(a), Math.cos(a) * Math.cos(lon)), 0.25, Math.PI - 0.25);

  const spot = add(new THREE.TorusGeometry(0.09, 0.022, 8, 32), new THREE.MeshBasicMaterial({ color: 0x2563eb }));
  spot.position.copy(target).addScaledVector(out, 0.015);
  spot.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), out);

  const coil = new THREE.Group();
  const body = new THREE.MeshStandardMaterial({ color: COLOR.good, roughness: 0.4 });
  for (const side of [-1, 1]) {
    const loop = new THREE.Mesh(new THREE.TorusGeometry(0.17, 0.045, 12, 40), body);
    loop.position.x = side * 0.17;
    coil.add(loop);
  }
  const handle = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.55, 12), body);
  handle.position.y = -0.38;
  coil.add(handle);
  scene.add(coil);

  scene.add(new THREE.HemisphereLight(0xffffff, 0x475569, 2.2));
  const sun = new THREE.DirectionalLight(0xffffff, 1.2);
  sun.position.set(2, 3, 4);
  scene.add(sun);
  return { scene, coil, body };
}

export function Head({ x, y, tilt, offset }: { x: number; y: number; tilt: number; offset: number }) {
  const host = useRef<HTMLDivElement>(null);
  const world = useRef<{ coil: THREE.Group; body: THREE.MeshStandardMaterial; draw: () => void } | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const el = host.current!;
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    } catch {
      setFailed(true);
      return;
    }
    const { scene, coil, body } = scene3d();
    const camera = new THREE.PerspectiveCamera(35, 1, 0.1, 50);
    camera.position.set(3.1, 1.7, 3.3);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    el.appendChild(renderer.domElement);
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableZoom = false;
    controls.enablePan = false;
    const draw = () => renderer.render(scene, camera);
    controls.addEventListener("change", draw);
    const resize = () => {
      const size = el.clientWidth;
      if (!size) return;
      renderer.setSize(size, size * 0.8);
      camera.aspect = 1.25;
      camera.updateProjectionMatrix();
      controls.update();
      draw();
    };
    const observer = new ResizeObserver(resize);
    observer.observe(el);
    resize();
    world.current = { coil, body, draw };
    return () => {
      observer.disconnect();
      controls.dispose();
      renderer.dispose();
      renderer.domElement.remove();
      world.current = null;
    };
  }, []);

  useEffect(() => {
    const w = world.current;
    if (!w) return;
    w.coil.position.copy(target).addScaledVector(out, 0.14).addScaledVector(forward, x * MM).addScaledVector(up, y * MM);
    w.coil.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), out);
    w.coil.rotateX((tilt * Math.PI) / 180);
    w.body.color.setHex(COLOR[position(offset, tilt)]);
    w.draw();
  }, [x, y, tilt, offset]);

  return (
    <figure className="head">
      <div ref={host} className="canvas" aria-label="3D head with the coil and the target" />
      <figcaption>{failed ? "3D view needs WebGL. Use the target view." : "Blue ring: target over the left front of the head. Drag to rotate. Offsets drawn 3× larger."}</figcaption>
    </figure>
  );
}
