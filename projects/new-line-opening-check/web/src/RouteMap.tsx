import type { Opening } from "./plan";
import { START, type Site } from "./site";

const W = 150, H = 44, GX = 58, GY = 14;

/** Rooms on top, network below, one column for each step it takes to get there. */
function layout(site: Site) {
  const depth = new Map<string, number>([[START, 0]]);
  for (let more = true; more; ) {
    more = false;
    for (const w of site.ways) {
      const before = [w.from, ...w.needs].map((x) => depth.get(x));
      if (depth.has(w.to) || before.some((d) => d === undefined)) continue;
      depth.set(w.to, Math.max(...(before as number[])) + 1);
      more = true;
    }
  }
  const lane = new Map<string, "doors" | "network">([[START, "doors"]]);
  for (const w of site.ways) if (depth.has(w.to) && lane.get(w.to) !== "doors") lane.set(w.to, w.list);
  const at = new Map<string, { x: number; y: number }>(), tall = { doors: 0, network: 0 };
  const rows: Record<string, number> = {};
  for (const n of depth.keys()) { const k = `${lane.get(n)} ${depth.get(n)}`; rows[k] = (rows[k] ?? 0) + 1; tall[lane.get(n)!] = Math.max(tall[lane.get(n)!], rows[k]); }
  const seen: Record<string, number> = {}, split = 34 + tall.doors * (H + GY) + 6;
  for (const n of depth.keys()) {
    const l = lane.get(n)!, k = `${l} ${depth.get(n)}`, i = seen[k] ?? 0;
    seen[k] = i + 1;
    at.set(n, { x: 12 + depth.get(n)! * (W + GX), y: (l === "doors" ? 34 : split + 34) + i * (H + GY) });
  }
  return { at, split, width: 24 + (Math.max(...depth.values()) + 1) * (W + GX) - GX, height: split + 34 + Math.max(1, tall.network) * (H + GY) };
}

const lines = (s: string) => { const out = [""]; for (const w of s.split(" ")) { if ((out[out.length - 1] + " " + w).trim().length > 19 && out[out.length - 1]) out.push(w); else out[out.length - 1] = `${out[out.length - 1]} ${w}`.trim(); } return out.length > 2 ? [out[0], `${out.slice(1).join(" ").slice(0, 17)}…`] : out; };

export default function RouteMap({ site, opening }: { site: Site; opening: Opening | null }) {
  const { at, split, width, height } = layout(site), on = new Set(opening?.route.flatMap((w) => [w.from, w.to]) ?? []);
  const line = (a: string, b: string) => {
    const p = at.get(a), q = at.get(b);
    if (!p || !q) return "";
    if (p.x === q.x) { const down = q.y > p.y; return `M${p.x + W / 2} ${p.y + (down ? H : 0)} L${q.x + W / 2} ${q.y + (down ? 0 : H)}`; }
    const right = q.x > p.x, x1 = p.x + (right ? W : 0), x2 = q.x + (right ? 0 : W), y1 = p.y + H / 2, y2 = q.y + H / 2, c = right ? 30 : -30;
    return `M${x1} ${y1} C${x1 + c} ${y1} ${x2 - c} ${y2} ${x2} ${y2}`;
  };
  return <><p className="small sideways">Push the map sideways to see all of it.</p><div className="scroll" tabIndex={0} role="region" aria-label="Map of rooms and network, scrolls sideways">
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} role="img" aria-label={opening ? `Route: ${opening.route.map((w) => w.to).join(", ")}` : "Rooms and network parts"}>
      <defs><marker id="tip" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L8 4L0 8z" fill="#c4320a" /></marker></defs>
      <rect className="lane-doors" x="0" y="0" width={width} height={split} /><rect className="lane-network" x="0" y={split} width={width} height={height - split} />
      <text className="lane-name" x="12" y="22">BUILDING: door list</text><text className="lane-name" x="12" y={split + 22}>NETWORK: network list</text>
      {site.ways.map((w) => <path key={w.id} className="edge" d={line(w.from, w.to)} />)}
      {opening?.route.map((w) => <g key={w.id}>{w.needs.map((n) => <path key={n} className="need" d={line(n, w.to)} />)}<path className="hot" d={line(w.from, w.to)} markerEnd="url(#tip)" /></g>)}
      {[...at].map(([n, p]) => { const t = lines(n), thing = site.things.includes(n); return <g key={n} className={`node${on.has(n) ? " on" : ""}${thing ? " thing" : ""}`}>
        <title>{n}</title><rect x={p.x} y={p.y} width={W} height={H} rx="4" />{t.map((s, i) => <text key={i} x={p.x + W / 2} y={p.y + H / 2 + 5 + (i - (t.length - 1) / 2) * 16} textAnchor="middle">{s}</text>)}</g>; })}
    </svg></div></>;
}
