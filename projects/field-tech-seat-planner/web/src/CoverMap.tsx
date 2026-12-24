import { geoAlbersUsa, geoPath } from "d3-geo";
import { feature, mesh } from "topojson-client";
import type { GeometryCollection, Topology } from "topojson-specification";
import atlas from "us-atlas/states-albers-10m.json";
import type { Need, Office, Option } from "./types";
import { coverText, placeLabels } from "./view";

const us = atlas as unknown as Topology<{ states: GeometryCollection; nation: GeometryCollection }>;
const path = geoPath();
const land = path(feature(us, us.objects.nation)) ?? "";
const borders = path(mesh(us, us.objects.states, (a, b) => a !== b)) ?? "";
// The projection the atlas file was drawn with.
const project = geoAlbersUsa().scale(1300).translate([487.5, 305]);

export function CoverMap({ offices, needs, option, vacated }: { offices: Office[]; needs: Need[]; option: Option; vacated: string | null }) {
  const at = new Map(offices.map((o) => [o.office, project([o.lon, o.lat])]));
  const hands = new Map(needs.map((n) => [n.office, n.hands]));
  const seats = new Map(option.hubs.map((h) => [h.city, h.seats]));
  const radius = (o: string) => (seats.has(o) ? 13 : 6 + Math.sqrt(hands.get(o) ?? 0) * 2);
  const label = placeLabels(
    [...option.offices].sort((a, b) => Number(seats.has(b.office)) - Number(seats.has(a.office)))
      .flatMap(({ office }) => { const p = at.get(office); return p ? [{ name: office, x: p[0], y: p[1], r: radius(office) }] : []; }),
  );
  return (
    <figure className="map">
      <svg viewBox="0 0 975 610" role="img" aria-label={`Field cover with ${option.city ? `the seat in ${option.city}` : "no seat"}`}>
        <path d={land} className="land" />
        <path d={borders} className="borders" />
        {option.offices.map((c) => {
          const a = at.get(c.office), b = c.from ? at.get(c.from) : null;
          return c.how === "drive" && a && b ? <line key={c.office} x1={a[0]} y1={a[1]} x2={b[0]} y2={b[1]} className="drive" /> : null;
        })}
        {option.offices.map((c) => {
          const p = at.get(c.office);
          if (!p) return null;
          const t = label.get(c.office)!;
          const n = seats.get(c.office);
          return (
            <g key={c.office} transform={`translate(${p[0]},${p[1]})`} className={`spot ${c.how}${c.office === option.city ? " new" : ""}${c.office === vacated ? " vacated" : ""}`}>
              <title>{`${c.office}: ${coverText(c)}. ${c.why}`}</title>
              {n ? <rect x={-12} y={-12} width={24} height={24} rx={4} /> : <circle r={radius(c.office)} />}
              {n ? <text className="count" y={6}>{n}</text> : null}
              {c.office === vacated && !n ? <path d="M-6-6L6 6M6-6L-6 6" className="cross" /> : null}
              <text className="name" x={t.x} y={t.y} textAnchor={t.anchor}>{c.office}</text>
            </g>
          );
        })}
      </svg>
      <figcaption>
        <span><i className="key hub" /> Technicians based here</span> <span><i className="key driven" /> Reached by car</span>{" "}
        <span><i className="key partner" /> Local partner</span>
        {vacated && !seats.has(vacated) && <span><b className="bad">✕</b> Seat given up</span>}
        <span>Larger circle: more hands-on hours</span>
      </figcaption>
    </figure>
  );
}
