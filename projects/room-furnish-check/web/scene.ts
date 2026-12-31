import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import type { Room, Wall } from "./data";
import { footprint, hinge, itemOf, WALK, type Piece, type Report } from "./check";

export type Scene = ReturnType<typeof makeScene>;

export function makeScene(stage: HTMLElement, labels: HTMLElement, on: { move(i: number, x: number, z: number): void; pick(i: number): void }) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  stage.prepend(renderer.domElement);
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(40, 1, 1, 3000);
  scene.add(new THREE.HemisphereLight(0xffffff, 0x8a8378, 2.2));
  const sun = new THREE.DirectionalLight(0xffffff, 1);
  sun.position.set(60, 200, 120);
  scene.add(sun);
  let room: Room, pieces: Piece[] = [], report: Report | null = null, above = false, selected = -1;
  const shell = new THREE.Group(), stuff = new THREE.Group();
  scene.add(shell, stuff);

  const ray = new THREE.Raycaster();
  const floor = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);
  let drag: { i: number; dx: number; dz: number; id: number } | null = null;
  const aim = (e: PointerEvent) => {
    const r = renderer.domElement.getBoundingClientRect();
    ray.setFromCamera(new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, 1 - ((e.clientY - r.top) / r.height) * 2), camera);
  };
  const onFloor = () => {
    const p = ray.ray.intersectPlane(floor, new THREE.Vector3());
    return p && { x: p.x + room.w / 2, z: p.z + room.d / 2 };
  };
  const canvas = renderer.domElement;
  // Registered before OrbitControls so that a press on a piece moves the piece, not the camera.
  canvas.addEventListener("pointerdown", (e) => {
    if (drag) return;
    aim(e);
    const hit = ray.intersectObjects(stuff.children, true).find((h) => h.object.userData.i !== undefined);
    if (!hit) return;
    const i: number = hit.object.userData.i, at = onFloor();
    if (!at) return;
    drag = { i, dx: pieces[i].x - at.x, dz: pieces[i].z - at.z, id: e.pointerId };
    controls.enabled = false;
    canvas.setPointerCapture(e.pointerId);
    on.pick(i);
  });
  canvas.addEventListener("pointermove", (e) => {
    if (!drag || e.pointerId !== drag.id) return;
    aim(e);
    const at = onFloor();
    if (!at) return;
    const clamp = (v: number, max: number) => Math.round(Math.min(max + 12, Math.max(-12, v)));
    on.move(drag.i, clamp(at.x + drag.dx, room.w), clamp(at.z + drag.dz, room.d));
  });
  const end = () => { drag = null; controls.enabled = true; };
  canvas.addEventListener("pointerup", end);
  canvas.addEventListener("pointercancel", end);

  const controls = new OrbitControls(camera, canvas);
  controls.enablePan = false;
  controls.enableZoom = false;
  controls.maxPolarAngle = 1.35;
  controls.addEventListener("change", () => draw());

  const mat = (color: THREE.ColorRepresentation, extra: THREE.MeshLambertMaterialParameters = {}) => new THREE.MeshLambertMaterial({ color, ...extra });
  const flat = (group: THREE.Group, x0: number, x1: number, z0: number, z1: number, y: number, m: THREE.Material) => {
    const mesh = new THREE.Mesh(new THREE.PlaneGeometry(x1 - x0, z1 - z0), m);
    mesh.rotation.x = -Math.PI / 2;
    mesh.position.set((x0 + x1 - room.w) / 2, y, (z0 + z1 - room.d) / 2);
    group.add(mesh);
  };
  // A panel on a wall faces into the room, so the walls between the camera and the room are not drawn.
  const panel = (wall: Wall, from: number, to: number, y0: number, y1: number, m: THREE.Material, inset: number) => {
    const mesh = new THREE.Mesh(new THREE.PlaneGeometry(to - from, y1 - y0), m);
    const mid = (from + to) / 2, W = room.w / 2, D = room.d / 2;
    const [x, z, turn] = wall === "back" ? [mid - W, -D + inset, 0] : wall === "front" ? [mid - W, D - inset, Math.PI]
      : wall === "left" ? [-W + inset, mid - D, Math.PI / 2] : [W - inset, mid - D, -Math.PI / 2];
    mesh.position.set(x, (y0 + y1) / 2, z);
    mesh.rotation.y = turn;
    shell.add(mesh);
  };
  const length = (w: Wall) => (w === "back" || w === "front" ? room.w : room.d);

  function build() {
    shell.clear();
    flat(shell, 0, room.w, 0, room.d, 0, mat(0xd9cdb8));
    for (const wall of ["back", "front", "left", "right"] as Wall[])
      panel(wall, 0, length(wall), 0, 72, mat(wall === "back" || wall === "front" ? 0xf1ede5 : 0xe5e0d6), 0);
    const w = room.window;
    panel(w.wall, w.at, w.at + w.width, w.sill, 66, mat(0x9fd0ea), 0.4);
    const d = room.door;
    panel(d.wall, d.at, d.at + d.width, 0, 68, mat(0x9a7b5b), 0.4);
    const [hx, hz] = hinge(room);
    const toOpen = d.hinge === "low" ? 1 : -1;
    const along = d.wall === "back" || d.wall === "front" ? [toOpen, 0] : [0, toOpen];
    const inward = { back: [0, 1], front: [0, -1], left: [1, 0], right: [-1, 0] }[d.wall];
    const points = [[hx, hz]];
    for (let k = 0; k <= 16; k++) {
      const a = (k / 16) * (Math.PI / 2);
      points.push([hx + d.width * (Math.cos(a) * along[0] + Math.sin(a) * inward[0]), hz + d.width * (Math.cos(a) * along[1] + Math.sin(a) * inward[1])]);
    }
    const shape = new THREE.Shape(points.map(([x, z]) => new THREE.Vector2(x - room.w / 2, -(z - room.d / 2))));
    const swing = new THREE.Mesh(new THREE.ShapeGeometry(shape), mat(0xe9a25c, { transparent: true, opacity: 0.55, side: THREE.DoubleSide }));
    swing.rotation.x = -Math.PI / 2;
    swing.position.y = 0.6;
    shell.add(swing);
  }

  function box(w: number, h: number, d: number, x: number, y: number, z: number, m: THREE.Material, i: number, edge: number) {
    const geo = new THREE.BoxGeometry(w, h, d);
    const mesh = new THREE.Mesh(geo, m);
    mesh.position.set(x, y + h / 2, z);
    mesh.userData.i = i;
    mesh.add(new THREE.LineSegments(new THREE.EdgesGeometry(geo), new THREE.LineBasicMaterial({ color: edge })));
    return mesh;
  }

  function show(nextPieces: Piece[], nextReport: Report | null, pick: number) {
    pieces = nextPieces; report = nextReport; selected = pick;
    stuff.traverse((o) => { if (o instanceof THREE.Mesh) o.geometry.dispose(); });
    stuff.clear();
    for (const path of report?.paths ?? [])
      for (let k = 0; k < path.length; k += 3)
        flat(stuff, path[k][0] - WALK / 2, path[k][0] + WALK / 2, path[k][1] - WALK / 2, path[k][1] + WALK / 2, 0.2, mat(0xbfdcc4));
    pieces.forEach((p, i) => {
      const item = itemOf(p), bad = !!report?.flags[i].length;
      const g = new THREE.Group();
      g.position.set(p.x - room.w / 2, 0, p.z - room.d / 2);
      g.rotation.y = (p.rot * Math.PI) / 180;
      const m = mat(item.colour, bad ? { emissive: 0x7a0b05 } : {});
      const edge = bad ? 0xb3261e : i === selected ? 0x000000 : 0x55504a;
      const { w, d, h } = item;
      if (item.kind === "sofa" || item.kind === "armchair" || item.kind === "chair" || item.kind === "bed") {
        const seat = item.kind === "bed" ? h : h * 0.5;
        const back = item.kind === "bed" ? 4 : d * 0.25;
        g.add(box(w, seat, d, 0, 0, 0, m, i, edge));
        g.add(box(w, (item.kind === "bed" ? h + 16 : h) - seat, back, 0, seat, -d / 2 + back / 2, m, i, edge));
      } else g.add(box(w, h, d, 0, 0, 0, m, i, edge));
      stuff.add(g);
      if (i === selected) {
        const r = footprint(p);
        flat(stuff, r.x0 - 3, r.x1 + 3, r.z0 - 3, r.z1 + 3, 0.4, mat(0x1d2126));
      }
    });
    draw();
  }

  function draw() {
    renderer.render(scene, camera);
    if (!room) return;
    labels.replaceChildren();
    const W = stage.clientWidth, H = stage.clientHeight;
    const tag = (text: string, cls: string, x: number, y: number, z: number) => {
      const v = new THREE.Vector3(x - room.w / 2, y, z - room.d / 2).project(camera);
      const el = document.createElement("div");
      el.className = "tag " + cls;
      el.textContent = text;
      labels.append(el);
      const half = el.offsetWidth / 2;
      el.style.left = Math.min(W - half - 2, Math.max(half + 2, ((v.x + 1) / 2) * W)) + "px";
      el.style.top = Math.max(el.offsetHeight + 2, ((1 - v.y) / 2) * H) + "px";
    };
    const at = (wall: Wall, m: number) => wall === "back" ? [m, 0] : wall === "front" ? [m, room.d] : wall === "left" ? [0, m] : [room.w, m];
    const door = at(room.door.wall, room.door.at + room.door.width / 2), win = at(room.window.wall, room.window.at + room.window.width / 2);
    tag("door swing", "plain", door[0], 2, door[1]);
    tag("window", "plain", win[0], 68, win[1]);
    const taken: [number, number][] = [];
    pieces.forEach((p, i) => {
      const flags = report?.flags[i] ?? [];
      tag(flags.length ? `${i + 1}: ${flags[0]}` : String(i + 1), flags.length ? "bad" : "", p.x, itemOf(p).h + (flags.length ? 8 : 3), p.z);
      const el = labels.lastElementChild as HTMLElement;
      let top = parseFloat(el.style.top);
      const left = parseFloat(el.style.left);
      while (taken.some(([x, y]) => Math.abs(x - left) < (flags.length ? 120 : 24) && Math.abs(y - top) < 18)) top += 18;
      taken.push([left, top]);
      el.style.top = top + "px";
    });
  }

  function aimCamera() {
    const half = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
    const span = Math.hypot(room.w, room.d) * (above ? 0.85 : 0.98);
    const dist = span / 2 / (half * Math.min(1, camera.aspect));
    controls.target.set(0, above ? 0 : 12, 0);
    const polar = above ? 0.001 : 0.62;
    camera.position.set(0, controls.target.y + Math.cos(polar) * dist, Math.sin(polar) * dist);
    controls.update();
    draw();
  }

  new ResizeObserver(() => {
    renderer.setSize(stage.clientWidth, stage.clientHeight);
    camera.aspect = stage.clientWidth / Math.max(1, stage.clientHeight);
    camera.updateProjectionMatrix();
    if (room) aimCamera();
  }).observe(stage);

  return {
    setRoom(r: Room) { room = r; above = false; build(); show([], null, -1); aimCamera(); },
    show,
    toggleAbove() { above = !above; aimCamera(); return above; },
  };
}
