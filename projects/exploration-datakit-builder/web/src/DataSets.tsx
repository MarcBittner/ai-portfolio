import { useEffect, useState, type FormEvent, type PointerEvent } from "react";
import { call } from "./api";
import type { Hole, Kit, Spec } from "./types";
import { colour, projector, queryString } from "./view";

const W = 560, H = 520;
const NAMES: Record<string, string> = { cu: "Copper", co: "Cobalt", ni: "Nickel" };

interface Props { holes: Hole[]; spec: Spec; setSpec: (s: Spec) => void; version: number }

export default function DataSets({ holes, spec, setSpec, version }: Props) {
  const [kit, setKit] = useState<Kit>();
  const [text, setText] = useState("copper above 1% at North Ridge shallower than 200 m");
  const [readBy, setReadBy] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [drag, setDrag] = useState<{ x0: number; y0: number; x1: number; y1: number }>();
  const query = queryString(spec);

  useEffect(() => {
    let live = true;
    call<Kit>(`/api/datakit?${query}`)
      .then((k) => { if (live) { setKit(k); setError(""); } })
      .catch((e: Error) => live && setError(e.message));
    return () => { live = false; };
  }, [query, version]);

  const ask = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    try {
      const out = await call<{ spec: Spec; read_by: string; note: string }>("/api/ask", { text });
      setSpec(out.spec);
      setReadBy(out.note ? `${out.read_by} (${out.note})` : out.read_by);
      setError("");
    } catch (e) {
      setError((e as Error).message);
    }
    setBusy(false);
  };

  const set = (key: keyof Spec, value: string) => {
    const numeric = key !== "element" && key !== "prospect";
    setSpec({ ...spec, [key]: numeric ? (value === "" ? undefined : Number(value)) : value });
    setReadBy("");
  };

  const map = projector(holes, W, H);
  const point = (e: PointerEvent<SVGSVGElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    return { x: ((e.clientX - r.left) * W) / r.width, y: ((e.clientY - r.top) * H) / r.height };
  };
  const release = () => {
    if (drag && Math.abs(drag.x1 - drag.x0) > 12 && Math.abs(drag.y1 - drag.y0) > 12) {
      setSpec({
        ...spec, prospect: "",
        west: map.easting(Math.min(drag.x0, drag.x1)), east: map.easting(Math.max(drag.x0, drag.x1)),
        south: map.northing(Math.max(drag.y0, drag.y1)), north: map.northing(Math.min(drag.y0, drag.y1)),
      });
      setReadBy("");
    }
    setDrag(undefined);
  };
  const box = drag
    ? { x: Math.min(drag.x0, drag.x1), y: Math.min(drag.y0, drag.y1), w: Math.abs(drag.x1 - drag.x0), h: Math.abs(drag.y1 - drag.y0) }
    : spec.west !== undefined
      ? { x: map.x(spec.west), y: map.y(spec.north!), w: map.x(spec.east!) - map.x(spec.west), h: map.y(spec.south!) - map.y(spec.north!) }
      : undefined;
  const prospects = [...new Set(holes.map((h) => h.prospect))];
  const element = `${spec.element}_pct` as "cu_pct";

  return (
    <>
      <form className="ask card" onSubmit={ask}>
        <label htmlFor="ask">What data do you need?</label>
        <div className="line">
          <input id="ask" value={text} onChange={(e) => setText(e.target.value)} />
          <button className="primary" disabled={busy}>{busy ? "Reading…" : "Build data set"}</button>
        </div>
        {readBy && <small>Request read by {readBy}. The filter below is exactly what was applied.</small>}
      </form>
      <div className="filters card">
        <label>Element
          <select value={spec.element} onChange={(e) => set("element", e.target.value)}>
            {Object.entries(NAMES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </label>
        <label>Minimum grade %
          <input type="number" step="0.1" min="0" value={spec.min_pct ?? ""} onChange={(e) => set("min_pct", e.target.value)} />
        </label>
        <label>Prospect
          <select value={spec.prospect} onChange={(e) => set("prospect", e.target.value)}>
            <option value="">All</option>
            {prospects.map((p) => <option key={p}>{p}</option>)}
          </select>
        </label>
        <label>From depth m
          <input type="number" min="0" value={spec.min_depth ?? ""} onChange={(e) => set("min_depth", e.target.value)} />
        </label>
        <label>To depth m
          <input type="number" min="0" value={spec.max_depth ?? ""} onChange={(e) => set("max_depth", e.target.value)} />
        </label>
        {spec.west !== undefined && (
          <button onClick={() => setSpec({ ...spec, west: undefined, east: undefined, south: undefined, north: undefined })}>
            Clear map box</button>
        )}
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="columns">
        <section className="card">
          <h2>Drill holes, best matching {NAMES[spec.element].toLowerCase()} grade</h2>
          <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Map of drill holes"
            onPointerDown={(e) => { const p = point(e); e.currentTarget.setPointerCapture(e.pointerId); setDrag({ x0: p.x, y0: p.y, x1: p.x, y1: p.y }); }}
            onPointerMove={(e) => { if (drag) { const p = point(e); setDrag({ ...drag, x1: p.x, y1: p.y }); } }}
            onPointerUp={release}>
            {prospects.map((p) => {
              const own = holes.filter((h) => h.prospect === p);
              return (
                <text key={p} className="place" x={Math.min(...own.map((h) => map.x(h.easting)))}
                  y={Math.min(...own.map((h) => map.y(h.northing))) - 14}>{p}</text>
              );
            })}
            {holes.map((h) => (
              <g key={h.hole_id}>
                <circle cx={map.x(h.easting)} cy={map.y(h.northing)} r={9} fill={colour(kit?.best[h.hole_id])}>
                  <title>{h.hole_id}: {kit?.best[h.hole_id]?.toFixed(2) ?? "no match"}</title>
                </circle>
                <text x={map.x(h.easting)} y={map.y(h.northing) + 22} textAnchor="middle">{h.hole_id}</text>
              </g>
            ))}
            {box && <rect className="box" x={box.x} y={box.y} width={box.w} height={box.h} />}
          </svg>
          <p className="legend">
            {([["under 0.5 %", 0.1], ["0.5 %", 0.6], ["1 %", 1.2], ["2 %+", 3], ["no match", undefined]] as const).map(([l, v]) => (
              <span key={l}><i style={{ background: colour(v) }} />{l}</span>
            ))}
          </p>
          <small>Drag a box on the map to limit the data set to an area.</small>
        </section>
        <section className="card">
          <h2>Your data set</h2>
          {kit && (
            <>
              <div className="totals">
                <div><b>{kit.holes}</b>holes</div>
                <div><b>{kit.intervals}</b>intervals</div>
                <div><b>{kit.metres}</b>metres</div>
                <div><b>{kit.mean_pct ?? "–"}</b>mean %</div>
              </div>
              {(kit.waiting_files.length > 0 || kit.held_rows > 0) && (
                <p className="warn">Not included:
                  {kit.waiting_files.length > 0 && ` ${kit.waiting_files.join(", ")} is not loaded.`}
                  {kit.held_rows > 0 && ` ${kit.held_rows} rows are held by checks.`}</p>
              )}
              <p className="line">
                <a className="button primary" href={`/api/datakit.zip?${query}`}>Download data set</a>
                <a href={`/api/datakit?${query}`} target="_blank" rel="noreferrer">Same request as JSON</a>
              </p>
              <div className="scroll">
                <table>
                  <thead><tr><th>Hole</th><th>Depth m</th><th>{NAMES[spec.element]} %</th><th>Lab file, row</th></tr></thead>
                  <tbody>
                    {kit.rows.map((r) => (
                      <tr key={r.sample_id} title={r.flags}>
                        <td>{r.hole_id}</td><td>{r.from_m}–{r.to_m}</td>
                        <td>{(spec.element === "cu" ? r.cu_pct : r[element])?.toFixed(spec.element === "cu" ? 2 : 4)}</td>
                        <td>{r.source_file}, {r.source_row}{r.flags && " *"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {kit.intervals > kit.rows.length && <small>First {kit.rows.length} of {kit.intervals}. The download has them all.</small>}
            </>
          )}
        </section>
      </div>
    </>
  );
}
