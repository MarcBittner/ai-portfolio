import * as THREE from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import tokens from "../tokens.json";
import { draw, random, stone } from "./textures";

/** The room behind, painted once and well out of focus. */
function backdrop(evening: boolean) {
  const down = 42;
  return draw(1024, 640, (g) => {
    g.fillStyle = evening ? "#2a2320" : "#1b1e23";
    g.fillRect(0, 0, 1024, 640);
    const soft = (blur: number, color: string, paint: () => void) => {
      g.filter = `blur(${blur}px)`;
      g.fillStyle = color;
      g.save();
      g.translate(0, down);
      paint();
      g.restore();
    };
    const box = (x: number, y: number, w: number, h: number) => g.fillRect(x, y, w, h);
    const spot = (x: number, y: number, rx: number, ry: number) => {
      g.beginPath();
      g.ellipse(x, y, rx, ry, 0, 0, Math.PI * 2);
      g.fill();
    };
    // The lamp's light on the wall, then a doorway, a shelf with a few things and a chair.
    soft(38, evening ? "rgba(166,104,56,.75)" : "rgba(128,84,50,.55)", () => spot(760, 282, 110, 84));
    soft(7, "#0a0b0d", () => box(250, 190, 112, 260));
    soft(7, evening ? "#3a2a1e" : "#242930", () => box(262, 202, 90, 250));
    soft(6, "#0a0a0b", () => {
      box(545, 296, 250, 8);
      for (const [x, w, h] of [[566, 11, 42], [579, 9, 48], [590, 15, 37], [668, 40, 24], [735, 20, 54]]) box(x!, 296 - h!, w!, h!);
    });
    soft(9, "#0b0a0a", () => {
      box(826, 318, 14, 140);
      box(750, 352, 90, 16);
      box(755, 362, 10, 90);
    });
  }, true);
}

function lamp(color: string, intensity: number, x: number, y: number, z: number) {
  const light = new THREE.DirectionalLight(color, intensity);
  light.position.set(x, y, z);
  return light;
}

