// Draws a mannequin head on the canonical face mesh, so that a real face model can measure a face that belongs to nobody.
import * as T from "three";

const W = 720, H = 960;
let V, UV, F;
export async function load(url) {
  const verts = [], uvs = [];
  F = [];
  for (const l of (await (await fetch(url)).text()).split("\n")) {
    const p = l.trim().split(/\s+/);
    if (p[0] === "v") verts.push(p.slice(1, 4).map(Number));
    if (p[0] === "vt") uvs.push(p.slice(1, 3).map(Number));
    if (p[0] === "f") F.push(p.slice(1).map((s) => s.split("/").map((n) => +n - 1)));
  }
  V = verts;
  UV = [];
  for (const f of F) for (const [v, t] of f) UV[v] = uvs[t];
}
const gl = new T.WebGLRenderer({ preserveDrawingBuffer: true, antialias: true });
gl.setSize(W, H, false);

const EYES = [
  [33, 246, 161, 160, 159, 158, 157, 173, 133, 155, 154, 153, 145, 144, 163, 7],
  [263, 466, 388, 387, 386, 385, 384, 398, 362, 382, 381, 380, 374, 373, 390, 249],
];
function skin(s) {
  const c = document.createElement("canvas");
  c.width = c.height = 1024;
  const g = c.getContext("2d");
  const at = (i) => [UV[i][0] * 1024, (1 - UV[i][1]) * 1024];
  const path = (ids) => { g.beginPath(); ids.forEach((i, k) => (k ? g.lineTo(...at(i)) : g.moveTo(...at(i)))); };
  const fill = (ids, col) => { path(ids); g.closePath(); g.fillStyle = col; g.fill(); };
  const glow = (i, r, col) => {
    const [x, y] = at(i), q = g.createRadialGradient(x, y, 0, x, y, r);
    q.addColorStop(0, col);
    q.addColorStop(1, "rgba(0,0,0,0)");
    g.fillStyle = q;
    g.fillRect(x - r, y - r, 2 * r, 2 * r);
  };
  g.fillStyle = s.skin;
  g.fillRect(0, 0, 1024, 1024);
  glow(50, 110, "rgba(200,80,60,.2)");
  glow(280, 110, "rgba(200,80,60,.2)");
  for (const e of EYES) {
    glow(e[4], 70, "rgba(60,30,20,.3)");
    fill(e, "#f4f1ec");
    const x = (at(e[0])[0] + at(e[8])[0]) / 2, y = (at(e[4])[1] + at(e[12])[1]) / 2;
    g.save();
    path(e);
    g.clip();
    for (const [r, col, d] of [[17, s.eye, 0], [8, "#111", 0], [3, "#fff", 5]]) {
      g.fillStyle = col;
      g.beginPath();
      g.arc(x + d, y - d, r, 0, 7);
      g.fill();
    }
    g.restore();
    g.strokeStyle = "#2a1a14";
    g.lineWidth = 5;
    path(e.slice(0, 9));
    g.stroke();
  }
  fill([70, 63, 105, 66, 107, 55, 65, 52, 53, 46], s.hair);
  fill([300, 293, 334, 296, 336, 285, 295, 282, 283, 276], s.hair);
  fill([61, 185, 40, 39, 37, 0, 267, 269, 270, 409, 291, 375, 321, 405, 314, 17, 84, 181, 91, 146], s.lip);
  g.strokeStyle = "#6b2a2a";
  g.lineWidth = 4;
  path([78, 191, 80, 81, 82, 13, 312, 311, 310, 415, 308]);
  g.stroke();
  glow(98, 22, "rgba(60,20,10,.7)");
  glow(327, 22, "rgba(60,20,10,.7)");
  const t = new T.CanvasTexture(c);
  t.colorSpace = T.SRGBColorSpace;
  return t;
}

