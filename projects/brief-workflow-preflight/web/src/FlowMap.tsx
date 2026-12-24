import { useEffect, useMemo, useRef } from "react";
import { layout } from "./core/layout";
import { kindOf, shortType, toolsOf } from "./core/nodes";
import type { Finding } from "./core/rules";
import type { Setup, Workflow } from "./core/types";

const W = 150;
const H = 62;
const GAP_X = 34;
const GAP_Y = 30;
const PAD = 14;

function wrap(name: string, width = 19): string[] {
  const lines = [""];
  for (const word of name.split(" ")) {
    const last = lines[lines.length - 1];
    if (last && last.length + word.length + 1 > width) lines.push(word);
    else lines[lines.length - 1] = last ? `${last} ${word}` : word;
  }
  const cut = lines.slice(0, 2).map((l) => (l.length > width + 1 ? `${l.slice(0, width)}…` : l));
  if (lines.length > 2) cut[1] = `${cut[1].slice(0, width - 1)}…`;
  return cut;
}

interface Props {
  wf: Workflow;
  setup: Setup;
  findings: Finding[];
  selected?: Finding;
  ran: Set<string>;
  onPick(node: string): void;
}

export default function FlowMap({ wf, setup, findings, selected, ran, onPick }: Props) {
  const spots = useMemo(() => layout(wf), [wf]);
  const at = (name: string) => {
    const s = spots.get(name)!;
    return { x: PAD + s.column * (W + GAP_X), y: PAD + s.lane * (H + GAP_Y) };
  };
  const columns = Math.max(0, ...[...spots.values()].map((s) => s.column)) + 1;
  const lanes = Math.max(0, ...[...spots.values()].map((s) => s.lane)) + 1;
  const width = PAD * 2 + columns * (W + GAP_X) - GAP_X;
  const height = PAD * 2 + lanes * (H + GAP_Y) - GAP_Y;
  const hot = new Set(selected?.path.map((e) => `${e.from}|${e.output}|${e.to}`));
  const hotNodes = new Set(selected ? [...selected.path.flatMap((e) => [e.from, e.to]), selected.node] : []);

  const links = Object.entries(wf.connections).flatMap(([from, slots]) =>
    (slots.main ?? []).flatMap((slot, output) => (slot ?? []).map((t) => ({ from, output, to: t.node }))),
  ).filter((l) => spots.has(l.from) && spots.has(l.to));
  links.sort((a, b) => Number(hot.has(`${a.from}|${a.output}|${a.to}`)) - Number(hot.has(`${b.from}|${b.output}|${b.to}`)));

  // On a phone only a part of the map fits, so it moves to the step the open problem is about.
  const box = useRef<HTMLDivElement>(null);
  const focus = selected?.node;
  useEffect(() => {
    const el = box.current;
    const spot = focus ? spots.get(focus) : undefined;
    if (!el || !spot) return;
    const middle = ((PAD + spot.column * (W + GAP_X) + W / 2) / width) * el.scrollWidth;
    el.scrollTo({ left: middle - el.clientWidth / 2, behavior: "smooth" });
  }, [focus, spots, width]);

  return (
    <div className="map" ref={box} tabIndex={0} role="region" aria-label="Workflow map, scrolls sideways">
      <svg viewBox={`0 0 ${width} ${height}`} style={{ minWidth: Math.min(width, columns * 122), maxWidth: width * 1.15 }}>
        {links.map((l) => {
          const a = at(l.from);
          const b = at(l.to);
          const x1 = a.x + W;
          const y1 = a.y + H / 2;
          const y2 = b.y + H / 2;
          const back = b.x <= a.x;
          const d = back
            ? `M${a.x + W / 2} ${a.y + H} C${a.x + W / 2} ${a.y + H + 26} ${b.x + W / 2} ${b.y + H + 26} ${b.x + W / 2} ${b.y + H}`
            : `M${x1} ${y1} C${x1 + 17} ${y1} ${b.x - 17} ${y2} ${b.x} ${y2}`;
          const id = `${l.from}|${l.output}|${l.to}`;
          const branch = shortType(wf.nodes.find((n) => n.name === l.from)!) === "if";
          return (
            <g key={id} className={hot.has(id) ? "link hot" : "link"}>
              <path d={d} />
              {branch && !back && <text x={x1 + 4} y={y1 + (y2 < y1 ? -10 : y2 > y1 ? 19 : -6)}>{l.output === 0 ? "yes" : "no"}</text>}
            </g>
          );
        })}
        {wf.nodes.filter((n) => spots.has(n.name)).map((n) => {
          const { x, y } = at(n.name);
          const problems = findings.filter((f) => f.node === n.name && f.severity === "stop").length;
          const tools = toolsOf(wf, n, setup);
          const sub = n.disabled ? "switched off" : tools[0]?.name ?? { trigger: "starts the run", logic: "step inside n8n", code: "own code", service: "", note: "" }[kindOf(n)];
          const lines = wrap(n.name);
          const classes = ["node", problems && "bad", hotNodes.has(n.name) && "hot", n.id?.startsWith("preflight-") && "added"].filter(Boolean).join(" ");
          return (
            <g key={n.name} className={classes} transform={`translate(${x} ${y})`} onClick={() => onPick(n.name)}>
              <title>{`${n.name}${sub ? `: ${sub}` : ""}`}</title>
              <rect width={W} height={H} rx={6} />
              {lines.map((l, i) => <text key={i} x={10} y={lines.length === 1 ? 25 : 18 + i * 15}>{l}</text>)}
              <text className="sub" x={10} y={53}>{sub.length > 22 ? `${sub.slice(0, 21)}…` : sub}</text>
              {ran.has(n.name) && <circle cx={W - 11} cy={12} r={4} />}
              {problems > 0 && <g transform={`translate(${W - 4} ${H - 4})`}><circle className="count" r={10} /><text className="count" textAnchor="middle" y={4}>{problems}</text></g>}
            </g>
          );
        })}
      </svg>
    </div>
  );
}
