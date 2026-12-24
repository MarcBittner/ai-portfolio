import { useMemo } from "react";
import type { Estate } from "./core/estate";
import { mondayDate, weekendDate } from "./core/pack";
import { capacity, rate, type Config, type Review, type Waves } from "./core/rules";

const COL = 232, GAP = 34, TOP = 74, DOT = 13, PER_ROW = 16;
export const day = (iso: string) => new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });

interface Props {
  estate: Estate;
  cfg: Config;
  waves: Waves;
  review: Review;
  firstFriday: string;
  selected: string | null;
  onSelect: (a: string | null) => void;
}

/** Weekends as columns. Each shared mailbox sits with the people who moved with it; a red line is access that stops. */
export function WaveMap({ estate, cfg, waves, review, firstFriday, selected, onSelect }: Props) {
  const layout = useMemo(() => {
    const at = new Map<string, { x: number; y: number; col: number }>();
    const heads: { address: string; label: string; x: number; y: number }[] = [];
    let bottom = 0;
    const best = new Map<string, { mailbox: string; use: number }>();
    for (const l of estate.links) {
      const box = estate.mailboxes.find((m) => m.address === l.mailbox)!;
      if (box.kind !== "User" && waves[l.person] === waves[l.mailbox] && rate(l) > (best.get(l.person)?.use ?? 0)) best.set(l.person, { mailbox: l.mailbox, use: rate(l) });
    }
    for (const w of review.weekends) {
      const x0 = (w.weekend - 1) * (COL + GAP) + 12;
      let y = TOP + 18;
      const here = estate.mailboxes.filter((m) => waves[m.address] === w.weekend);
      const place = (list: typeof here) => {
        list.forEach((m, i) => at.set(m.address, { x: x0 + 6 + (i % PER_ROW) * DOT, y: y + Math.floor(i / PER_ROW) * DOT, col: w.weekend }));
        y += Math.ceil(list.length / PER_ROW) * DOT;
      };
      for (const box of here.filter((m) => m.kind !== "User")) {
        const crew = here.filter((m) => best.get(m.address)?.mailbox === box.address);
        at.set(box.address, { x: x0 + 5, y, col: w.weekend });
        heads.push({ address: box.address, label: box.name, x: x0, y });
        y += 15;
        place(crew);
        y += crew.length ? 8 : 4;
      }
      const alone = here.filter((m) => m.kind === "User" && !best.has(m.address));
      if (alone.length) {
        heads.push({ address: "", label: "Moving without a shared mailbox", x: x0, y });
        y += 15;
        place(alone);
      }
      bottom = Math.max(bottom, y);
    }
    return { at, heads, height: Math.max(bottom + 8, 220) };
  }, [estate, waves, review]);

  const { at, heads, height } = layout;
  const width = review.weekends.length * (COL + GAP) - GAP + 2;
  const touching = selected ? review.splits.filter((s) => s.link.person === selected || s.link.mailbox === selected) : [];
  const near = new Set(touching.flatMap((s) => [s.link.person, s.link.mailbox]));
  const hurt = new Set(review.people);
  const pick = (address: string) => ({
    role: "button", tabIndex: 0, onClick: () => onSelect(address === selected ? null : address),
    onKeyDown: (e: React.KeyboardEvent) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onSelect(address === selected ? null : address); } },
  });

  return (
    <div className="scroll map" tabIndex={0} role="group" aria-label="Weekends as columns, with the access each split cuts">
      <svg width={width} height={height + 58} viewBox={`0 0 ${width} ${height + 58}`}>
        {review.weekends.map((w) => {
          const x = (w.weekend - 1) * (COL + GAP), cap = capacity(cfg, w.weekend), done = w.weekend < cfg.next;
          const over = !done && w.people > cap, closed = cfg.blackouts.filter((b) => b.weekend === w.weekend).map((b) => b.department);
          return (
            <g key={w.weekend}>
              <rect x={x + 1} y={1} width={COL} height={height} rx={4} className={done ? "col done" : "col"} />
              <text x={x + 12} y={23} className="h">{`Weekend ${w.weekend}`}</text>
              <text x={x + COL - 10} y={23} className="date" textAnchor="end">{done ? "moved" : `Fri ${day(weekendDate(firstFriday, w.weekend))}`}</text>
              <text x={x + 12} y={42} className={over ? "small bad" : "small"}>
                {done ? `${w.people} people` : `${w.people} of ${cap} people`}, {Math.round(w.sizeGB)} GB
              </text>
              {closed.length > 0 && <text x={x + 12} y={71} className="small">Closed for {closed[0]}{closed.length > 1 ? ` and ${closed.length - 1} more` : ""}</text>}
              <rect x={x + 12} y={51} width={COL - 24} height={5} className="track" />
              <rect x={x + 12} y={51} width={(COL - 24) * Math.min(1, cap ? w.people / cap : 1)} height={5} className={over ? "fill bad" : "fill"} />
              {w.weekend < review.weekends.length && (
                <>
                  <text x={x + 12} y={height + 24} className={w.lockedOut.length ? "monday bad" : "monday"}>
                    {w.lockedOut.length ? `${w.lockedOut.length} people locked out` : w.monday.length ? "Nobody locked out" : "Nothing breaks"}
                  </text>
                  <text x={x + 12} y={height + 42} className="small">{`on Monday ${day(mondayDate(firstFriday, w.weekend))}`}</text>
                </>
              )}
              {w.weekend === review.weekends.length && <text x={x + 12} y={height + 24} className="monday">Everyone is together</text>}
            </g>
          );
        })}
        {review.splits.map((s) => {
          const a = at.get(s.link.person)!, b = at.get(s.link.mailbox)!;
          const [l, r] = a.col < b.col ? [a, b] : [b, a];
          const mid = Math.max(40, (r.x - l.x) / 2);
          const on = !selected || touching.includes(s);
          const used = s.link.days === null || s.link.days > 0;
          return (
            <path key={`${s.link.person}|${s.link.mailbox}`} d={`M${l.x} ${l.y}C${l.x + mid} ${l.y} ${r.x - mid} ${r.y} ${r.x} ${r.y}`}
              className={!s.stops ? "link step" : used ? "link stop" : "link unused"} strokeWidth={used ? 0.8 + rate(s.link) * 1.8 : 0.8} opacity={on ? (used ? 0.75 : 0.5) : 0.06} />
          );
        })}
        {heads.map((h) =>
          h.address ? (
            <g key={h.address} className={`box${selected && h.address !== selected && !near.has(h.address) ? " dim" : ""}`} {...pick(h.address)} aria-label={`${h.label}, mailbox without a person`}>
              <rect x={h.x - 2} y={h.y - 9} width={COL - 18} height={17} className="hit" />
              <rect x={h.x} y={h.y - 5} width={10} height={10} className={h.address === selected ? "sq on" : "sq"} />
              <text x={h.x + 16} y={h.y + 4} className="label">{h.label}</text>
            </g>
          ) : (
            <text key={h.label + h.x} x={h.x} y={h.y + 4} className="small">{h.label}</text>
          ),
        )}
        {estate.mailboxes.filter((m) => m.kind === "User").map((m) => {
          const p = at.get(m.address)!;
          return (
            <g key={m.address} {...pick(m.address)} aria-label={`${m.name}, ${m.department}`} className={selected && m.address !== selected && !near.has(m.address) ? "dim" : ""}>
              <rect x={p.x - DOT / 2} y={p.y - DOT / 2} width={DOT} height={DOT} className="hit" />
              <circle cx={p.x} cy={p.y} r={m.address === selected ? 5.5 : 4.2} className={hurt.has(m.address) ? "dot hurt" : "dot"} />
              <title>{`${m.name}, ${m.department}`}</title>
            </g>
          );
        })}
      </svg>
    </div>
  );
}
