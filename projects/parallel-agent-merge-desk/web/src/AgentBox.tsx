import { useState } from "react";
import { Copy } from "./Copy.tsx";
import { runReply } from "./runner.ts";
import { replies, sample } from "./sample.ts";
import type { Branch, Clash, Plan, Reply, Survey, Workspace } from "./types.ts";
import { bits, patches } from "./engine.ts";
import { brief, clashesFor, count, type Refusal } from "./words.ts";

const TRIES = 2;
export interface Try extends Refusal { from: string; changed: { file: string; lines: string[] }[] }
interface Props { ws: Workspace; s: Survey; plan: Plan; i: number; clash: Clash | null; busy: boolean; desk: Desk; won: (text: string) => void }

/** Kept above the panel, so that opening another clash or tab does not forget a refusal or a running question. */
export interface Desk {
  tries: Record<string, Try[]>;
  asking: object | null;
  setAsking: (change: (now: object | null) => object | null) => void;
  /** False once the branches have changed since this was drawn. */
  current: () => boolean;
  refuse: (key: string, t: Try) => void;
  accept: (b: Branch) => void;
}
const NONE: Try[] = [];

/** The prepared answers only fit the sample as it was delivered. */
function prepared(ws: Workspace, b: Branch): Reply[] {
  const first = sample(), same = first.branches.find((x) => x.id === b.id);
  const intact = same && JSON.stringify([same, first.base, first.rules]) === JSON.stringify([b, ws.base, ws.rules]);
  return intact ? replies(b.id) : [];
}

export function AgentBox({ ws, s, plan, i, clash, busy, desk, won }: Props) {
  const b = ws.branches[i];
  const key = `${b.id}-${b.version}`, tries = desk.tries[key] ?? NONE, asking = desk.asking !== null;
  const clashes = clashesFor(s, plan, i, clash);
  const [stuck, setStuck] = useState("");
  const order = brief(ws, s, i, clashes, tries.at(-1) ?? null);

  const send = async () => {
    const token = {};
    desk.setAsking(() => token); setStuck("");
    try {
      const proof = s.faults[i]?.kind === "proof";
      const got = await askModel(order, Object.keys(b.files), proof);
      if (!desk.current()) return;
      let reply: Reply, from: string;
      if (got.source === "model") {
        reply = { files: got.files, ...(got.checks ? { checks: got.checks } : {}) };
        from = "Written by the connected model.";
      } else {
        const stored = prepared(ws, b)[tries.length];
        if (!stored) { setStuck(`${got.why} There is no prepared answer for this branch either. Copy the order, give it to your agent, and put the files it returns into the branch under Code and checks.`); return; }
        reply = stored;
        from = `${got.why} This is an answer prepared for the sample; the checks were run on it just now.`;
      }
      const v = await runReply(ws, b.id, reply, plan.mask, clashes.map((c) => c.mask));
      if (!desk.current()) return;
      if (v.ok) {
        const n = bits(plan.mask).length;
        desk.accept(v.branch);
        won(`${b.name}, version ${v.branch.version}, is accepted. The checks are green ${n ? `with it alone and together with the ${count(n, "branch", "branches")} on the merge list` : "with it alone"}. ${from}`);
      } else {
        const next: Branch = { ...b, files: { ...b.files, ...reply.files } };
        desk.refuse(key, { reason: v.reason, reds: v.reds, from, changed: patches(
          { ...ws, base: { ...ws.base, ...onlyText(b.files), "its checks": b.checks } },
          { ...next, files: { ...next.files, ...(reply.checks ? { "its checks": reply.checks } : {}) } }) });
      }
    } catch (e) {
      setStuck((e as Error).message);
    } finally {
      desk.setAsking((now) => (now === token ? null : now));
    }
  };

  const over = tries.length >= TRIES;
  return (
    <div className="agent">
      <h4>Send back: {b.name}</h4>
      <details><summary>The order its agent gets</summary><pre className="order">{order}</pre></details>
      {tries.map((t, n) => (
        <div key={n} className="refused" role="status">
          <p><b>Answer {n + 1} refused.</b> {t.reason}</p>
          {t.reds.length > 0 && <ul>{t.reds.map((r) => <li key={r.owner + r.check}>{r.check}. <b>{r.why}</b></li>)}</ul>}
          {t.changed.map((p) => <figure key={p.file}><figcaption>What it changed <span>{p.file}</span></figcaption>
            <pre>{p.lines.map((l, k) => <span key={k} className={l[0] === "+" ? "add" : l[0] === "-" ? "del" : undefined}>{l || " "}{"\n"}</span>)}</pre></figure>)}
          <p className="small">{t.from}</p>
        </div>
      ))}
      {over && <p><b>Two answers were refused, so this goes to a person.</b> Copy the order with both the example and the last refusal in it.</p>}
      {stuck && <p className="bad" role="alert">{stuck}</p>}
      <p className="acts">
        {!over && <button className="go" disabled={asking || busy} onClick={send}>{asking ? "Waiting for the answer…" : tries.length ? "Send back with the reason" : "Send back to its agent"}</button>}
        <Copy text={order} label="Copy the order" />
      </p>
    </div>
  );
}

const onlyText = (files: Branch["files"]) => Object.fromEntries(Object.entries(files).filter((e): e is [string, string] => e[1] !== null));

type Answer = { source: "model"; files: Record<string, string>; checks: string | null } | { source: "none"; why: string };

async function askModel(order: string, files: string[], checks: boolean): Promise<Answer> {
  try {
    const r = await fetch("/api/agent", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ brief: order, files, checks }), signal: AbortSignal.timeout(60_000) });
    if (!r.ok) return { source: "none", why: r.status === 413 || r.status === 422 ? "The order is too long for the model." : "The model did not answer." };
    return await r.json() as Answer;
  } catch {
    return { source: "none", why: "The server cannot be reached." };
  }
}
