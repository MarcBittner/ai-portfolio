import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

let renderer;

export async function startGame(canvas, hud, query) {
  const url = (name) => `/api/asset/${name}?${query}`;
  const gltf = new GLTFLoader();
  const tex = new THREE.TextureLoader();
  const [crystal, rock, groundMap, burstMap] = await Promise.all([
    gltf.loadAsync(url("crystal.glb")), gltf.loadAsync(url("rock.glb")),
    tex.loadAsync(url("ground.png")), tex.loadAsync(url("burst.png")),
  ]);
  const sound = new Audio(url("pickup.wav"));

  renderer ||= new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x0b1018);
  const camera = new THREE.PerspectiveCamera(50, 16 / 9, 0.1, 100);
  camera.position.set(0, 9, 10);
  camera.lookAt(0, 0, 0);
  scene.add(new THREE.HemisphereLight(0xdfe8ff, 0x303028, 1.6));
  const sun = new THREE.DirectionalLight(0xffffff, 1.8);
  sun.position.set(4, 8, 3);
  scene.add(sun);
  groundMap.wrapS = groundMap.wrapT = THREE.RepeatWrapping;
  groundMap.repeat.set(5, 5);
  groundMap.colorSpace = THREE.SRGBColorSpace;
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(20, 20), new THREE.MeshStandardMaterial({ map: groundMap, roughness: 0.95 }));
  ground.rotation.x = -Math.PI / 2;
  scene.add(ground);

  const lodOf = (asset) => {
    const lod = new THREE.LOD();
    asset.scene.children.forEach((node, i) => {
      const mesh = new THREE.Mesh(node.geometry, node.material);
      lod.addLevel(mesh, i * 13);
    });
    return lod;
  };
  const rand = (span) => (Math.random() - 0.5) * span;
  const spawn = (obj) => {
    do { obj.position.set(rand(14), obj.position.y, rand(10)); } while (obj.position.length() < 3);
  };
  const actor = (asset, scale, y, tint) => {
    const holder = new THREE.Group();
    const model = lodOf(asset);
    if (tint) model.levels.forEach(({ object }) => { object.material = object.material.clone(); object.material.color.set(tint); });
    holder.add(model);
    holder.scale.setScalar(scale);
    holder.position.y = y;
    spawn(holder);
    scene.add(holder);
    return holder;
  };
  const crystals = Array.from({ length: 5 }, () => actor(crystal, 0.55, 1));
  const rocks = Array.from({ length: 5 }, () => actor(rock, 0.6, 0.5, 0x6a5a55));
  const player = new THREE.Mesh(new THREE.CapsuleGeometry(0.35, 0.5), new THREE.MeshStandardMaterial({ color: 0xf2f2f2 }));
  player.position.y = 0.6;
  scene.add(player);

  let keys = null;
  const setMotion = (motion) => { keys = motion; };
  const clip = crystal.animations[0];
  if (clip) keys = { times: Array.from(clip.tracks[0].times), lift: Array.from(clip.tracks[0].values).filter((_, i) => i % 3 === 1) };
  const liftAt = (t) => {
    if (!keys) return 0;
    const at = t % keys.times[keys.times.length - 1];
    const i = Math.max(1, keys.times.findIndex((k) => k >= at));
    const f = (at - keys.times[i - 1]) / (keys.times[i] - keys.times[i - 1] || 1);
    return keys.lift[i - 1] + (keys.lift[i] - keys.lift[i - 1]) * f;
  };

  const bursts = [];
  const burst = (at) => {
    const map = burstMap.clone();
    map.repeat.set(0.25, 0.25);
    map.colorSpace = THREE.SRGBColorSpace;
    const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map, depthWrite: false }));
    sprite.position.copy(at);
    sprite.scale.setScalar(3);
    scene.add(sprite);
    bursts.push({ sprite, age: 0 });
  };

  const down = new Set();
  let drag = null, score = 0, hits = 0, last = performance.now(), frame = 0;
  const abort = new AbortController();
  const on = (target, type, fn) => target.addEventListener(type, fn, { signal: abort.signal });
  const steer = { arrowup: [0, -1], w: [0, -1], arrowdown: [0, 1], s: [0, 1], arrowleft: [-1, 0], a: [-1, 0], arrowright: [1, 0], d: [1, 0] };
  on(window, "keydown", (e) => {
    const k = e.key.toLowerCase();
    if (!steer[k] || ["INPUT", "SELECT"].includes(e.target.tagName)) return;
    down.add(k);
    e.preventDefault();
  });
  on(window, "keyup", (e) => down.delete(e.key.toLowerCase()));
  on(canvas, "pointerdown", (e) => { drag = [e.clientX, e.clientY]; canvas.setPointerCapture(e.pointerId); });
  on(canvas, "pointerup", () => { drag = null; });
  on(canvas, "pointermove", (e) => {
    if (!drag) return;
    player.position.x += (e.clientX - drag[0]) * 0.03;
    player.position.z += (e.clientY - drag[1]) * 0.03;
    drag = [e.clientX, e.clientY];
  });

  const status = () => {
    hud.textContent = `Crystals ${score} · rock hits ${hits} · ${renderer.info.render.triangles} triangles on screen · WASD / arrows / drag`;
  };
  const near = (o, r) => Math.hypot(o.position.x - player.position.x, o.position.z - player.position.z) < r;

  const tick = (now) => {
    const dt = Math.min((now - last) / 1000, 0.05);
    last = now;
    for (const k of down) {
      player.position.x += steer[k][0] * dt * 6;
      player.position.z += steer[k][1] * dt * 6;
    }
    player.position.x = THREE.MathUtils.clamp(player.position.x, -8, 8);
    player.position.z = THREE.MathUtils.clamp(player.position.z, -6, 6);
    for (const c of crystals) {
      c.children[0].position.y = liftAt(now / 1000);
      c.rotation.y += dt;
      if (near(c, 0.8)) {
        burst(c.position);
        sound.cloneNode().play().catch(() => {});
        score++;
        spawn(c);
      }
    }
    for (const r of rocks) if (near(r, 0.85)) { hits++; spawn(r); }
    for (let i = bursts.length - 1; i >= 0; i--) {
      const b = bursts[i];
      b.age += dt;
      const n = Math.floor(b.age * 24);
      if (n > 15) {
        scene.remove(b.sprite);
        b.sprite.material.map.dispose();
        b.sprite.material.dispose();
        bursts.splice(i, 1);
      } else b.sprite.material.map.offset.set((n % 4) / 4, 0.75 - Math.floor(n / 4) / 4);
    }
    renderer.render(scene, camera);
    status();
    frame = requestAnimationFrame(tick);
  };
  frame = requestAnimationFrame(tick);
  window.__game = { player, crystals, state: () => ({ score, hits }) };

  return {
    setMotion,
    stop() {
      cancelAnimationFrame(frame);
      abort.abort();
      scene.traverse((o) => o.geometry?.dispose());
    },
  };
}
