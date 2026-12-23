import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { Design } from "../shared/catalog.js";
import { Part, parts } from "../shared/engine.js";

const COLORS: Record<Part["material"], number> = { panel: 0xc9a67a, shelf: 0xdcc09a, rod: 0x8a8f98, drawer: 0xf2eee6, knob: 0x3b3f46 };
const BUDGET = 20;

interface Stats { calls: number; triangles: number; ms: number }

export function Viewer({ design, flagged }: { design: Design; flagged: number[] }) {
  const host = useRef<HTMLDivElement>(null);
  const three = useRef<{ scene: THREE.Scene; model: THREE.Group; draw: () => void; camera: THREE.PerspectiveCamera; controls: OrbitControls } | null>(null);
  const [instanced, setInstanced] = useState(true);
  const [stats, setStats] = useState<Stats>({ calls: 0, triangles: 0, ms: 0 });
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const el = host.current!;
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
    } catch {
      setFailed(true);
      return;
    }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    el.appendChild(renderer.domElement);
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0xeef1f4);
    scene.add(new THREE.HemisphereLight(0xffffff, 0x8a7a66, 2.2));
    const sun = new THREE.DirectionalLight(0xffffff, 1.4);
    sun.position.set(60, 140, 160);
    scene.add(sun);
    const model = new THREE.Group();
    scene.add(model);
    const camera = new THREE.PerspectiveCamera(35, 1, 1, 2000);
    const controls = new OrbitControls(camera, renderer.domElement);
    const draw = () => {
      const start = performance.now();
      renderer.render(scene, camera);
      const next = { calls: renderer.info.render.calls, triangles: renderer.info.render.triangles, ms: performance.now() - start };
      setStats((s) => (s.calls === next.calls && s.triangles === next.triangles ? s : next));
    };
    controls.addEventListener("change", draw);
    const resize = () => {
      const w = el.clientWidth, h = el.clientHeight;
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      draw();
    };
    const observer = new ResizeObserver(resize);
    observer.observe(el);
    three.current = { scene, model, draw, camera, controls };
    return () => {
      observer.disconnect();
      controls.dispose();
      renderer.dispose();
      renderer.domElement.remove();
      three.current = null;
    };
  }, []);

  useEffect(() => {
    const t = three.current;
    if (!t) return;
    const width = Math.max(design.wallWidth, 60);
    const aspect = (host.current!.clientWidth || 1) / (host.current!.clientHeight || 1);
    const fit = Math.max(design.height * 1.2, (width * 1.15) / aspect) / (2 * Math.tan((35 * Math.PI) / 360));
    t.camera.position.set(fit * 0.28, design.height * 0.68, fit);
    t.controls.target.set(0, design.height / 2, design.depth / 2);
    t.controls.update();
    t.draw();
  }, [design.wallWidth, design.height, design.depth]);

  useEffect(() => {
    const t = three.current;
    if (!t) return;
    const box = new THREE.BoxGeometry(1, 1, 1);
    const materials: THREE.Material[] = [];
    const material = (color: number) => {
      const m = new THREE.MeshLambertMaterial({ color });
      materials.push(m);
      return m;
    };
    const wall = new THREE.Mesh(box, material(0xdfe3e8));
    wall.position.set(0, design.height / 2 + 3, -1);
    wall.scale.set(design.wallWidth, design.height + 6, 1);
    t.model.add(wall);
    const all = parts(design);
    const matrix = (p: Part) => new THREE.Matrix4().makeScale(p.w, p.h, p.d).setPosition(p.x, p.y, p.z);
    if (instanced) {
      for (const kind of Object.keys(COLORS) as Part["material"][]) {
        const group = all.filter((p) => p.material === kind);
        if (!group.length) continue;
        const mesh = new THREE.InstancedMesh(box, material(COLORS[kind]), group.length);
        group.forEach((p, i) => mesh.setMatrixAt(i, matrix(p)));
        t.model.add(mesh);
      }
    } else {
      for (const p of all) {
        const mesh = new THREE.Mesh(box, material(COLORS[p.material]));
        mesh.applyMatrix4(matrix(p));
        t.model.add(mesh);
      }
    }
    let x = -(design.sections.reduce((n, s) => n + s.width, 0) + 0.75 * (design.sections.length + 1)) / 2 + 0.75;
    design.sections.forEach((s, i) => {
      if (flagged.includes(i)) {
        const mark = new THREE.Mesh(box, new THREE.MeshBasicMaterial({ color: 0xd9382c, transparent: true, opacity: 0.25, depthWrite: false }));
        materials.push(mark.material as THREE.Material);
        mark.position.set(x + s.width / 2, design.height / 2, design.depth / 2);
        mark.scale.set(s.width, design.height, design.depth + 1);
        t.model.add(mark);
      }
      x += s.width + 0.75;
    });
    t.draw();
    return () => {
      t.model.children.forEach((c) => c instanceof THREE.InstancedMesh && c.dispose());
      t.model.clear();
      materials.forEach((m) => m.dispose());
      box.dispose();
    };
  }, [design, instanced, flagged]);

  return (
    <div className="viewer">
      <div className="canvas" ref={host} role="img" aria-label="3D view of the closet. Drag to rotate, scroll to zoom.">
        {failed && <p className="pad">This browser cannot show 3D (WebGL is off). Price and fit checks still work.</p>}
      </div>
      <div className="perf">
        <span className={stats.calls > BUDGET ? "over" : "under"}>
          <b>{stats.calls}</b> draw calls (budget {BUDGET})
        </span>
        <span><b>{stats.triangles.toLocaleString()}</b> triangles</span>
        <label>
          <input type="checkbox" checked={instanced} onChange={(e) => setInstanced(e.target.checked)} /> Instanced rendering
        </label>
      </div>
    </div>
  );
}
