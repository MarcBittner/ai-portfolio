import * as THREE from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import { toCreasedNormals } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import tokens from "../tokens.json";
import { brushed, draw, leather, random, rings } from "./textures";

export const W = 2.2, H = 1.4, D = 0.66;
const DIAL = new THREE.Vector3(0.62, 0.84, D / 2);

function roundedRect<T extends THREE.Path>(path: T, w: number, h: number, r: number, cx = 0, cy = 0): T {
  const x = cx - w / 2, y = cy - h / 2;
  path.moveTo(x + r, y);
  path.lineTo(x + w - r, y);
  path.absarc(x + w - r, y + r, r, -Math.PI / 2, 0, false);
  path.lineTo(x + w, y + h - r);
  path.absarc(x + w - r, y + h - r, r, 0, Math.PI / 2, false);
  path.lineTo(x + r, y + h);
  path.absarc(x + r, y + h - r, r, Math.PI / 2, Math.PI, false);
  path.lineTo(x, y + r);
  path.absarc(x + r, y + r, r, Math.PI, Math.PI * 1.5, false);
  return path;
}

/** A slab with rounded corners and softened edges, from z0 to z0 + depth. */
function slab(shape: THREE.Shape, z0: number, depth: number, bevel: number) {
  const geometry = new THREE.ExtrudeGeometry(shape, {
    depth: depth - 2 * bevel,
    bevelThickness: bevel,
    bevelSize: bevel,
    bevelOffset: -bevel,
    bevelSegments: 4,
    curveSegments: 20,
  });
  geometry.translate(0, 0, z0 + bevel);
  return toCreasedNormals(geometry, Math.PI / 4.5);
}

function mesh(geometry: THREE.BufferGeometry, material: THREE.Material, parent: THREE.Object3D, x = 0, y = 0, z = 0) {
  const m = new THREE.Mesh(geometry, material);
  m.position.set(x, y, z);
  m.castShadow = m.receiveShadow = true;
  parent.add(m);
  return m;
}

export interface Part { key: string; group: THREE.Group; out: THREE.Vector3; anchor: THREE.Vector3; lift: number }

