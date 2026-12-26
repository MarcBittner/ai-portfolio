import { useState } from "react";
import { AgentBox, type Desk } from "./AgentBox.tsx";
import { bits, patches } from "./engine.ts";
import { reveal } from "./reveal.ts";
import type { Branch, Clash, Plan, Survey, Workspace } from "./types.ts";
import { whyWaits } from "./words.ts";

interface Props {
  ws: Workspace; s: Survey; plan: Plan; must: number; open: string | null; setOpen: (key: string) => void;
  desk: Desk; busy: boolean;
}
interface Item { key: string; title: string; why: string; members: number[]; clash: Clash | null; back: number[] }

export function ClashPanel({ ws, s, plan, must, open, setOpen, desk, busy }: Props) {
  const [won, setWon] = useState<string>("");
  const items: Item[] = [
    ...s.clashes.map((c): Item => ({
      key: `clash-${c.mask}`, title: c.reds[0].check, why: c.reds.map((r) => r.why).join(" "), members: bits(c.mask), clash: c,
      back: bits(c.mask & ~plan.mask),
    })),
    ...s.faults.flatMap((f, i): Item[] => (f ? [{
      key: `own-${ws.branches[i].id}`, title: f.kind === "proof" ? `${ws.branches[i].name}: green without the change` : `${ws.branches[i].name}: red on its own`,
      why: whyWaits(ws, s, plan, i), members: [i], clash: null, back: [i],
    }] : [])),
  ];
  const shown = items.find((i) => i.key === open) ?? items.find((i) => !plan.possible && i.members.every((m) => must & (1 << m))) ?? items[0];
  return (
    <section id="clashes" className="clashes" aria-label="What goes wrong">
      <h2>{items.length ? "What goes wrong, and with which branches" : "Nothing goes wrong"}</h2>
      {won && <p className="won" role="status">{won}</p>}
      {!items.length && <p>Each combination of these branches was merged and checked. All checks are green.</p>}
      {items.map((it) => (
        <article key={it.key} className={it === shown ? "clash open" : "clash"}>
          <h3><button aria-expanded={it === shown} onClick={() => { setOpen(it.key); setWon(""); reveal(); }}>{it.clash && <span className="tag">Red check</span>}{it.title}</button></h3>
          <p className="who2">{it.members.map((i) => ws.branches[i].name).join("  +  ")}</p>
          <p className="example">{it.why}</p>
          {it === shown && (
            <>
              {it.members.length > 2 && <p>Any two of these {it.members.length} stay green. Only all {it.members.length} together break it.</p>}
              {it.members.map((i) => <Change key={ws.branches[i].id} ws={ws} b={ws.branches[i]} />)}
              {!it.clash && <details><summary>Its own check</summary><pre>{ws.branches[it.members[0]].checks || "There is none."}</pre></details>}
              {(plan.possible || !it.clash) && it.back.map((i) => (
                <AgentBox key={`${it.key}-${ws.branches[i].id}-${ws.branches[i].version}`} ws={ws} s={s} plan={plan} i={i} clash={it.clash} busy={busy} desk={desk}
                  won={(text) => { setWon(text); document.getElementById("clashes")?.scrollIntoView({ behavior: "smooth", block: "start" }); }} />
              ))}
              {!plan.possible && it.clash && <p>The branches you marked do not fit together. Unmark one under <b>Must go today</b>, then a branch can be sent back.</p>}
            </>
          )}
        </article>
      ))}
    </section>
  );
}

export function Change({ ws, b }: { ws: Workspace; b: Branch }) {
  return (
    <div className="change">
      {patches(ws, b).map((p) => (
        <figure key={p.file}>
          <figcaption>{b.name} <span>{p.file}</span></figcaption>
          <pre>{p.lines.map((l, n) => <span key={n} className={l[0] === "+" ? "add" : l[0] === "-" ? "del" : undefined}>{l || " "}{"\n"}</span>)}</pre>
        </figure>
      ))}
    </div>
  );
}
