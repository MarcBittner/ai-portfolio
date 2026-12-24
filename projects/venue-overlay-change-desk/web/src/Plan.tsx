import { useRef, useState, type PointerEvent } from "react";
import type { Result } from "./core/evaluate";
import { targets } from "./core/views";
import type { Check, Item, Op, Project, Rect } from "./core/types";

const CHAR = 4.7, LINE = 9.5;

/** Breaks a name into lines that fit inside the item, or returns null when it has to go beside it. */
function wrap(name: string, w: number, d: number): string[] | null {
  const lines: string[] = [];
  for (const word of name.split(" ")) {
    const last = lines[lines.length - 1];
    if (last !== undefined && (last.length + 1 + word.length) * CHAR <= w - 2) lines[lines.length - 1] = `${last} ${word}`;
    else lines.push(word);
  }
  return lines.every((l) => l.length * CHAR <= w - 2) && lines.length * LINE <= d - 2 ? lines : null;
}

const grow = (r: Rect, by: number): Rect => ({ x: r.x - by, y: r.y - by, w: r.w + 2 * by, d: r.d + 2 * by });

function frame(marks: Check["marks"], site: Rect): Rect {
  const x = Math.min(...marks.map((m) => m.rect.x)), y = Math.min(...marks.map((m) => m.rect.y));
  const x2 = Math.max(...marks.map((m) => m.rect.x + m.rect.w)), y2 = Math.max(...marks.map((m) => m.rect.y + m.rect.d));
  const w = Math.min(site.w, Math.max(x2 - x + 90, 230)), d = Math.min(site.d, (w * site.d) / site.w);
  const w2 = Math.max(w, Math.min(site.w, ((y2 - y + 60) * site.w) / site.d)), d2 = Math.max(d, (w2 * site.d) / site.w);
  const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, v));
  return { x: clamp((x + x2) / 2 - w2 / 2, site.x, site.x + site.w - w2), y: clamp((y + y2) / 2 - d2 / 2, site.y, site.y + site.d - d2), w: w2, d: d2 };
}

const opId = (op: Op) => (op.action === "add" ? op.item.id : op.id);

interface Props {
  project: Project; result: Result; focus: Check | null; openId: string | null;
  onDrag: (id: string, dx: number, dy: number, done: boolean) => void; onPick: (id: string) => void;
}

