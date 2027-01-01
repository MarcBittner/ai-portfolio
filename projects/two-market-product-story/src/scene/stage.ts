import * as THREE from "three";
import { shapeOf } from "../story";
import { buildRadio } from "./radio";
import { buildProps } from "./props";
import { buildRoom, environment } from "./room";

/** One camera position: look at `focus`, put it at `screen` (0..1) and see `width` units across there. */
interface Shot { focus: [number, number, number]; screen: [number, number]; width: number; az: number; el: number; spin: number }

// Each shot is composed for one frame shape and cropped from its center, as the stills are by CSS.
export const FRAMES = {
  wide: {
    aspect: 1.6, fov: 24,
    shots: [
      { focus: [0, 0.9, 0], screen: [0.665, 0.53], width: 6.5, az: -15, el: 10, spin: 0 },
      { focus: [0.62, 0.84, 0.45], screen: [0.34, 0.47], width: 2.6, az: 24, el: 12, spin: 0 },
      { focus: [0, 0.95, 0.05], screen: [0.69, 0.5], width: 7.8, az: -55, el: 17, spin: 0 },
      { focus: [0.1, 0.7, 0], screen: [0.68, 0.53], width: 7.4, az: -4, el: 14, spin: -14 },
    ] as Shot[],
  },
  mid: {
    aspect: 4 / 5, fov: 30,
    shots: [
      { focus: [0, 0.9, 0], screen: [0.5, 0.39], width: 3.5, az: -14, el: 11, spin: 0 },
      { focus: [0.62, 0.84, 0.45], screen: [0.52, 0.36], width: 1.9, az: 20, el: 14, spin: 0 },
      { focus: [0, 0.95, 0.15], screen: [0.5, 0.36], width: 4.5, az: -52, el: 24, spin: 0 },
      { focus: [0.28, 0.6, 0], screen: [0.47, 0.31], width: 4.2, az: -6, el: 20, spin: -10 },
    ] as Shot[],
  },
  tall: {
    aspect: 9 / 19, fov: 34,
    shots: [
      { focus: [0, 0.9, 0], screen: [0.5, 0.42], width: 3.15, az: -13, el: 11, spin: 0 },
      { focus: [0.62, 0.84, 0.45], screen: [0.52, 0.3], width: 1.35, az: 20, el: 14, spin: 0 },
      { focus: [0, 0.95, 0.15], screen: [0.5, 0.27], width: 4.4, az: -54, el: 27, spin: 0 },
      { focus: [0.28, 0.6, 0], screen: [0.47, 0.25], width: 4.0, az: -6, el: 22, spin: -10 },
    ] as Shot[],
  },
};

const mix = THREE.MathUtils.lerp;
const clamp = (v: number) => Math.min(1, Math.max(0, v));

export interface Stage {
  show(position: number, angle: number): void;
  resize(): void;
  /** While the radio turns by itself, a weak device draws fewer pixels. */
  moving(on: boolean): void;
  market(code: string): void;
}

interface Options {
  canvas: HTMLCanvasElement;
  leaders: SVGSVGElement;
  labels: HTMLElement;
  market: string;
  names: (key: string) => string;
}

const rest = () => new Promise((done) => setTimeout(done, 0));

