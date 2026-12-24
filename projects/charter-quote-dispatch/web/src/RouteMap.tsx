import type { Airport } from "./types.ts";

export type Line = { from: string; to: string; style: "live" | "empty" | "risk" };
export type Plane = { key: number; from: string; to: string; at: number; label: string; risk: boolean };

const x = (lon: number) => ((lon + 126) / 58) * 1000;
const y = (lat: number) => ((50 - lat) / 26) * 520;

export function RouteMap({ airports, lines, planes = [], label }: { airports: Airport[]; lines: Line[]; planes?: Plane[]; label: string }) {
  const by = new Map(airports.map((a) => [a.code, a]));
  const used = new Set(lines.flatMap((l) => [l.from, l.to]));
  return (
    <svg className="map" viewBox="0 0 1000 520" role="img" aria-label={label}>
      {airports.map((a) => (
        <g key={a.code}>
          <circle cx={x(a.lon)} cy={y(a.lat)} r={used.has(a.code) ? 6 : 3} className={used.has(a.code) ? "used" : "dot"} />
          {used.has(a.code) && <text x={x(a.lon)} y={y(a.lat) - 10}>{a.code}</text>}
        </g>
      ))}
      {lines.map((l, i) => {
        const a = by.get(l.from)!, b = by.get(l.to)!;
        return <line key={i} className={l.style} x1={x(a.lon)} y1={y(a.lat)} x2={x(b.lon)} y2={y(b.lat)} />;
      })}
      {planes.map((p) => {
        const a = by.get(p.from)!, b = by.get(p.to)!;
        const px = x(a.lon + (b.lon - a.lon) * p.at), py = y(a.lat + (b.lat - a.lat) * p.at);
        return (
          <g key={p.key} className={p.risk ? "plane late" : "plane"}>
            <circle cx={px} cy={py} r={9} />
            <text x={px} y={py + 26}>{p.label}</text>
          </g>
        );
      })}
    </svg>
  );
}
