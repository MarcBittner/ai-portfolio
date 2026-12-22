import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import type { Plain, Use } from "../src/doc.js";
import { SITE } from "../src/metrics.js";

export const COLORS: Record<Use, string> = { office: "#6c8ebf", residential: "#d9a15b", retail: "#69a97c", parking: "#9a9aa8" };

type Props = {
  blocks: Plain[];
  clashing: Set<string>;
  selected: string | null;
  peers: Map<string, string>;
  peerColor: string;
  onSelect: (id: string | null) => void;
  onMove: (id: string, x: number, y: number) => void;
};

export function View(props: Props) {
  const host = useRef<HTMLDivElement>(null);
  const latest = useRef(props);
  latest.current = props;
  const draw = useRef<() => void>(() => {});
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const el = host.current!;
    let renderer: THREE.WebGLRenderer;
    try { renderer = new THREE.WebGLRenderer({ antialias: true }); } catch { setFailed(true); return; }
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    el.appendChild(renderer.domElement);
    const scene = new THREE.Scene();
    scene.background = new THREE.Color("#f4f5f7");
    const camera = new THREE.PerspectiveCamera(40, 1, 1, 2000);
    scene.add(new THREE.HemisphereLight("#ffffff", "#8a8f99", 2.2));
    const sun = new THREE.DirectionalLight("#ffffff", 1.4);
    sun.position.set(60, 100, 40);
    scene.add(sun);
    const ground = new THREE.Mesh(new THREE.PlaneGeometry(SITE.w, SITE.d), new THREE.MeshBasicMaterial({ color: "#e3e6ea" }));
    ground.rotation.x = -Math.PI / 2;
    ground.position.y = -0.1;
    scene.add(ground, new THREE.GridHelper(SITE.w, 24, "#c5cad3", "#d5d9e0"));
    const meshes = new THREE.Group();
    scene.add(meshes);
    const box = new THREE.BoxGeometry(1, 1, 1);
    const edges = new THREE.EdgesGeometry(box);
    let angle = 0.5, tilt = 0.75, dist = 195;

    const render = () => {
      const p = latest.current;
      meshes.children.forEach((m) => ((m as THREE.Mesh).material as THREE.Material).dispose());
      meshes.children.forEach((m) => m.children.forEach((c) => ((c as THREE.LineSegments).material as THREE.Material).dispose()));
      meshes.clear();
      const marked = new Map([...p.peers.values()].map((id) => [id, p.peerColor]));
      for (const b of p.blocks) {
        const h = b.floors * SITE.floorHeight;
        const mesh = new THREE.Mesh(box, new THREE.MeshLambertMaterial({ color: p.clashing.has(b.id) ? "#d9534f" : COLORS[b.use] }));
        mesh.scale.set(b.size.w, h, b.size.d);
        mesh.position.set(b.pos.x, h / 2, b.pos.y);
        mesh.userData.id = b.id;
        const outline = p.selected === b.id ? "#111111" : marked.get(b.id);
        mesh.add(new THREE.LineSegments(edges, new THREE.LineBasicMaterial({ color: outline ?? "#ffffff" })));
        if (outline) mesh.children[0].scale.setScalar(1.04);
        meshes.add(mesh);
      }
      camera.position.set(dist * Math.sin(angle) * Math.cos(tilt), dist * Math.sin(tilt), dist * Math.cos(angle) * Math.cos(tilt));
      camera.lookAt(0, -4, 8);
      renderer.render(scene, camera);
    };
    draw.current = render;
    const resize = () => {
      const w = el.clientWidth, h = el.clientHeight;
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      camera.fov = w / h < 1.3 ? 52 : 40;
      camera.updateProjectionMatrix();
      render();
    };
    const observer = new ResizeObserver(resize);
    observer.observe(el);

    const ray = new THREE.Raycaster();
    const floor = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);
    let drag: { mesh: THREE.Object3D | null; x: number; y: number; dx: number; dz: number; moved: boolean } | null = null;
    const point = (e: PointerEvent) => {
      const r = renderer.domElement.getBoundingClientRect();
      ray.setFromCamera(new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1), camera);
      return ray.ray.intersectPlane(floor, new THREE.Vector3());
    };
    const down = (e: PointerEvent) => {
      const at = point(e);
      const hit = ray.intersectObjects(meshes.children, false)[0]?.object ?? null;
      drag = { mesh: hit, x: e.clientX, y: e.clientY, dx: hit && at ? hit.position.x - at.x : 0, dz: hit && at ? hit.position.z - at.z : 0, moved: false };
      renderer.domElement.setPointerCapture(e.pointerId);
    };
    const move = (e: PointerEvent) => {
      if (!drag) return;
      if (!drag.moved && Math.hypot(e.clientX - drag.x, e.clientY - drag.y) < 4) return;
      drag.moved = true;
      if (drag.mesh) {
        const at = point(e);
        if (!at) return;
        drag.mesh.position.x = Math.max(-80, Math.min(80, Math.round(at.x + drag.dx)));
        drag.mesh.position.z = Math.max(-60, Math.min(60, Math.round(at.z + drag.dz)));
        renderer.render(scene, camera);
      } else {
        angle -= (e.clientX - drag.x) * 0.008;
        tilt = Math.max(0.15, Math.min(1.45, tilt + (e.clientY - drag.y) * 0.006));
        drag.x = e.clientX;
        drag.y = e.clientY;
        render();
      }
    };
    const up = () => {
      if (!drag) return;
      const { mesh, moved } = drag;
      drag = null;
      if (!moved) latest.current.onSelect(mesh?.userData.id ?? null);
      else if (mesh) {
        latest.current.onSelect(mesh.userData.id);
        latest.current.onMove(mesh.userData.id, mesh.position.x, mesh.position.z);
      }
    };
    const wheel = (e: WheelEvent) => {
      if (!e.ctrlKey && !e.shiftKey) return;
      e.preventDefault();
      dist = Math.max(80, Math.min(400, dist + Math.sign(e.deltaY || e.deltaX) * 12));
      render();
    };
    const c = renderer.domElement;
    c.addEventListener("pointerdown", down);
    c.addEventListener("pointermove", move);
    c.addEventListener("pointerup", up);
    c.addEventListener("pointercancel", up);
    c.addEventListener("wheel", wheel, { passive: false });
    resize();
    return () => { observer.disconnect(); renderer.dispose(); c.remove(); };
  }, []);

  useEffect(() => draw.current());

  return <div className="view" ref={host}>{failed && <p className="note">This browser has no WebGL, so the 3D view is off. The block list and fields still work.</p>}</div>;
}
