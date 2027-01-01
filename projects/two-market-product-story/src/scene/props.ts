import * as THREE from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";

/** What stands beside the radio at home. The charger's plug follows the market. */
export function buildProps() {
  const props = new THREE.Group();
  const materials: THREE.MeshStandardMaterial[] = [];
  const material = (color: string, roughness: number, metalness = 0) => {
    const m = new THREE.MeshStandardMaterial({ color, roughness, metalness, transparent: true });
    materials.push(m);
    return m;
  };
  const add = (geometry: THREE.BufferGeometry, m: THREE.Material, parent: THREE.Object3D, x: number, y: number, z: number) => {
    const o = new THREE.Mesh(geometry, m);
    o.position.set(x, y, z);
    o.castShadow = o.receiveShadow = true;
    parent.add(o);
    return o;
  };

  const mug = new THREE.Group(), books = new THREE.Group();
  props.add(mug, books);

  const ceramic = material("#4a4845", 0.28);
  const cup = [[0, 0], [0.27, 0], [0.3, 0.03], [0.32, 0.62], [0.29, 0.62], [0.27, 0.08], [0, 0.07]].map(([x, y]) => new THREE.Vector2(x, y));
  add(new THREE.LatheGeometry(cup, 64), ceramic, mug, -1.85, -0.04, -0.4);
  add(new THREE.TorusGeometry(0.17, 0.038, 16, 48, Math.PI), ceramic, mug, -2.16, 0.27, -0.4).rotation.z = Math.PI / 2;
  add(new THREE.CircleGeometry(0.28, 48), material("#1c120c", 0.1), mug, -1.85, 0.5, -0.4).rotation.x = -Math.PI / 2;

  const paper = material("#8f877a", 0.9);
  for (const [i, color] of ["#39433f", "#4a3a34"].entries()) {
    const book = new THREE.Group();
    book.position.set(1.95, 0.03 + i * 0.17, -0.45);
    book.rotation.y = i ? -0.24 : -0.08;
    books.add(book);
    const w = 1.05 - i * 0.15;
    add(new THREE.BoxGeometry(w - 0.06, 0.1, 0.72), paper, book, 0.02, 0, 0);
    for (const y of [-0.065, 0.065]) add(new RoundedBoxGeometry(w, 0.032, 0.76, 2, 0.012), material(color, 0.7), book, 0, y, 0);
    add(new RoundedBoxGeometry(0.04, 0.16, 0.76, 2, 0.015), material(color, 0.7), book, -w / 2 + 0.02, 0, 0);
  }

  const white = material("#b9b5ad", 0.35);
  const pin = material("#d8d4cb", 0.2, 1);
  const chargers = ["us", "de"].map((market) => {
    const charger = new THREE.Group();
    charger.position.set(1.62, 0.11, 0.55);
    charger.rotation.y = -0.55;
    props.add(charger);
    if (market === "us") {
      add(new RoundedBoxGeometry(0.34, 0.3, 0.3, 4, 0.07), white, charger, 0, 0, 0);
      for (const z of [-0.065, 0.065]) {
        add(new RoundedBoxGeometry(0.17, 0.085, 0.017, 2, 0.007), pin, charger, 0.25, 0, z);
      }
    } else {
      add(new THREE.CylinderGeometry(0.18, 0.18, 0.3, 48), white, charger, 0, 0, 0).rotation.z = Math.PI / 2;
      for (const z of [-0.095, 0.095]) {
        add(new THREE.CapsuleGeometry(0.025, 0.16, 6, 16), pin, charger, 0.26, 0, z).rotation.z = Math.PI / 2;
      }
    }
    return charger;
  });
  const cable = new THREE.CatmullRomCurve3(
    [[1.48, 0.1, 0.46], [1.32, 0.0, 0.62], [1.55, -0.01, 0.9], [1.0, -0.01, 0.75], [1.28, 0.0, 0.2], [1.22, 0.3, 0.02], [1.11, 0.34, 0]]
      .map(([x, y, z]) => new THREE.Vector3(x, y, z)),
  );
  add(new THREE.TubeGeometry(cable, 96, 0.022, 10), white, props, 0, 0, 0);

  return {
    props,
    plug: (market: string) => chargers.forEach((c, i) => (c.visible = (i === 1) === (market === "de"))),
    fade(t: number, tall: boolean) {
      // The narrow frame has no room for the cup, and the books stand closer.
      mug.visible = !tall;
      books.position.x = tall ? -0.28 : 0;
      props.visible = t > 0.001;
      for (const m of materials) {
        m.opacity = t;
        m.transparent = t < 0.999;
      }
    },
  };
}
