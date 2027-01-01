/** One canvas holds the marks; the words on the picture are HTML placed over it. */
import { useEffect, useMemo, useRef, useState } from "react";
import { type Model, YEARS, SHADES, shadeOf } from "./atlas";
import { reducedMotion } from "./App";
import { share } from "./Below";
import { flatPainter } from "./draw";
import { glPainter } from "./gl";
import { buildMesh, colorsOf } from "./mesh";
import { announce, keyStep, startNav } from "./nav";
import { progressAt } from "./progress";
import { ringPath } from "./ring";
import { type Width, buildScene, ease, frameAt, nearest, radiusOf } from "./scene";
import { n } from "./text";
import type { View } from "./url";
import type { Painter } from "./gl";

const SMALL_MAP = { wide: { x: 24, y: 0, w: 380 }, narrow: { x: 0, y: 0, w: 200 } };
/** Notes on the picture, each about a real county and shown with one shape; `at` is where the words stand (null: straight above the county). */
const NOTES: {
  step: number; fips: Record<Width, string>; words: (m: Model) => string; at: Record<Width, [number | null, number]>;
}[] = [
  { step: 0, fips: { wide: "46059", narrow: "20089" }, words: () => "The Great Plains: largest long ago",
    at: { wide: [null, 32], narrow: [195, 64] } },
  { step: 1, fips: { wide: "29510", narrow: "29510" }, words: (m: Model) => noteFor(m, "29510", "St. Louis"),
    at: { wide: [540, 316], narrow: [170, 222] } },
  { step: 2, fips: { wide: "26163", narrow: "26163" }, words: (m: Model) => noteFor(m, "26163", "Wayne County (Detroit)"),
    at: { wide: [690, 356], narrow: [216, 236] } },
];

function noteFor(model: Model, fips: string, name: string) {
  const c = model.counties[model.index.get(fips)!];
  return `${name}, ${c.top}: ${n(c.most)}`;
}

type Props = {
  model: Model; view: View; label: string;
  onChoose: (i: number) => void; onDecade: (decade: number | null) => void;
};