export function buildRadio() {
  const streaks = brushed(3);
  streaks.repeat.set(0.7, 1.4);
  const metal = (color: string, roughness: number, extra: THREE.MeshPhysicalMaterialParameters = {}) =>
    new THREE.MeshPhysicalMaterial({ color, metalness: 1, roughness, roughnessMap: streaks, anisotropy: 0.55, ...extra });
  const aluminum = metal(tokens.material.aluminum, 0.46, { bumpMap: streaks, bumpScale: 0.25 });
  const plate = metal(tokens.material.aluminum, 0.52, { bumpMap: streaks, bumpScale: 0.35 });
  const polished = metal(tokens.material.dial, 0.24, { roughnessMap: null, anisotropy: 0.2 });
  const ringMap = rings();
  const face = metal(tokens.material.dial, 0.42, { roughnessMap: ringMap, anisotropy: 0.3, bumpMap: ringMap, bumpScale: 0.3 });
  const band = metal(tokens.material.band, 0.55, { bumpMap: streaks, bumpScale: 0.25 });
  const dark = new THREE.MeshStandardMaterial({ color: "#0b0b0c", roughness: 0.8 });
  const graphite = new THREE.MeshStandardMaterial({ color: "#2b2b2d", roughness: 0.45, metalness: 0.6 });
  const accent = new THREE.MeshStandardMaterial({ color: tokens.color.accent, roughness: 0.4, emissive: tokens.color.accent, emissiveIntensity: 0.25 });

  const radio = new THREE.Group();
  const group = () => {
    const g = new THREE.Group();
    radio.add(g);
    return g;
  };
  const shell = group(), front = group(), speaker = group(), dial = group(), board = group(), battery = group();

  // Shell: a ring with a back plate, so the front can come off.
  const outline = () => roundedRect(new THREE.Shape(), W, H, 0.22, 0, H / 2);
  const ring = outline();
  ring.holes.push(roundedRect(new THREE.Path(), W - 0.14, H - 0.14, 0.16, 0, H / 2));
  mesh(slab(ring, -D / 2 + 0.1, D - 0.19, 0.012), band, shell);
  mesh(slab(outline(), -D / 2, 0.11, 0.04), aluminum, shell);

  mesh(slab(roundedRect(new THREE.Shape(), W, H, 0.22, 0, H / 2), D / 2 - 0.085, 0.085, 0.032), plate, front);

  // Drilled holes: a dark bore and a chamfer that catches the light, both as instances.
  const holes: [number, number][] = [];
  const pitch = 0.064, gw = 1.12, gh = 0.98, gx = -0.34, gy = H / 2;
  for (let row = 0, y = -gh / 2; y <= gh / 2 + 1e-6; row++, y += pitch * 0.866) {
    for (let x = -gw / 2 + (row % 2) * (pitch / 2); x <= gw / 2 + 1e-6; x += pitch) {
      const ex = Math.max(0, Math.abs(x) - (gw / 2 - 0.2)), ey = Math.max(0, Math.abs(y) - (gh / 2 - 0.2));
      if (Math.hypot(ex, ey) <= 0.2) holes.push([gx + x, gy + y]);
    }
  }
  const bore = new THREE.InstancedMesh(new THREE.CircleGeometry(0.0195, 20), dark, holes.length);
  const chamfer = new THREE.InstancedMesh(new THREE.RingGeometry(0.019, 0.0248, 20), polished, holes.length);
  {
    const normals = chamfer.geometry.getAttribute("normal"), positions = chamfer.geometry.getAttribute("position");
    for (let i = 0; i < normals.count; i++) {
      const x = positions.getX(i), y = positions.getY(i), l = Math.hypot(x, y);
      const n = new THREE.Vector3((-x / l) * 0.65, (-y / l) * 0.65, 0.76).normalize();
      normals.setXYZ(i, n.x, n.y, n.z);
    }
  }
  const spot = new THREE.Matrix4();
  holes.forEach(([x, y], i) => {
    bore.setMatrixAt(i, spot.makeTranslation(x, y, D / 2 + 0.0012));
    chamfer.setMatrixAt(i, spot.makeTranslation(x, y, D / 2 + 0.0018));
  });
  front.add(bore, chamfer);

  const wordmark = draw(512, 128, (g) => {
    g.fillStyle = "#1c1b19";
    g.font = "400 76px OmbrelSerif, Georgia, serif";
    g.textAlign = "center";
    g.textBaseline = "middle";
    g.fillText("ombrel", 256, 64);
  }, true);
  const mark = new THREE.Mesh(new THREE.PlaneGeometry(0.46, 0.115), new THREE.MeshStandardMaterial({ map: wordmark, transparent: true, roughness: 0.6 }));
  mark.position.set(DIAL.x, 0.28, D / 2 + 0.002);
  front.add(mark);

  // The dial: one machined piece with fine ridges.
  const collar = mesh(new THREE.TorusGeometry(0.322, 0.012, 12, 96), polished, front, DIAL.x, DIAL.y, D / 2);
  collar.castShadow = false;
  mesh(new THREE.CircleGeometry(0.322, 64), dark, front, DIAL.x, DIAL.y, D / 2 + 0.001).castShadow = false;
  const R = 0.275, T = 0.15, teeth = 110;
  const knurl = new THREE.CylinderGeometry(R, R, T, teeth * 6, 1, true);
  const p = knurl.getAttribute("position");
  for (let i = 0; i < p.count; i++) {
    const a = Math.atan2(p.getZ(i), p.getX(i));
    const s = 1 + 0.018 * Math.max(-0.6, Math.min(0.6, Math.sin(a * teeth) * 1.4));
    p.setXYZ(i, p.getX(i) * s, p.getY(i), p.getZ(i) * s);
  }
  knurl.computeVertexNormals();
  const knob = new THREE.Group();
  knob.position.set(DIAL.x, DIAL.y, D / 2 + 0.02);
  knob.rotation.x = Math.PI / 2;
  dial.add(knob);
  mesh(knurl, polished, knob, 0, T / 2, 0);
  const edge = [[R - 0.002, T], [R - 0.022, T + 0.022], [R - 0.05, T + 0.025], [0, T + 0.025]].map(([x, y]) => new THREE.Vector2(x, y));
  mesh(new THREE.LatheGeometry(edge.slice(0, 3), 128), polished, knob);
  const top = mesh(new THREE.CircleGeometry(R - 0.05, 128), face, knob, 0, T + 0.025, 0);
  top.rotation.x = -Math.PI / 2;
  mesh(new THREE.CapsuleGeometry(0.013, 0.07, 6, 12), accent, knob, 0, T + 0.027, -0.16).rotation.x = Math.PI / 2;
  mesh(new THREE.CylinderGeometry(0.06, 0.06, 0.2, 32), graphite, knob, 0, -0.08, 0);

  // Inside.
  const cone = [[0.08, -0.13], [0.11, -0.125], [0.3, 0], [0.33, 0.015], [0.355, 0]].map(([x, y]) => new THREE.Vector2(x, y));
  const speakerAt = new THREE.Group();
  speakerAt.position.set(-0.36, H / 2, 0.13);
  speakerAt.rotation.x = Math.PI / 2;
  speaker.add(speakerAt);
  const paper = new THREE.MeshStandardMaterial({ color: "#6b675f", roughness: 0.75, side: THREE.DoubleSide });
  mesh(new THREE.LatheGeometry(cone, 64), paper, speakerAt);
  mesh(new THREE.TorusGeometry(0.37, 0.022, 12, 72), graphite, speakerAt).rotation.x = Math.PI / 2;
  mesh(new THREE.SphereGeometry(0.1, 32, 16, 0, Math.PI * 2, 0, Math.PI / 2.4), graphite, speakerAt, 0, -0.17, 0);
  mesh(new THREE.CylinderGeometry(0.17, 0.17, 0.09, 48), polished, speakerAt, 0, -0.17, 0);

  const pcb = new THREE.MeshStandardMaterial({ color: "#35604f", roughness: 0.5 });
  const copper = new THREE.MeshStandardMaterial({ color: "#b78a5b", metalness: 1, roughness: 0.4 });
  mesh(new RoundedBoxGeometry(0.72, 0.62, 0.03, 3, 0.012), pcb, board, 0.56, 0.86, -0.05);
  const r = random(41);
  for (let i = 0; i < 26; i++) {
    const w = 0.03 + r() * 0.05;
    mesh(new THREE.BoxGeometry(w, w * (0.4 + r() * 0.5), 0.022), i % 4 ? graphite : copper, board, 0.26 + r() * 0.6, 0.6 + r() * 0.5, -0.028);
  }
  mesh(new THREE.BoxGeometry(0.17, 0.17, 0.04), graphite, board, 0.52, 0.86, -0.02);
  for (let i = 0; i < 5; i++) mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.08, 24), polished, board, 0.28 + i * 0.07, 1.1, 0.005).rotation.x = Math.PI / 2;
  for (let i = 0; i < 7; i++) mesh(new THREE.TorusGeometry(0.05, 0.009, 8, 32), copper, board, 0.74 + i * 0.02, 0.68, 0.01).rotation.y = Math.PI / 2;

  const wrap = new THREE.MeshStandardMaterial({ color: "#3d4147", roughness: 0.4, metalness: 0.3 });
  for (const y of [0.22, 0.44]) {
    mesh(new THREE.CylinderGeometry(0.1, 0.1, 0.95, 40), wrap, battery, -0.05, y, -0.08).rotation.z = Math.PI / 2;
    for (const x of [-0.54, 0.44]) mesh(new THREE.CylinderGeometry(0.103, 0.103, 0.04, 40), polished, battery, x, y, -0.08).rotation.z = Math.PI / 2;
  }

  // Sides and back.
  for (const x of [-W / 2, W / 2]) {
    const stud = mesh(new THREE.CylinderGeometry(0.062, 0.068, 0.075, 40), polished, shell, x + Math.sign(x) * 0.028, 1.0, 0);
    stud.rotation.z = Math.PI / 2;
    mesh(new THREE.CylinderGeometry(0.024, 0.024, 0.085, 6), graphite, shell, x + Math.sign(x) * 0.03, 1.0, 0).rotation.z = Math.PI / 2;
  }
  mesh(new RoundedBoxGeometry(0.02, 0.07, 0.17, 3, 0.009), dark, shell, -W / 2, 0.34, 0);
  mesh(new RoundedBoxGeometry(0.03, 0.04, 0.12, 2, 0.008), graphite, shell, -W / 2, 0.34, 0);
  for (let i = 0; i < 9; i++) mesh(new THREE.CircleGeometry(0.018, 16), dark, shell, W / 2 + 0.0015, 0.28 + (i % 3) * 0.07, -0.07 + Math.floor(i / 3) * 0.07).rotation.y = Math.PI / 2;

  const back = -D / 2;
  for (const x of [-0.9, 0.9]) {
    for (const y of [0.18, H - 0.24]) {
      mesh(new THREE.CylinderGeometry(0.045, 0.045, 0.014, 32), polished, shell, x, y, back - 0.004).rotation.x = Math.PI / 2;
      mesh(new THREE.BoxGeometry(0.052, 0.01, 0.006), dark, shell, x, y, back - 0.013).rotation.z = x * y * 3;
    }
  }
  const label = draw(1024, 512, (g) => {
    g.fillStyle = "#1c1b19";
    g.textAlign = "center";
    g.font = "400 84px OmbrelSerif, Georgia, serif";
    g.fillText("ombrel", 512, 200);
    g.font = "400 34px OmbrelSans, system-ui, sans-serif";
    g.fillText("FM  ·  Bluetooth  ·  USB-C", 512, 290);
    g.fillText("88 – 108 MHz", 512, 340);
  }, true);
  const print = new THREE.Mesh(new THREE.PlaneGeometry(1.1, 0.55), new THREE.MeshStandardMaterial({ map: label, transparent: true }));
  print.position.set(0, 0.62, back - 0.002);
  print.rotation.y = Math.PI;
  shell.add(print);
  const aerial = mesh(new THREE.CylinderGeometry(0.028, 0.028, 1.35, 24), polished, shell, -0.05, H - 0.17, back - 0.035);
  aerial.rotation.z = Math.PI / 2;
  mesh(new THREE.SphereGeometry(0.042, 24, 16), polished, shell, -0.74, H - 0.17, back - 0.035);
  mesh(new RoundedBoxGeometry(0.14, 0.11, 0.07, 3, 0.02), graphite, shell, 0.65, H - 0.17, back - 0.02);

  mesh(new RoundedBoxGeometry(0.2, 0.05, 0.13, 3, 0.022), graphite, shell, -0.4, H, 0.02);
  mesh(new THREE.CylinderGeometry(0.06, 0.06, 0.04, 32), polished, shell, 0.35, H, 0.02);
  for (const x of [-0.75, 0.75]) mesh(new THREE.CylinderGeometry(0.1, 0.11, 0.05, 32), dark, shell, x, -0.012, 0.02);

  strap(shell, polished);

  const parts: Part[] = [
    { key: "part.front", group: front, out: new THREE.Vector3(0, 0, 0.85), anchor: new THREE.Vector3(-0.75, H - 0.08, D / 2), lift: 1 },
    { key: "part.speaker", group: speaker, out: new THREE.Vector3(0, 0, 0.35), anchor: new THREE.Vector3(-0.36, H / 2 - 0.36, 0.1), lift: -1 },
    { key: "part.dial", group: dial, out: new THREE.Vector3(0, 0.1, 1.35), anchor: new THREE.Vector3(DIAL.x, DIAL.y + 0.28, D / 2 + 0.15), lift: 1 },
    { key: "part.board", group: board, out: new THREE.Vector3(0.1, 0.45, -0.2), anchor: new THREE.Vector3(0.56, 1.17, -0.05), lift: 2 },
    { key: "part.battery", group: battery, out: new THREE.Vector3(0, -0.05, -0.7), anchor: new THREE.Vector3(-0.4, 0.14, -0.08), lift: -2 },
    { key: "part.back", group: shell, out: new THREE.Vector3(0, 0, -1.3), anchor: new THREE.Vector3(-0.8, H, -D / 2), lift: 1 },
  ];
  return { radio, parts, dialAt: DIAL };
}