export function Plan({ project, result, focus, openId, onDrag, onPick }: Props) {
  const svg = useRef<SVGSVGElement>(null);
  const [from, setFrom] = useState<{ x: number; y: number; id: string } | null>(null);
  const b = project.brief;
  const site: Rect = { x: -14, y: -14, w: b.siteW + 28, d: b.siteD + 28 };
  const view = focus?.marks.length ? frame(focus.marks, site) : site;
  const text = Math.max(1, b.siteW / 640) * Math.sqrt(view.w / site.w);
  const owner = new Map<string, string>();
  for (const r of project.requests) if (result.ids.includes(r.id)) for (const op of r.ops) owner.set(opId(op), r.id);
  const now = new Set(result.plan.map((i) => i.id));
  const ghosts = project.plan.filter((i) => owner.has(i.id) && (!now.has(i.id) || result.plan.find((p) => p.id === i.id) !== i));
  const marks = focus ? focus.marks : result.checks.filter((c) => !c.ok && c.id !== "seats" && c.id !== "wheelchair").flatMap((c) => c.marks);
  const blocked = result.analysis.views.flatMap((v) => v.blocked).slice(0, 4000);
  const field = result.plan.find((i) => i.kind === "field")!;

  /** Measured from where the pointer went down, so a page that grows while dragging does not move the item. */
  const step = (e: PointerEvent, done: boolean) => {
    if (!from) return;
    const feet = 1 / svg.current!.getScreenCTM()!.a;
    onDrag(from.id, Math.round((e.clientX - from.x) * feet), Math.round((e.clientY - from.y) * feet), done);
    if (done) setFrom(null);
  };
  const order: Item["kind"][] = ["lane", "field", "stand", "building", "structure", "vehicle", "tent", "generator", "wheelchair", "camera", "gate"];
  const drawn = [...result.plan].sort((p, q) => order.indexOf(p.kind) - order.indexOf(q.kind));

  return (
    <div className={`scroll ${focus?.marks.length ? "close" : ""}`}>
      <svg ref={svg} className="plan" viewBox={`${view.x} ${view.y} ${view.w} ${view.d}`} role="img" aria-label={`Site plan of ${project.venue}, revision ${project.revision}`}
        onPointerMove={(e) => step(e, false)} onPointerUp={(e) => step(e, true)} onPointerCancel={() => { if (from) onDrag(from.id, 0, 0, true); setFrom(null); }}>
        <defs>
          <pattern id="rowsH" width="6" height="5.5" patternUnits="userSpaceOnUse"><path d="M0 0H6" className="rowline" /></pattern>
          <pattern id="rowsV" width="5.5" height="6" patternUnits="userSpaceOnUse"><path d="M0 0V6" className="rowline" /></pattern>
        </defs>
        <rect x={0} y={0} width={b.siteW} height={b.siteD} className="site" />
        {drawn.map((i) => {
          const req = owner.get(i.id);
          const mine = !!req && req === openId;
          const drag = mine && i.kind !== "gate";
          const small = 7.6 * text;
          const deck = i.kind === "wheelchair" ? result.analysis.views.find((v) => v.id === i.id) : undefined;
          const label = i.kind === "lane" || deck ? null : wrap(i.name, i.w / text, i.d / text);
          const cx = i.x + i.w / 2, cy = i.y + (i.kind === "field" ? i.d / 4 : i.d / 2);
          const beside = !label && i.kind !== "lane" && !deck;
          const nearSouth = i.y > b.siteD - 20 * text, nearEast = i.x > b.siteW - 20 * text, nearWest = i.x + i.w < 20 * text;
          return (
            <g key={i.id} className={`item ${i.kind} ${req ? "changed" : ""} ${mine ? "mine" : ""} ${drag ? "drag" : ""}`}
              onPointerDown={(e) => { if (!req) return; onPick(req); if (!drag) return; e.preventDefault(); svg.current!.setPointerCapture(e.pointerId); setFrom({ x: e.clientX, y: e.clientY, id: req }); }}>
              <title>{`${i.name}: ${i.w} x ${i.d} ft at ${i.x}, ${i.y}${i.h ? `, ${i.h} ft high` : ""}${req ? ` (${req})` : ""}`}</title>
              <rect x={i.x} y={i.y} width={i.w} height={i.d} />
              {i.kind === "stand" && <rect x={i.x} y={i.y} width={i.w} height={i.d} fill={i.w >= i.d ? "url(#rowsH)" : "url(#rowsV)"} style={{ fill: i.w >= i.d ? "url(#rowsH)" : "url(#rowsV)" }} />}
              {label && label.map((l, n) => <text key={n} x={cx} y={cy + (n - (label.length - 1) / 2) * LINE * text + 2.6 * text} fontSize={8 * text}>{l}</text>)}
              {i.kind === "lane" && (i.w >= i.d
                ? <text x={i.x + 34 * text} y={cy + 2.6 * text} fontSize={small}>{i.name}</text>
                : <text x={cx} y={i.y + i.d - 60 * text} fontSize={small} transform={`rotate(-90 ${cx} ${i.y + i.d - 60 * text})`}>{i.name}</text>)}
              {beside && <text x={nearEast ? i.x - 3 : nearWest ? i.x + i.w + 3 : cx} y={nearEast || nearWest ? cy + 2.6 * text : nearSouth ? i.y - 3 * text : i.y + i.d + 8 * text}
                textAnchor={nearEast ? "end" : nearWest ? "start" : "middle"} fontSize={small}>{i.name}</text>}
            </g>
          );
        })}
        {ghosts.map((i) => <rect key={`g${i.id}`} x={i.x} y={i.y} width={i.w} height={i.d} className="ghost" />)}
        {targets(field).map(([x, y]) => <path key={`${x}${y}`} d={`M${x - 3} ${y}h6M${x} ${y - 3}v6`} className="aim" />)}
        {blocked.map((s, n) => <rect key={n} x={s.x - 0.8} y={s.y - 1.1} width={1.6} height={2.2} className="blocked" />)}
        {result.analysis.views.filter((v) => v.kind === "wheelchair").map((v) => {
          const i = result.plan.find((x) => x.id === v.id)!, cx = i.x + i.w / 2, cy = i.y + i.d / 2;
          return <text key={`d${v.id}`} className="deck" x={cx} y={cy + 2.4 * text} fontSize={6.6 * text} transform={i.w < i.d ? `rotate(-90 ${cx} ${cy})` : undefined}>{v.clear === v.installed ? `${v.clear} wheelchair` : `${v.clear} of ${v.installed} wheelchair`}</text>;
        })}
        {marks.map((m, n) => {
          const r = grow(m.rect, 2 * text);
          return (
            <g key={n} className="mark">
              <rect x={r.x} y={r.y} width={r.w} height={r.d} />
              <g transform={`translate(${Math.min(r.x + r.w / 2, b.siteW - 30 * text)} ${r.y + r.d + 6 * text})`}>
                <rect x={-(m.text.length * 2.7 + 4) * text} y={-5.5 * text} width={(m.text.length * 5.4 + 8) * text} height={12 * text} className="tag" />
                <text y={3.4 * text} fontSize={9 * text}>{m.text}</text>
              </g>
            </g>
          );
        })}
        <g className="north" transform={`translate(${b.siteW - 14 * text} ${b.siteD - 24 * text}) scale(${text})`}><path d="M0 -12L5 4L0 1L-5 4Z" /><text y="13" fontSize="8">N</text></g>
        <g className="north" transform={`translate(${b.siteW - 130 * text} ${b.siteD - 12 * text})`}><path d={`M0 0H${50 * text}M0 -3V3M${50 * text} -3V3`} className="bar" /><text x={25 * text} y={-3 * text} fontSize={7 * text}>{Math.round(50 * text)} ft</text></g>
      </svg>
    </div>
  );
}