export function Picture({ model, view, label, onChoose, onDecade }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState({ w: 0, h: 0 });
  const [nav, setNav] = useState(startNav);
  const [toolbar, setToolbar] = useState(0);
  // A tall window gets the phone's drawing, with its taller piles, scaled up.
  const width = size.w >= 700 && size.h < size.w * 0.8 ? "wide" : "narrow";
  const scene = useMemo(() => buildScene(model, width), [model, width]);
  const mesh = useMemo(() => buildMesh(model, scene), [model, scene]);
  const { W, base, columns } = scene.layout;
  // Room under the piles for the years, which stand in two rows where columns are narrow.
  const axis = width === "wide" ? 40 : 54;
  // On a phone the picture keeps the margin of the text above it.
  const margin = size.w <= 760 ? 14 : 0;
  const fit = size.w ? Math.min((size.w - 2 * margin) / W, (size.h - axis) / base) : 1;
  const place = { s: fit, x: (size.w - W * fit) / 2, y: Math.max(0, (size.h - axis - base * fit) * 0.6) };
  const px = (x: number) => place.x + x * place.s, py = (y: number) => place.y + y * place.s;

  const tops = useMemo(() => {
    const top = (positions: number[], radius: (i: number) => number) => {
      const out = columns.map(() => base);
      for (const c of model.counties) {
        const k = YEARS.indexOf(c.top);
        out[k] = Math.min(out[k], positions[2 * c.i + 1] - radius(c.i));
      }
      return out;
    };
    return {
      pile: top(scene.layout.pile, () => scene.layout.radius),
      people: top(scene.layout.people, (i) => radiusOf(scene, model.counties[i].now)),
    };
  }, [model, scene, columns, base]);

  const highlighted = nav.level === "idle" ? view.state : model.states[nav.state];
  const ringed = nav.level === "county" ? model.byState[nav.state][nav.place]
    : view.county === null ? null : model.index.get(view.county)!;

  // Which counties are set aside, on the map and among the dots.
  const colors = useMemo(() => {
    const outOfState = (i: number) => highlighted !== null && model.counties[i].state !== highlighted;
    const outOfDecade = (i: number) => view.decade !== null && model.counties[i].top !== view.decade;
    return {
      map: colorsOf(model, mesh, (i) => outOfState(i) || outOfDecade(i)),
      dots: colorsOf(model, mesh, outOfState),
    };
  }, [model, mesh, highlighted, view.decade]);

  useEffect(() => {
    const watch = new ResizeObserver(([entry]) =>
      setSize({ w: Math.round(entry.contentRect.width), h: Math.round(entry.contentRect.height) }));
    watch.observe(box.current!);
    return () => watch.disconnect();
  }, []);

  const painter = useRef<Painter | null>(null);
  useEffect(() => {
    // A canvas keeps the first kind of context it was given, so each drawing gets a new one.
    const element = document.createElement("canvas");
    const made = glPainter(element, mesh, model.borders.map((line) =>
      line.map((v, i) => v * scene.fit.k + (i % 2 ? scene.fit.y : scene.fit.x))), scene.layout.radius)
      ?? flatPainter(document.createElement("canvas"), model, scene, mesh);
    canvas.current!.replaceChildren(made.element);
    painter.current = made;
    return () => made.dispose();
  }, [model, scene, mesh]);

  const small = useMemo(() => {
    const rect = SMALL_MAP[width];
    return { ...rect, height: (rect.w * 610) / 975 };
  }, [width]);

  // Paint on every scroll frame and on every choice. Nothing here runs on a timer.
  useEffect(() => {
    const brush = painter.current!;
    if (!size.w) return;
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    brush.resize(size.w, size.h, ratio);
    const surface = brush.element;
    surface.style.width = `${size.w}px`;
    surface.style.height = `${size.h}px`;
    const root = box.current!.closest<HTMLElement>(".stage")!;
    const says = Array.from(root.querySelectorAll<HTMLElement>(".say"));
    const layers = Array.from(root.querySelectorAll<HTMLElement>("[data-show]"));
    const name = root.querySelector<HTMLElement>(".name")!;
    const rings = Array.from(root.querySelectorAll<SVGPathElement>(".ring"));
    const smallRing = root.querySelector<SVGPathElement>(".ring-small")!;
    const still = reducedMotion();
    const mini = root.querySelector<HTMLCanvasElement>(".mini")!;
    let queued = 0, shown = -1, painted: "map" | "dots" | null = null;

    // The small map's place: the map's own units shrunk into its rectangle.
    const shrink = small.w / (975 * scene.fit.k);
    const smallView = {
      scale: shrink * place.s,
      x: -scene.fit.x * shrink * place.s,
      y: -scene.fit.y * shrink * place.s,
    };
    // The small map beside the piles is painted once for each choice and kept as a picture.
    const wide = Math.ceil(small.w * place.s), tall = Math.ceil(small.height * place.s);
    mini.width = wide * ratio;
    mini.height = tall * ratio;
    mini.style.cssText = `left:${px(small.x)}px;top:${py(small.y)}px;width:${wide}px;height:${tall}px`;
    brush.clear();
    brush.colors(colors.map);
    brush.draw(0, 0, smallView, 1);
    mini.getContext("2d")!.drawImage(surface, 0, 0, wide * ratio, tall * ratio, 0, 0, wide * ratio, tall * ratio);
    const county = ringed === null ? null : model.counties[ringed];
    const open = county !== null && county.since !== null && county.top < county.since;
    const paint = (p: number) => {
      const t1 = ease(p), t2 = ease(p - 1);
      const wanted = p < 0.5 ? "map" : "dots";
      brush.clear();
      mini.style.opacity = String(t1);
      if (wanted !== painted) {
        brush.colors(colors[wanted]);
        painted = wanted;
      }
      brush.draw(t1, t2, { scale: place.s, x: place.x, y: place.y }, 1);
      const mark = ringed === null ? null : frameAt(scene, p, (i) => model.counties[i].now).mark(ringed);
      name.hidden = mark === null;
      for (const ring of [...rings, smallRing]) ring.style.display = mark === null ? "none" : "";
      if (mark) {
        const r = Math.max(mark.r * place.s + 3, 9);
        rings.forEach((ring) => ring.setAttribute("d", ringPath(px(mark.x), py(mark.y), r, open)));
        const home = frameAt(scene, 0).mark(ringed!);
        smallRing.setAttribute("d", ringPath(px(small.x) + smallView.x + home.x * smallView.scale, py(small.y) + smallView.y + home.y * smallView.scale, 7, open));
        smallRing.style.opacity = String(t1);
        const left = px(mark.x) + r + 3, over = left + name.offsetWidth > size.w - Math.max(4, margin);
        name.style.left = `${Math.max(2, margin, over ? px(mark.x) - r - 3 - name.offsetWidth : left)}px`;
        name.style.top = `${Math.max(0, py(mark.y) - name.offsetHeight - 6)}px`;
      }
      for (const say of says) {
        const o = Math.max(0, 1 - Math.abs(p - Number(say.dataset.step)) * 1.8);
        say.style.opacity = String(o);
        say.style.visibility = o || say.dataset.step === "0" ? "visible" : "hidden";
      }
      for (const layer of layers) {
        const step = Number(layer.dataset.show);
        const o = Math.max(0, 1 - Math.abs(p - step) * 2.5);
        layer.style.opacity = String(o);
        layer.style.visibility = o ? "visible" : "hidden";
      }
    };

    const render = () => {
      queued = 0;
      let p = progressAt(window.scrollY, window.innerHeight);
      // With reduced motion: three still pictures, each fading into the next.
      if (still) p = Math.round(p);
      // A shape at rest is not painted again.
      if (p === shown) return;
      if (still && shown >= 0) {
        const old = document.createElement("canvas");
        old.width = surface.width;
        old.height = surface.height;
        old.getContext("2d")!.drawImage(surface, 0, 0);
        old.style.cssText = `position:absolute;left:0;top:0;width:${size.w}px;height:${size.h}px;pointer-events:none;transition:opacity .4s`;
        canvas.current!.append(old);
        requestAnimationFrame(() => { old.style.opacity = "0"; });
        window.setTimeout(() => old.remove(), 450);
      }
      shown = p;
      paint(p);
    };
    const onScroll = () => { queued ||= requestAnimationFrame(render); };
    render();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => {
      window.removeEventListener("scroll", onScroll);
      cancelAnimationFrame(queued);
    };
  }, [model, scene, mesh, size, colors, ringed, small, view.county]);

  const touch = (event: React.MouseEvent) => {
    const bounds = canvas.current!.getBoundingClientRect();
    const x = (event.clientX - bounds.left - place.x) / place.s, y = (event.clientY - bounds.top - place.y) / place.s;
    const p = progressAt(window.scrollY, window.innerHeight);
    const people = (i: number) => model.counties[i].now;
    const i = nearest(scene, p, x, y, people);
    const mark = frameAt(scene, Math.round(p), people).mark(i);
    // A press on bare paper chooses nothing.
    if ((Math.hypot(mark.x - x, mark.y - y) - mark.r) * place.s < 28) onChoose(i);
  };

  const noteAt = (note: (typeof NOTES)[number]) => {
    const mark = frameAt(scene, note.step, (i) => model.counties[i].now).mark(model.index.get(note.fips[width])!);
    const [lx, ly] = note.at[width];
    const edge = Math.max(8, margin), wide = Math.min(236, size.w - 2 * edge);
    const left = Math.min(Math.max(edge, px(lx ?? mark.x) - wide / 2), size.w - wide - edge);
    return { x: px(mark.x), y: py(mark.y), lx: left + wide / 2, ly: py(ly), left, wide };
  };
  const f = model.atlas.facts;
  const early = YEARS.indexOf(1950);

  const onKey = (event: React.KeyboardEvent) => {
    const step = keyStep(model, nav, event.key);
    if (!step.handled) return;
    event.preventDefault();
    setNav(step.nav);
    if (step.choose !== undefined) onChoose(step.choose);
  };

  const axisKey = (event: React.KeyboardEvent<HTMLDivElement>) => {
    const move = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    if (!move) return;
    event.preventDefault();
    const next = (toolbar + move + YEARS.length) % YEARS.length;
    setToolbar(next);
    (event.currentTarget.children[next] as HTMLElement).focus();
  };

  return (
    <div className={`picture ${width}`} ref={box}>
      <div
        className="marks" tabIndex={0} role="application" aria-describedby="how-keys long"
        aria-label={`Picture of ${n(f.counties)} counties, one mark each, colored by the census of the largest count`}
        onKeyDown={onKey} onBlur={() => setNav(startNav())}
      >
        <div className="sheet" ref={canvas} onClick={touch} />
      </div>
      <p className="hidden" id="how-keys">Arrow keys go from state to state, Enter goes into its counties, Escape comes
        out. The same counts are in words and in a table below.</p>
      <p className="hidden" aria-live="assertive">{announce(model, nav)}</p>
      {nav.level !== "idle" && <p className="heard" aria-hidden="true">{announce(model, nav)}</p>}

      <canvas className="mini" aria-hidden="true" />
      <svg className="rings" aria-hidden="true">
        <path className="ring halo" /><path className="ring" /><path className="ring-small" />
      </svg>

      {size.w > 0 && (
        <>
          {NOTES.map((note) => {
            const at = noteAt(note);
            return (
              <div key={note.step} className="note" data-show={note.step}>
                <svg aria-hidden="true"><line x1={at.x} y1={at.y} x2={at.lx} y2={at.ly + 2} /></svg>
                <p style={{ left: at.left, bottom: size.h - at.ly, width: at.wide }}>{note.words(model)}</p>
              </div>
            );
          })}
          <div data-show="1">
            {f.byCensus.map((count, k) => (
              <span key={k} className="tally" style={{ left: Math.min(px(columns[k]), size.w - Math.max(20, margin + 18)), top: py(tops.pile[k]) - 20 }}>{n(count)}</span>
            ))}
            <span className="caption" style={{ left: px(small.x), top: py(small.y + small.height) }}>
              {view.decade ? `Counties largest in ${view.decade}` : "The same counties on the map"}
            </span>
          </div>
          <div data-show="2">
            <span className="share last" style={{ right: size.w - px(W) + 2, top: py(tops.people[12]) - 36 }}>
              <b>{share(f.peopleAtLargest, f.people)} in 100</b> people
            </span>
            <span className="share early" style={{
              left: px(columns[0] - (columns[1] - columns[0]) / 2), width: (columns[1] - columns[0]) * (early + 1) * place.s,
              top: py(Math.min(...tops.people.slice(0, early + 1))) - 78,
            }}>
              <b>{share(f.peoplePeakedBy1950, f.people)} in 100</b> people: largest by {YEARS[early]}
            </span>
            <span className="caption" style={{ left: px(small.x), top: py(small.y + small.height) }}>
              {view.decade ? `Counties largest in ${view.decade}` : "The same counties on the map"}
            </span>
          </div>
        </>
      )}
      <span className="name" hidden>{label || (ringed === null ? "" : model.counties[ringed].name)}</span>

      <div className="axis" role="toolbar" aria-label="Census of the largest count. Choose one to keep only its counties."
           onKeyDown={axisKey} style={{ top: py(base) + 2 }}>
        {YEARS.map((year, k) => (
          <button
            key={year} tabIndex={k === toolbar ? 0 : -1} aria-pressed={view.decade === year}
            style={{ left: px(columns[k]), width: (columns[1] - columns[0]) * place.s }}
            onFocus={() => setToolbar(k)}
            onClick={() => onDecade(view.decade === year ? null : year)}
          >
            <i style={{ background: SHADES[shadeOf(year)] }} className={year === 2020 ? "now" : ""} />
            {year}
          </button>
        ))}
      </div>
    </div>
  );
}
