import { useLayoutEffect, useRef, useState } from "react";
import type { Desk, Lang } from "./types";
import { frame, ticks } from "./view";
import { money, num, share, WORDS } from "./words";

export function Chart({ desk, lang, onCase }: { desk: Desk; lang: Lang; onCase: (answers: number[]) => void }) {
  const box = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(560);
  useLayoutEffect(() => {
    const el = box.current!;
    const ro = new ResizeObserver(() => setW(Math.max(260, el.clientWidth)));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  const t = WORDS[lang], h = 330, L = 54, R = 10, T = 14, B = 40;
  const f = frame(desk.dots, desk.plan.deadline_weeks, desk.allowed_cost);
  const x = (v: number) => L + ((v - f.x0) / (f.x1 - f.x0)) * (w - L - R);
  const y = (v: number) => h - B - ((v - f.y0) / (f.y1 - f.y0)) * (h - T - B);
  const dx = x(desk.plan.deadline_weeks), dy = y(desk.allowed_cost);
  const kilo = (n: number) => lang === "fr" ? `${num(n / 1000, lang, 0)} k$` : `$${num(n / 1000, lang, 0)}k`;
  const colon = lang === "fr" ? " :" : ":";
  return (
    <div className="chart" ref={box}>
      <svg width={w} height={h} role="group" aria-label={t.chart}>
        <rect className="safe" x={L} y={dy} width={Math.max(0, dx - L)} height={Math.max(0, h - B - dy)} />
        {ticks(f.x0, f.x1, 5).map((v) => <text key={v} className="tick" x={x(v)} y={h - B + 17} textAnchor="middle">{num(v, lang)}</text>)}
        {ticks(f.y0, f.y1, 5).map((v) => <g key={v}><line className="grid" x1={L} x2={w - R} y1={y(v)} y2={y(v)} /><text className="tick" x={L - 7} y={y(v) + 4} textAnchor="end">{kilo(v)}</text></g>)}
        <text className="axis" x={w - R} y={h - 6} textAnchor="end">{t.weeks}</text>
        <line className="edge" x1={dx} x2={dx} y1={T} y2={h - B} />
        <line className="edge" x1={L} x2={w - R} y1={dy} y2={dy} />
        {desk.dots.map((d) => (
          <circle key={d.answers.join()} className={d.ok ? "ok" : "no"} cx={x(d.weeks)} cy={y(d.cost)} r={3.5 + Math.sqrt(d.chance) * 42} tabIndex={0} role="button"
            aria-label={`${num(d.weeks, lang)} ${t.weeks}, ${money(d.cost, lang)}`} onClick={() => onCase(d.answers)}
            onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onCase(d.answers); } }}>
            <title>{`${num(d.weeks, lang)} ${t.weeks}, ${money(d.cost, lang)}, ${t.chance} ${share(d.chance, lang)}`}</title>
          </circle>
        ))}
        <text className="edgeText" x={dx - 5} y={T + 9} textAnchor="end">{t.date}{colon} {num(desk.plan.deadline_weeks, lang)} {t.weeks}</text>
        <text className="edgeText" x={w - R} y={dy + 16} textAnchor="end">{t.most}{colon} {money(desk.allowed_cost, lang)}</text>
      </svg>
    </div>
  );
}