function head(s, r) {
  const out = new T.Group(), h = new T.Group(), rad = Math.PI / 180;
  const ball = (mat, sx, sy, sz, x, y, z, cut) => {
    const m = new T.Mesh(new T.SphereGeometry(1, 48, 32, 0, 7, 0, cut ?? Math.PI), mat);
    m.scale.set(sx, sy, sz);
    m.position.set(x, y, z);
    return m;
  };
  const sk = new T.MeshStandardMaterial({ color: s.skin, roughness: 0.8 }), ha = new T.MeshStandardMaterial({ color: s.hair, roughness: 0.95 });
  const g = new T.BufferGeometry();
  g.setAttribute("position", new T.Float32BufferAttribute(V.flat(), 3));
  g.setAttribute("uv", new T.Float32BufferAttribute(UV.flat(), 2));
  g.setIndex(F.flatMap((f) => f.map((x) => x[0])));
  g.computeVertexNormals();
  h.add(new T.Mesh(g, new T.MeshStandardMaterial({ map: skin(s), roughness: 0.75, side: T.DoubleSide })));
  h.add(ball(sk, 7.2, 9, 8, 0, 0.6, -4.6));
  const cap = ball(ha, 8.5, 8.6, 10.6, 0, 4.1, -4.3, 1.62);
  cap.rotation.x = -0.28;
  h.add(cap);
  if (s.style === "long") h.add(ball(ha, 9.2, 14, 6, 0, -3.5, -8.4));
  if (s.style === "bun") h.add(ball(ha, 3.6, 3.4, 3.6, 0, 13.4, -7));
  if (s.style !== "long") for (const x of [-7.6, 7.6]) h.add(ball(sk, 0.7, 2, 1.3, x, 0, -4));
  h.scale.x = s.wide;
  h.rotation.set(-(r.pitch || 0) * rad, (r.yaw || 0) * rad, 0, "YXZ");
  const neck = new T.Mesh(new T.CylinderGeometry(4.2, 5, 12, 32), sk);
  neck.position.set(0, -11, -5);
  out.add(h, neck, ball(new T.MeshStandardMaterial({ color: r.shirt }), 20, 8, 8, 0, -22, -6));
  return out;
}

export function render(s, r, seed) {
  let q = seed * 7919 + 13;
  const rnd = () => (q = (q * 48271) % 2147483647) / 2147483647;
  for (let i = 0; i < 5; i++) rnd();
  const col = (l) => new T.Color().setHSL(rnd(), 0.05 + rnd() * 0.16, l + rnd() * 0.15);
  const scene = new T.Scene();
  scene.background = col(0.55);
  for (let i = 0; i < 7; i++) {
    const m = new T.Mesh(new T.PlaneGeometry(8 + rnd() * 30, 10 + rnd() * 40), new T.MeshBasicMaterial({ color: col(0.25 + rnd() * 0.5) }));
    m.position.set((rnd() - 0.5) * 70, (rnd() - 0.5) * 80, -40 + i * 0.1);
    scene.add(m);
  }
  const cam = new T.PerspectiveCamera(35, W / H, 1, 500);
  cam.position.set(0, 0, r.two ? 84 : 58 + rnd() * 10);
  scene.add(new T.AmbientLight(0xffffff, 1 + rnd() * 0.3));
  const d = new T.DirectionalLight(0xffffff, 2 + rnd() * 0.5);
  d.position.set((rnd() - 0.5) * 60, 25, 40);
  scene.add(d);
  const a = head(s, { ...r, shirt: col(0.3) });
  a.position.set((rnd() - 0.5) * 4 + (r.two ? -11 : 0), (rnd() - 0.5) * 3, 0);
  scene.add(a);
  if (r.two) {
    const b = head({ ...s, skin: "#d9a98a", hair: "#3c3c44", eye: "#55402c", style: "short", wide: 1.03 }, { yaw: 3, pitch: 0, shirt: col(0.4) });
    b.position.set(13, 1, -2);
    scene.add(b);
  }
  gl.render(scene, cam);
  return gl.domElement.toDataURL("image/jpeg", 0.95);
}
