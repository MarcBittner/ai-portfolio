import { useMemo, useState } from "react";
import { useApps } from "./api";
import { APP_TYPES, type AppType } from "./core/apps";
import { diffTrees } from "./core/diff";
import { visibleRange } from "./core/window";
import { useWorkbench } from "./store";

const ROW = 36;
const VIEW = 288;

export function Gallery() {
  const q = useApps();
  const [scroll, setScroll] = useState(0);
  const [type, setType] = useState<AppType | "all">("all");
  const [query, setQuery] = useState("");
  const rows = useMemo(
    () => (q.data ?? []).filter((a) => (type === "all" || a.type === type) && a.name.toLowerCase().includes(query.toLowerCase())),
    [q.data, type, query],
  );
  const { first, last } = visibleRange(scroll, ROW, VIEW, rows.length);
  return (
    <section className="panel">
      <h2>Generated apps (synthetic)</h2>
      <div className="row">
        <input aria-label="Search apps" value={query} onChange={(e) => { setQuery(e.target.value); setScroll(0); }} placeholder="Search by name" />
        <select aria-label="Filter by app type" value={type} onChange={(e) => { setType(e.target.value as AppType | "all"); setScroll(0); }}>
          <option value="all">All types</option>
          {APP_TYPES.map((t) => <option key={t}>{t}</option>)}
        </select>
      </div>
      <p className="muted small" data-testid="gallery-count">
        {rows.length.toLocaleString()} apps match. Rows in the DOM: {Math.max(0, last - first)}.
      </p>
      <div
        className="gallery"
        role="region"
        aria-label="Generated apps list"
        tabIndex={0}
        style={{ height: VIEW }}
        onScroll={(e) => setScroll(e.currentTarget.scrollTop)}
        data-testid="gallery"
      >
        <div style={{ height: rows.length * ROW, position: "relative" }}>
          {rows.slice(first, last).map((a, i) => (
            <div key={a.id} className="gallery-row" style={{ position: "absolute", top: (first + i) * ROW, height: ROW, left: 0, right: 0 }}>
              <span className="g-name">{a.name}</span>
              <span>{a.type}</span>
              <span>{a.status}</span>
              <span>{a.sizeKb} KB</span>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

export function Versions() {
  const { versions, page, rollback } = useWorkbench();
  const [aSel, setA] = useState<number | null>(null);
  const [bSel, setB] = useState<number | null>(null);
  const [rolled, setRolled] = useState<number | null>(null);
  const newest = versions[0]!;
  const a = versions.find((v) => v.v === (aSel ?? versions[1]?.v ?? newest.v)) ?? newest;
  const b = versions.find((v) => v.v === (bSel ?? newest.v)) ?? newest;
  const changes = diffTrees(a.tree, b.tree);
  const atVersion = (v: number) => JSON.stringify(versions.find((x) => x.v === v)?.tree) === JSON.stringify(page);
  return (
    <section className="panel">
      <h2>Versions of the sign-up app</h2>
      <ul className="versions">
        {versions.map((v, i) => (
          <li key={v.v}>
            <b>v{v.v}</b> {v.note}
            {i === 0 ? <span className="muted"> (latest published)</span> : null}
            {atVersion(v.v) ? <span className="muted"> (matches the editor now)</span> : <button data-rollback={v.v} onClick={() => { rollback(v.v); setRolled(v.v); }}>Roll back to v{v.v}</button>}
          </li>
        ))}
      </ul>
      {rolled !== null && atVersion(rolled) ? (
        <p className="muted" data-testid="rollback-note" role="status">
          Rolled back to v{rolled}: the editor holds that saved tree again. Open Build session to see the preview.
        </p>
      ) : null}
      <div className="row">
        <label>Compare{" "}
          <select value={a.v} onChange={(e) => setA(Number(e.target.value))}>
            {versions.map((v) => <option key={v.v} value={v.v}>v{v.v}</option>)}
          </select>
        </label>
        <label>with{" "}
          <select value={b.v} onChange={(e) => setB(Number(e.target.value))}>
            {versions.map((v) => <option key={v.v} value={v.v}>v{v.v}</option>)}
          </select>
        </label>
      </div>
      <ul className="diff" data-testid="diff">
        {changes.length === 0 && <li>The two component trees are identical.</li>}
        {changes.map((c) => (
          <li key={`${c.kind}-${c.id}`} className={c.kind}>
            <b>{c.kind}</b> {c.type} {c.id}: {c.detail}
          </li>
        ))}
      </ul>
    </section>
  );
}

export function AppsScreen() {
  return (
    <div className="grid" data-t="apps">
      <Gallery />
      <Versions />
    </div>
  );
}
