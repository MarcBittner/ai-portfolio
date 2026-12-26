import { doorState, routeOf } from "./engine";
import type { Finding, Item, World } from "./engine";

const C = { public: "#ffffff", staff: "#e9edf4", controlled: "#f6e3d3" };

/** The floor plan at one hour, with the way in and the lines of sight of the chosen visit. */
export default function Plan({ w, t, visitId, itemId, found }: { w: World; t: number; visitId?: string; itemId?: string; found: Finding[] }) {
  const wide = Math.max(...w.rooms.map((r) => r.x + r.w)), high = Math.max(...w.rooms.map((r) => r.y + r.h)), u = Math.max(wide / 1000, high / 700);
  const now = { from: t, to: t + 1 }, visit = w.visits.find((v) => v.id === visitId), route = visit ? routeOf(w, visit) : null;
  const room = (id: string) => w.rooms.find((r) => r.id === id)!, mid = (id: string) => { const r = room(id); return [r.x + r.w / 2, r.y + r.h / 2]; };
  const here = w.items.filter((i) => i.from <= t && t < i.to);
  const spot = (i: Item) => { const r = room(i.room), same = here.filter((x) => x.room === i.room), n = same.indexOf(i); return [r.x + r.w / 2, r.y + r.h * (0.42 + (n - (same.length - 1) / 2) * 0.3)]; };
  const on = (s: { from: number; to: number }) => s.from <= t && t < s.to;
  const live = found.filter((f) => on(f)), active = visit && on(visit), bad = live.length > 0;
  const path = route ? [mid(route.rooms[0]), ...route.doors.map((id) => { const d = w.doors.find((x) => x.id === id)!; return [d.x, d.y]; }), ...(route.doors.length ? [mid(route.rooms[route.rooms.length - 1])] : [])] : [];
  const text = `Floor plan. ${here.length ? here.map((i) => `${i.name} is in ${room(i.room).name}.`).join(" ") : "No controlled hardware is out."} ${live.map((f) => f.text).join(" ")}`;
  return (
    <div className="scroll"><svg className="plan" viewBox={`${-8 * u} ${-8 * u} ${wide + 16 * u} ${high + 16 * u}`} role="img" aria-label={text}>
      {w.rooms.map((r) => { const narrow = r.h > r.w * 1.8 && r.w < 150 * u, lowish = r.y + (r.h < 90 * u ? r.h * 0.62 : 27 * u); return (
        <g key={r.id}><rect x={r.x} y={r.y} width={r.w} height={r.h} fill={C[r.zone]} stroke="#55526b" strokeWidth={2.5 * u} />
          <text x={narrow ? 0 : r.x + (r.w > 600 * u ? r.w * 0.6 : 10 * u)} y={narrow ? 0 : lowish} transform={narrow ? `translate(${r.x + r.w / 2 + 6 * u} ${r.y + r.h - 12 * u}) rotate(-90)` : undefined} fontSize={18 * u} fill="#35324a">{r.name}</text></g>); })}
      {w.glass.map((g) => { const flat = [g.a, g.b].some((id) => { const r = room(id); return Math.abs(r.y - g.y) < 2 || Math.abs(r.y + r.h - g.y) < 2; }), down = g.down.some(on), L = 46 * u; return (
        <g key={g.id}><line x1={g.x - (flat ? L : 0)} x2={g.x + (flat ? L : 0)} y1={g.y - (flat ? 0 : L)} y2={g.y + (flat ? 0 : L)} stroke={down ? "#35324a" : "#39a0c9"} strokeWidth={8 * u} strokeDasharray={down ? undefined : `${9 * u} ${4 * u}`} />
          <text x={g.x + (flat ? L + 6 * u : 9 * u)} y={g.y + (flat ? -7 * u : 0)} fontSize={15 * u} fill="#1c6c8c" fontWeight="700">{g.id}{down ? " blind down" : ""}</text></g>); })}
      {route && <polyline points={path.map((p) => p.join(",")).join(" ")} fill="none" stroke={bad ? "#c22f2f" : active ? "#1b7a4b" : "#8d8aa3"} strokeWidth={6 * u} strokeLinejoin="round" strokeLinecap="round" strokeDasharray={active ? undefined : `${10 * u} ${8 * u}`} />}
      {route && <circle cx={path[0][0]} cy={path[0][1]} r={9 * u} fill={bad ? "#c22f2f" : active ? "#1b7a4b" : "#8d8aa3"} />}
      {live.filter((f) => f.glass).map((f) => { const g = w.glass.find((x) => x.id === f.glass)!, i = here.find((x) => x.id === f.item); return i && <line key={`${f.glass}${f.item}`} x1={g.x} y1={g.y} x2={spot(i)[0]} y2={spot(i)[1]} stroke="#c22f2f" strokeWidth={3 * u} strokeDasharray={`${6 * u} ${5 * u}`} />; })}
      {w.doors.map((d) => { const s = doorState(d, now), guard = d.guards.some(on), hot = live.some((f) => f.door === d.id); return (
        <g key={d.id}><circle cx={d.x} cy={d.y} r={(hot ? 15 : 11) * u} fill={s === "live" ? "#1b7a4b" : guard ? "#2f55b8" : s === "open" ? "#e0661a" : "#77748c"} stroke={hot ? "#c22f2f" : "#fff"} strokeWidth={(hot ? 4 : 2) * u} />
          <text x={d.x + 14 * u} y={d.y + 19 * u} fontSize={14 * u} fill="#35324a">{d.id}</text></g>); })}
      {here.map((i) => { const [x, y] = spot(i), hidden = i.covered.some(on), hot = live.some((f) => f.item === i.id) || i.id === itemId; return (
        <g key={i.id}><rect x={x - 13 * u} y={y - 13 * u} width={26 * u} height={26 * u} fill={hidden ? "#77748c" : "#262338"} stroke={hot ? "#c22f2f" : "none"} strokeWidth={4 * u} />
          <text x={x} y={y + 33 * u} textAnchor="middle" fontSize={16 * u} fontWeight="700" fill="#262338">{i.name}{hidden ? ", covered" : ""}</text></g>); })}
    </svg></div>
  );
}
