import { useEffect, useMemo, useReducer, useState } from "react";
import { createRoot } from "react-dom/client";
import { describe, diff, fingerprint, live, makeOp, restoreOps, USES, type Doc, type Fields, type Key, type Op, type Use } from "../src/doc.js";
import { metrics, SITE } from "../src/metrics.js";
import { bruteClashes, campus, gridClashes } from "../src/spatial.js";
import { Replica } from "./replica.js";
import { COLORS, View } from "./view.js";

const random = () => Math.random().toString(36).slice(2, 8).padEnd(6, "0");
const room = new URLSearchParams(location.search).get("room") ?? random();
history.replaceState(null, "", `?room=${room}`);
const who = (id: string) => (id === "seed" ? "opening scheme" : id.split("#")[0]);

const copy = (doc: Doc): Doc => ({ clock: doc.clock, seen: new Set(doc.seen), blocks: new Map([...doc.blocks].map(([k, v]) => [k, { ...v }])) });

function Pane({ r, peerColor }: { r: Replica; peerColor: string }) {
  const [selected, setSelected] = useState<string | null>("Tower A");
  const blocks = live(r.doc);
  const m = metrics(blocks);
  const block = blocks.find((b) => b.id === selected);
  const select = (id: string | null) => { setSelected(id); r.select(id); };
  useEffect(() => r.select(selected), [r]);
  const set = <K extends Key>(id: string, key: K, v: Fields[K]) => r.edit([makeOp(r.doc, r.id, id, key, v)]);
  const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, Math.round(v)));
  const add = () => {
    const id = `Block ${random().slice(0, 3)}`;
    const v: Fields = { pos: { x: 0, y: -28 }, size: { w: 18, d: 14 }, floors: 3, use: "office", deleted: false };
    const doc = copy(r.doc);
    r.edit((Object.keys(v) as Key[]).map((k) => makeOp(doc, r.id, id, k, v[k])));
    select(id);
  };
  return (
    <section className="pane" aria-label={`${r.name}'s copy`}>
      <header>
        <h2 style={{ borderColor: r.name === "Ana" ? "#7b3fe4" : "#0d8f8f" }}>{r.name}</h2>
        <span className={`state ${r.connected ? "on" : "off"}`}>
          {r.online ? (r.connected ? "Online" : "Connecting") : `Offline, ${r.outbox.length} edit${r.outbox.length === 1 ? "" : "s"} waiting`}
        </span>
        <button onClick={() => (r.online ? r.disconnect() : r.connect())}>{r.online ? "Work offline" : "Reconnect"}</button>
      </header>
      <View blocks={blocks} clashing={new Set(m.clashes.flat())} selected={selected} peers={r.peers} peerColor={peerColor}
        onSelect={select} onMove={(id, x, y) => set(id, "pos", { x, y })} />
      <div className="fields">
        <label>Block
          <select value={block?.id ?? ""} onChange={(e) => select(e.target.value || null)}>
            <option value="">none</option>
            {blocks.map((b) => <option key={b.id}>{b.id}</option>)}
          </select>
        </label>
        {block && <>
          <label>Floors
            <input type="number" min={1} max={60} key={`${block.id}-${block.floors}`} defaultValue={block.floors}
              onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
              onBlur={(e) => { const v = clamp(Number(e.target.value) || block.floors, 1, 60); e.target.value = String(v); if (v !== block.floors) set(block.id, "floors", v); }} />
          </label>
          <label>Use
            <select value={block.use} onChange={(e) => set(block.id, "use", e.target.value as Use)}>
              {USES.map((u) => <option key={u}>{u}</option>)}
            </select>
          </label>
          {(["w", "d"] as const).map((k) => (
            <label key={k}>{k === "w" ? "Width m" : "Depth m"}
              <input type="number" min={4} max={100} key={`${block.id}-${block.size[k]}`} defaultValue={block.size[k]}
                onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
                onBlur={(e) => { const v = clamp(Number(e.target.value) || block.size[k], 4, 100); e.target.value = String(v); if (v !== block.size[k]) set(block.id, "size", { ...block.size, [k]: v }); }} />
            </label>
          ))}
          <button onClick={() => set(block.id, "deleted", true)}>Delete</button>
        </>}
        <button onClick={add}>Add block</button>
      </div>
      <dl className="metrics">
        <div><dt>Floor area</dt><dd>{m.gfa.toLocaleString("en-US")} m²</dd></div>
        <div className={m.far > SITE.maxFar ? "bad" : ""}><dt>Floor area ratio</dt><dd>{m.far.toFixed(2)} of {SITE.maxFar.toFixed(2)}</dd></div>
        <div className={m.clashes.length ? "bad" : ""}><dt>Clashes</dt><dd>{m.clashes.length ? m.clashes.map((p) => p.join(" + ")).join(", ") : "none"}</dd></div>
        <div className={m.tooTall.length ? "bad" : ""}><dt>Over {SITE.maxHeight} m</dt><dd>{m.tooTall.join(", ") || "none"}</dd></div>
        <div className={m.offSite.length ? "bad" : ""}><dt>Off site</dt><dd>{m.offSite.join(", ") || "none"}</dd></div>
      </dl>
    </section>
  );
}