export function buildRoom(scene: THREE.Scene) {
  const grain = stone();
  for (const t of [grain.color, grain.rough, grain.normal]) t.repeat.set(3, 1);
  const rock = new THREE.MeshPhysicalMaterial({
    color: tokens.material.stone, map: grain.color, roughnessMap: grain.rough, roughness: 0.95,
    normalMap: grain.normal, normalScale: new THREE.Vector2(0.45, 0.45), envMapIntensity: 0.4,
  });
  const ledge = new THREE.Mesh(new RoundedBoxGeometry(12, 0.42, 2.3, 4, 0.06), rock);
  ledge.position.set(0, -0.25, -0.05);
  ledge.receiveShadow = ledge.castShadow = true;
  scene.add(ledge);
  const wall = new THREE.Mesh(new THREE.BoxGeometry(12, 5, 0.3), new THREE.MeshStandardMaterial({ color: "#1a1917", roughness: 1, normalMap: grain.normal, envMapIntensity: 0.2 }));
  wall.position.set(0, -2.96, 0.72);
  scene.add(wall);

  // Drops left on the stone.
  const r = random(59);
  const water = new THREE.MeshPhysicalMaterial({ color: "#ffffff", roughness: 0.02, metalness: 0, transparent: true, opacity: 0.22, specularIntensity: 1, envMapIntensity: 3 });
  const drops = new THREE.InstancedMesh(new THREE.SphereGeometry(1, 16, 8, 0, Math.PI * 2, 0, Math.PI / 2), water, 150);
  const matrix = new THREE.Matrix4(), none = new THREE.Quaternion();
  for (let i = 0; i < 150; i++) {
    const size = 0.008 + Math.pow(r(), 3) * 0.035;
    let x = (r() - 0.5) * 8, z = (r() - 0.45) * 2;
    if (Math.abs(x) < 1.3 && Math.abs(z) < 0.45) z = 0.55 + r() * 0.45;
    matrix.compose(new THREE.Vector3(x, -0.04, z), none, new THREE.Vector3(size, size * 0.55, size * (0.8 + r() * 0.5)));
    drops.setMatrixAt(i, matrix);
  }
  scene.add(drops);

  // The window's posts, just inside the widest view.
  const wood = new THREE.MeshStandardMaterial({ color: "#15120f", roughness: 0.55, envMapIntensity: 0.6 });
  for (const x of [-4.55, 4.75]) {
    const post = new THREE.Mesh(new RoundedBoxGeometry(0.34, 9, 0.5, 3, 0.05), wood);
    post.position.set(x, 4.4, -0.75);
    post.castShadow = post.receiveShadow = true;
    scene.add(post);
  }

  const back = [false, true].map((evening) => {
    const plane = new THREE.Mesh(new THREE.PlaneGeometry(30, 18.75), new THREE.MeshBasicMaterial({ map: backdrop(evening), transparent: true, depthWrite: false, opacity: evening ? 0 : 1 }));
    plane.position.set(0, 1.6, evening ? -7.99 : -8);
    plane.renderOrder = evening ? -1 : -2;
    scene.add(plane);
    return plane.material;
  });

  // Where the radio stands: a soft dark patch, blurred on a canvas.
  const patch = draw(256, 128, (g) => {
    g.filter = "blur(11px)";
    g.fillStyle = "rgba(0,0,0,.92)";
    g.beginPath();
    g.roundRect(38, 38, 180, 52, 24);
    g.fill();
  });
  const contact = new THREE.Mesh(new THREE.PlaneGeometry(3.2, 1.35), new THREE.MeshBasicMaterial({ map: patch, transparent: true, depthWrite: false }));
  contact.rotation.x = -Math.PI / 2;
  contact.position.set(0, -0.035, 0.02);
  scene.add(contact);

  const sky = lamp(tokens.material.sky, 1.5, -5, 4.5, 5);
  const warm = lamp(tokens.material.lamp, 1.7, 4.5, 4, -1.6);
  const fill = lamp(tokens.material.lamp, 0.35, 5, 1.6, 3.5);
  warm.castShadow = true;
  warm.shadow.mapSize.set(1024, 1024);
  Object.assign(warm.shadow.camera, { left: -5, right: 5, top: 5, bottom: -5, near: 0.5, far: 18 });
  warm.shadow.radius = 5;
  warm.shadow.bias = -0.0005;
  sky.castShadow = true;
  sky.shadow.mapSize.set(1024, 1024);
  Object.assign(sky.shadow.camera, { left: -5, right: 5, top: 5, bottom: -5, near: 0.5, far: 20 });
  sky.shadow.radius = 9;
  sky.shadow.bias = -0.0005;
  scene.add(sky, warm, fill, new THREE.HemisphereLight("#5b6a80", "#1a1410", 0.5));

  /** 0 is the wet night, 1 the warm evening at home. */
  function evening(t: number) {
    sky.intensity = 1.5 - 0.7 * t;
    warm.intensity = 1.7 + 0.7 * t;
    fill.intensity = 0.35 + 0.75 * t;
    back[1]!.opacity = t;
    water.opacity = 0.22 * (1 - t);
    rock.roughness = 0.95 + 0.05 * t;
  }

  return { evening, contact };
}

/** What the metal reflects: a dim room, a window of cool sky, the warm lamp and two narrow lights. */
export function environment(renderer: THREE.WebGLRenderer) {
  const room = new THREE.Scene();
  room.add(new THREE.Mesh(new THREE.SphereGeometry(20, 32, 16), new THREE.MeshBasicMaterial({ color: "#1d1e21", side: THREE.BackSide })));
  const panel = (color: string, strength: number, w: number, h: number, x: number, y: number, z: number) => {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(color).multiplyScalar(strength), side: THREE.DoubleSide }));
    m.position.set(x, y, z);
    m.lookAt(0, 0, 0);
    room.add(m);
  };
  panel(tokens.material.sky, 1.5, 9, 7, -8, 5, 7);
  panel(tokens.material.sky, 1.0, 20, 9, 0, 4, 12);
  panel("#f2efe8", 2.6, 1.6, 9, -5, 3, 9);
  panel("#f2efe8", 1.3, 0.8, 9, 6, 3, 9);
  panel("#dfe6ee", 3.2, 1.1, 12, -9, 2, 2);
  panel(tokens.material.lamp, 4.5, 2.6, 3.4, 8, 4, -3);
  panel(tokens.material.lamp, 1.6, 1, 9, 10, 1, 4);
  panel("#ffffff", 2.2, 14, 3, 0, 11, 3);
  panel("#6a6660", 0.5, 20, 6, 0, -7, 6);
  const pmrem = new THREE.PMREMGenerator(renderer);
  const texture = pmrem.fromScene(room, 0.02).texture;
  pmrem.dispose();
  return texture;
}
