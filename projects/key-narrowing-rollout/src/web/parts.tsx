import { useState, type ReactNode } from "react";
import { shown, type GatewayCount, type Grant, type State } from "./api.ts";

export const Chip = ({ state }: { state: State }) => <span className={`chip ${state.replaceAll(" ", "-")}`}>{state}</span>;

/** An operation with the lines that matter marked. */
export function Operation({ text, marked = [], note }: { text: string; marked?: number[]; note?: string }) {
  return (
    <pre className="code">{text.split("\n").map((l, i) => (
      <span key={i} className={marked.includes(i + 1) ? "line bad" : "line"}><i>{i + 1}</i>{l || " "}{marked.includes(i + 1) && note ? <b>{note}</b> : null}{"\n"}</span>
    ))}</pre>
  );
}

export function Names({ grant, max = 6 }: { grant: Grant; max?: number }) {
  const [all, setAll] = useState(false), names = shown(grant);
  return (
    <span className="names">
      {(all ? names : names.slice(0, max)).map((n) => <code key={n}>{n}</code>)}
      {names.length > max && <button className="link" onClick={() => setAll(!all)}>{all ? "show fewer" : `and ${names.length - max} more`}</button>}
    </span>
  );
}

/** A button that says what went wrong next to itself. */
export function Act({ run, children, main, disabled, id, danger }: { run: () => Promise<unknown>; children: ReactNode; main?: boolean; disabled?: boolean; id?: string; danger?: boolean }) {
  const [busy, setBusy] = useState(false), [error, setError] = useState("");
  return (
    <span className="act">
      <button id={id} className={main ? "main" : danger ? "danger" : ""} disabled={disabled || busy} onClick={async () => {
        setBusy(true); setError("");
        try { await run(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
      }}>{busy ? "One moment…" : children}</button>
      {error && <span className="error" role="alert">{error}</span>}
    </span>
  );
}

export function Gateways({ counts }: { counts: GatewayCount[] }) {
  return (
    <div className="gateways">
      {counts.map((c) => (
        <div key={c.gateway} className={c.complete ? "gateway" : "gateway open"}>
          <strong>Gateway {c.gateway}</strong>
          <span className="big">{c.seen} <small>of {c.handled} calls seen</small></span>
          <span>{c.complete ? "Complete" : c.why}{c.lost ? ` ${c.lost} lost for good.` : ""}</span>
        </div>
      ))}
    </div>
  );
}

/** Every pair that exists today, one cell each: granted and used, granted only, or going away. */
export function Cells({ could, used, keeps }: { could: Record<string, string[]>; used: string[]; keeps: string[] }) {
  const u = new Set(used), k = new Set(keeps);
  return (
    <div className="scroll"><table className="cells">
      <thead><tr><th>Action</th><th className="num">Could do</th><th>Each square is one thing that exists today</th><th className="num">Did</th></tr></thead>
      <tbody>{Object.entries(could).map(([a, rs]) => {
        const did = rs.filter((r) => u.has(`${a} ${r}`)).length;
        return (
          <tr key={a} className={did ? "" : "quiet"}><td><code>{a}</code></td><td className="num">{rs.length}</td>
            <td><div className="squares" role="img" aria-label={`${did} of ${rs.length} used`}>{rs.map((r) => {
              const p = `${a} ${r}`;
              return <i key={r} title={`${p}${u.has(p) ? ": used" : ": never used"}${k.has(p) ? ", stays" : ", goes away"}`} className={`${u.has(p) ? "used" : ""} ${k.has(p) ? "keeps" : ""}`} />;
            })}</div></td><td className="num">{did}</td></tr>
        );
      })}</tbody>
    </table></div>
  );
}
