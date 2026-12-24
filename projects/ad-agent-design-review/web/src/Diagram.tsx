import type { Placement, Review, Start } from "./types";
import { clip, edgePath, layout, NODE, onPath } from "./view";

const KIND = { read: "reads", model: "model", act: "acts", reply: "replies", memory: "remembers" };

export default function Diagram({ review, path, controls }: { review: Review; path: string[]; controls: Start["controls"] }) {
  const { boxes, width, height } = layout(review.steps);
  const placed = (id: string) => review.placed.filter((p: Placement) => p.at === id);
  const edges = review.steps.flatMap((s) => s.from.map((f) => ({ from: f, to: s.id, hot: onPath(path, f, s.id) })));
  edges.sort((a, b) => Number(a.hot) - Number(b.hot));
  return (
    <div className="scroll">
      <svg viewBox={`0 0 ${width} ${height}`} style={{ minWidth: Math.round(width * 0.82), maxWidth: Math.round(width * 1.25) }} role="img"
        aria-label={`Flow of ${review.name}. ${path.length ? `Marked path: ${path.join(", ")}.` : "No open path."}`}>
        <defs>
          {["cold", "hot"].map((k) => (
            <marker key={k} id={`tip-${k}`} viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" markerUnits="userSpaceOnUse" orient="auto">
              <path d="M0 0L8 4L0 8z" className={`tip ${k}`} />
            </marker>
          ))}
        </defs>
        {edges.map((e) => (
          <path key={`${e.from}>${e.to}`} className={`edge ${e.hot ? "hot" : "cold"}`} markerEnd={`url(#tip-${e.hot ? "hot" : "cold"})`}
            d={edgePath(boxes.get(e.from)!, boxes.get(e.to)!, height)} />
        ))}
        {review.steps.map((s) => {
          const b = boxes.get(s.id)!;
          const on = placed(s.id);
          const note = on.length ? on.map((p) => controls[p.use].title).join(", ")
            : s.kind === "model" ? s.what + (s.fallback ? `, else ${s.fallback}` : "")
            : s.outside_text ? "text from others" : s.kind === "memory" ? (s.what === "shared" ? "shared by all callers" : "one per caller") : "";
          return (
            <g key={s.id} transform={`translate(${b.x} ${b.y})`} className={`node ${s.kind} ${path.includes(s.id) ? "hot" : ""} ${on.length ? "guarded" : ""}`}>
              <title>{`${s.id}: ${s.title}. ${note}`}</title>
              <rect width={NODE.w} height={NODE.h} rx="4" />
              <text x="10" y="17" className="kind">{KIND[s.kind]} · {clip(s.id, 15)}</text>
              <text x="10" y="33" className="name">{clip(s.kind === "model" ? "Language model" : s.kind === "memory" ? "Agent memory" : s.kind === "reply" ? "Answer to the caller" : s.title, 24)}</text>
              <text x="10" y="49" className="note">{clip(note, 30)}</text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}