function Versions({ r }: { r: Replica }) {
  const [name, setName] = useState("");
  const [open, setOpen] = useState<number | null>(null);
  const chosen = open === null ? undefined : r.versions[open];
  const changes = chosen ? diff(chosen.blocks, live(r.doc)) : [];
  return (
    <section className="card">
      <h3>Versions</h3>
      <div className="row">
        <input aria-label="Version name" placeholder="Version name" value={name} maxLength={40} onChange={(e) => setName(e.target.value)} />
        <button disabled={!r.connected || !name.trim()} onClick={() => { r.save(name); setName(""); }}>Save version</button>
      </div>
      <ul>
        {r.versions.map((v, i) => (
          <li key={i} className="row">
            <span>{v.name}</span>
            <button onClick={() => setOpen(open === i ? null : i)}>Compare</button>
            <button onClick={() => { const doc = copy(r.doc); r.edit(restoreOps(doc, r.id, v.blocks)); }}>Restore</button>
          </li>
        ))}
      </ul>
      {chosen && (
        <div className="diff">
          <b>Since “{chosen.name}”</b>
          {changes.length ? <ul>{changes.map((c) => <li key={c.id}>{c.id} {c.kind}{c.detail && `: ${c.detail}`}</li>)}</ul> : <p>No changes.</p>}
        </div>
      )}
    </section>
  );
}

function Scale() {
  const [rows, setRows] = useState<{ n: number; grid: number; brute: number; clashes: number; agree: boolean }[]>([]);
  const run = (n: number) => {
    const boxes = campus(n);
    let t = performance.now();
    const fast = gridClashes(boxes);
    const grid = performance.now() - t;
    t = performance.now();
    const slow = bruteClashes(boxes);
    const brute = performance.now() - t;
    const key = (p: [string, string][]) => p.map((x) => [...x].sort().join()).sort().join("|");
    setRows((old) => [...old.filter((r) => r.n !== n), { n, grid, brute, clashes: fast.length, agree: key(fast) === key(slow) }].sort((a, b) => a.n - b.n));
  };
  return (
    <section className="card">
      <h3>Large project check</h3>
      <p>Finds every clash on a generated campus, with the spatial grid the editor uses and by comparing every pair. Timed in your browser.</p>
      <div className="row">{[1000, 5000, 20000].map((n) => <button key={n} onClick={() => run(n)}>{n.toLocaleString("en-US")} blocks</button>)}</div>
      {rows.length > 0 && (
        <div className="scroll">
          <table>
            <thead><tr><th>Blocks</th><th>Clashes</th><th>Grid</th><th>Every pair</th><th>Same answer</th></tr></thead>
            <tbody>{rows.map((r) => <tr key={r.n}><td>{r.n.toLocaleString("en-US")}</td><td>{r.clashes.toLocaleString("en-US")}</td><td>{r.grid.toFixed(1)} ms</td><td>{r.brute.toFixed(1)} ms</td><td>{r.agree ? "yes" : "no"}</td></tr>)}</tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function App() {
  const [, tick] = useReducer((n: number) => n + 1, 0);
  const [ana, ben] = useMemo(() => ["Ana", "Ben"].map((n) => new Replica(n, `${n}#${random()}`, room, tick)), []);
  useEffect(() => {
    ana.connect();
    ben.connect();
    return () => { ana.disconnect(); ben.disconnect(); };
  }, [ana, ben]);
  const prints = [fingerprint(ana.doc), fingerprint(ben.doc)];
  const equal = prints[0] === prints[1];
  const conflicts = new Map([...ana.conflicts, ...ben.conflicts]);
  const resolver = ana.connected ? ana : ben;
  return (
    <main>
      <h1>Two architects, one massing model</h1>
      <p className="lead">Both edit the same site in 3D. Take one offline, change the same building on both sides, reconnect, and see the two copies agree again with nothing dropped silently. Drag a building to move it, drag the ground to turn the view.</p>
      <p className={`sync ${equal ? "same" : "differ"}`} role="status">
        {equal ? "Both copies are identical" : "The two copies differ"} <code>{prints[0]}{equal ? "" : ` / ${prints[1]}`}</code>
      </p>
      {(ana.full || ben.full) && <p className="sync differ">This room has reached its edit limit. Reload without the room code to start a new one.</p>}
      {conflicts.size > 0 && (
        <section className="card conflicts">
          <h3>Both changed the same thing</h3>
          <ul>
            {[...conflicts.values()].map((c) => (
              <li key={`${c.id}/${c.key}`} className="row">
                <span><b>{c.id}</b>: kept {who(c.kept.s.by)}'s {describe(c.key, c.kept.v)}, set aside {who(c.lost.s.by)}'s {describe(c.key, c.lost.v)}</span>
                <button onClick={() => {
                  const op: Op = makeOp(resolver.doc, resolver.id, c.id, c.key, c.lost.v);
                  ana.conflicts.delete(`${c.id}/${c.key}`);
                  ben.conflicts.delete(`${c.id}/${c.key}`);
                  resolver.edit([op]);
                }}>Use {describe(c.key, c.lost.v)} instead</button>
              </li>
            ))}
          </ul>
        </section>
      )}
      <div className="panes">
        <Pane r={ana} peerColor="#0d8f8f" />
        <Pane r={ben} peerColor="#7b3fe4" />
      </div>
      <p className="legend">{USES.map((u) => <span key={u}><i style={{ background: COLORS[u] }} />{u}</span>)}<span><i style={{ background: "#d9534f" }} />clash</span><span>A coloured outline is the other person's selection.</span></p>
      <div className="cards">
        <Versions r={resolver} />
        <Scale />
      </div>
      <p className="foot">The site and buildings are invented. Room <code>{room}</code>: open this address in another browser to join it.</p>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