export async function createStage(options: Options): Promise<Stage> {
  const { canvas, leaders, labels } = options;
  await document.fonts.ready;
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: "high-performance" });
  const weak = (navigator.hardwareConcurrency || 4) <= 4 || ((navigator as { deviceMemory?: number }).deviceMemory ?? 8) <= 4;
  const sharp = Math.min(devicePixelRatio, weak ? 1.25 : 2);
  renderer.setPixelRatio(sharp);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  // Shadows are drawn again only when something that casts one has moved.
  renderer.shadowMap.autoUpdate = false;
  let cast = "";

  const scene = new THREE.Scene();
  scene.background = new THREE.Color("#0d0e10");
  await rest();
  scene.environment = environment(renderer);
  await rest();
  const room = buildRoom(scene);
  await rest();
  const { radio, parts } = buildRadio();
  radio.position.y = 0.005;
  scene.add(radio);
  await rest();
  const { props, plug, fade } = buildProps();
  scene.add(props);
  plug(options.market);

  const camera = new THREE.PerspectiveCamera(24, 1.6, 0.1, 100);
  let width = 1, height = 1, position = 0, angle = 0, queued = 0, visible = true;

  const names = parts.map((part, i) => {
    const el = document.createElement("span");
    el.className = "label-3d";
    el.dataset.part = String(i);
    labels.append(el);
    const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
    const dot = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    dot.setAttribute("r", "2.5");
    leaders.append(line, dot);
    return { el, line, dot, part, i };
  });

  function frame() {
    const tall = width < height;
    const f = FRAMES[shapeOf(width / height)];
    const i = Math.min(2, Math.floor(position)), t = position - i;
    const a = f.shots[i]!, b = f.shots[i + 1]!;
    const focus = new THREE.Vector3(...a.focus).lerp(new THREE.Vector3(...b.focus), t);
    const az = THREE.MathUtils.degToRad(mix(a.az, b.az, t)), el = THREE.MathUtils.degToRad(mix(a.el, b.el, t));
    const across = mix(a.width, b.width, t);
    const half = Math.tan(THREE.MathUtils.degToRad(f.fov / 2));
    const distance = across / (2 * f.aspect * half);
    const aspect = width / height;
    // The same crop as `object-fit: cover` on the stills.
    const halfHere = aspect > f.aspect ? (half * f.aspect) / aspect : half;
    camera.fov = THREE.MathUtils.radToDeg(Math.atan(halfHere)) * 2;
    camera.aspect = aspect;
    camera.updateProjectionMatrix();
    const toward = new THREE.Vector3(Math.sin(az) * Math.cos(el), Math.sin(el), Math.cos(az) * Math.cos(el));
    const right = new THREE.Vector3(Math.cos(az), 0, -Math.sin(az));
    const up = new THREE.Vector3().crossVectors(toward, right);
    const target = focus
      .clone()
      .addScaledVector(right, -(mix(a.screen[0], b.screen[0], t) - 0.5) * across)
      .addScaledVector(up, (mix(a.screen[1], b.screen[1], t) - 0.5) * (across / f.aspect));
    camera.position.copy(target).addScaledVector(toward, distance);
    camera.lookAt(target);

    const signed = angle > 180 ? angle - 360 : angle;
    radio.rotation.y = THREE.MathUtils.degToRad(signed * (1 - clamp(position)) + mix(a.spin, b.spin, t));

    const apart = clamp(1 - Math.abs(position - 2) * 1.15);
    const e = apart * apart * (3 - 2 * apart);
    radio.position.y = 0.005 + 0.28 * e;
    for (const p of parts) p.group.position.copy(p.out).multiplyScalar(e);
    room.contact.material.opacity = 1 - 0.6 * e;
    const home = clamp(position - 2);
    room.evening(home);
    fade(clamp((position - 2.65) / 0.3), tall);
    renderer.toneMappingExposure = 1.05 + 0.08 * home;

    const now = `${radio.rotation.y.toFixed(3)} ${e.toFixed(3)} ${props.visible} ${tall}`;
    renderer.shadowMap.needsUpdate = now !== cast;
    cast = now;
    renderer.render(scene, camera);
    annotate(e > 0.98, tall);
  }

  function annotate(show: boolean, tall: boolean) {
    labels.hidden = !show;
    leaders.style.display = show ? "" : "none";
    if (!show) return;
    radio.updateMatrixWorld();
    const rise = Math.max(34, height * 0.065);
    for (const { el, line, dot, part, i } of names) {
      const at = radio.localToWorld(part.anchor.clone().add(part.group.position)).project(camera);
      const x = ((at.x + 1) / 2) * width, y = ((1 - at.y) / 2) * height;
      el.textContent = tall ? String(i + 1) : options.names(part.key);
      const ly = y - part.lift * rise * (tall ? 0.6 : 1);
      const half = el.offsetWidth / 2;
      const lx = Math.min(width - half - 6, Math.max(half + 6, x));
      el.style.transform = `translate(${Math.round(lx - half)}px, ${Math.round(ly - el.offsetHeight / 2)}px)`;
      line.setAttribute("x1", String(x));
      line.setAttribute("y1", String(y));
      line.setAttribute("x2", String(lx));
      line.setAttribute("y2", String(ly));
      dot.setAttribute("cx", String(x));
      dot.setAttribute("cy", String(y));
    }
  }

  // Draws only when asked, and not at all while the story is off screen or the tab is hidden.
  function draw() {
    if (queued || !visible || document.hidden) return;
    // After the browser has painted the press itself, so a slow GPU never delays the answer.
    queued = requestAnimationFrame(() => {
      setTimeout(() => {
        queued = 0;
        frame();
        canvas.dataset.frames = String(Number(canvas.dataset.frames ?? 0) + 1);
      });
    });
  }

  function resize() {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w || !h || (w === width && h === height)) return;
    width = w;
    height = h;
    renderer.setSize(w, h, false);
    draw();
  }

  new IntersectionObserver(([entry]) => {
    visible = entry!.isIntersecting;
    if (visible) draw();
  }).observe(canvas.parentElement!);
  document.addEventListener("visibilitychange", draw);

  resize();
  await renderer.compileAsync(scene, camera);
  await rest();
  frame();

  return {
    show(p, a) {
      if (p === position && a === angle) return;
      position = p;
      angle = a;
      draw();
    },
    resize,
    moving(on) {
      if (!weak) return;
      renderer.setPixelRatio(on ? Math.min(sharp, 0.7) : sharp);
      draw();
    },
    market(code) {
      plug(code);
      draw();
    },
  };
}