/** A flat leather band over the top, sewn along both edges. */
function strap(shell: THREE.Group, metal: THREE.Material) {
  const curve = new THREE.CatmullRomCurve3(
    [[-1.165, 0.93], [-1.175, 1.2], [-1.13, 1.52], [-0.8, 1.76], [0, 1.86], [0.8, 1.76], [1.13, 1.52], [1.175, 1.2], [1.165, 0.93]]
      .map(([x, y]) => new THREE.Vector3(x, y, 0)),
  );
  const width = 0.2, thick = 0.034, steps = 160;
  const section = roundedRect(new THREE.Shape(), thick, width, 0.015).getPoints(4);
  const positions: number[] = [], uvs: number[] = [], index: number[] = [];
  const at = new THREE.Vector3(), tangent = new THREE.Vector3(), out = new THREE.Vector3();
  const length = curve.getLength();
  for (let i = 0; i <= steps; i++) {
    curve.getPointAt(i / steps, at);
    curve.getTangentAt(i / steps, tangent);
    out.set(-tangent.y, tangent.x, 0);
    section.forEach((s, j) => {
      positions.push(at.x + out.x * s.x, at.y + out.y * s.x, s.y);
      uvs.push((i / steps) * length * 2.4, (j / (section.length - 1)) * 1.2);
    });
  }
  const n = section.length;
  for (let i = 0; i < steps; i++) {
    for (let j = 0; j < n - 1; j++) {
      const a = i * n + j, b = a + n;
      index.push(a, a + 1, b, b, a + 1, b + 1);
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
  geometry.setAttribute("uv", new THREE.Float32BufferAttribute(uvs, 2));
  geometry.setIndex(index);
  const creased = toCreasedNormals(geometry, Math.PI / 3);
  const grain = leather();
  const hide = new THREE.MeshPhysicalMaterial({
    color: tokens.material.leather, roughness: 0.58, normalMap: grain, normalScale: new THREE.Vector2(0.8, 0.8),
    sheen: 0.4, sheenColor: new THREE.Color("#c89a70"), sheenRoughness: 0.6, side: THREE.DoubleSide,
  });
  const band = new THREE.Group();
  mesh(creased, hide, band);

  const count = 84;
  const thread = new THREE.InstancedMesh(
    new THREE.CapsuleGeometry(0.0058, 0.026, 3, 6).rotateZ(Math.PI / 2),
    new THREE.MeshStandardMaterial({ color: tokens.material.stitch, roughness: 0.85 }),
    count * 2,
  );
  const matrix = new THREE.Matrix4(), turnTo = new THREE.Quaternion(), one = new THREE.Vector3(1, 1, 1), x = new THREE.Vector3(1, 0, 0);
  for (let i = 0; i < count; i++) {
    const u = 0.05 + (i / (count - 1)) * 0.9;
    curve.getPointAt(u, at);
    curve.getTangentAt(u, tangent);
    out.set(-tangent.y, tangent.x, 0);
    // The curve runs left to right over the top, so this normal points away from the radio.
    turnTo.setFromUnitVectors(x, tangent);
    for (const side of [0, 1]) {
      matrix.compose(at.clone().addScaledVector(out, thick / 2 + 0.001).setZ((side ? 1 : -1) * (width / 2 - 0.028)), turnTo, one);
      thread.setMatrixAt(i * 2 + side, matrix);
    }
  }
  band.add(thread);
  for (const end of [-1, 1]) {
    mesh(new THREE.CylinderGeometry(0.043, 0.043, 0.02, 32), metal, band, end * 1.19, 1.0, 0).rotation.z = Math.PI / 2;
  }
  shell.add(band);
}
