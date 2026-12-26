import { useState } from "react";
import type { Answer } from "./api";
import { bars, clock, count, list, lostToRetries, note, short, span, pick, ticks } from "./view";

const RULES: Record<string, string> = {
  admission: "approval", network: "pod network", device: "device", secret: "secret", dns: "name lookup", storage: "disk", image: "image", proxy: "image, through the proxy", wait: "init container", asked: "marked by you",
};

export function Chart({ a }: { a: Answer }) {
  const [today, setToday] = useState(false);
  const [open, setOpen] = useState("");
  const changed = a.chosen.length > 0, p = today || !changed ? a.now : a.after;
  const end = span(a.now, a.after), at = (s: number) => `${(100 * s) / end}%`, lost = lostToRetries(p);
  const rows = [...a.workloads].sort((x, y) => (p[x.id].ready ?? 1e9) - (p[y.id].ready ?? 1e9));
  const row = open ? p[open] : null;
  return (
    <section id="start">
      <h2>1. The start, minute by minute</h2>
      <p>Minute 0: the machines are new and empty, the cluster's API answers, and its saved objects are there. Choose a service to see what it waits for.</p>
      {changed && (
        <nav>
          <button aria-pressed={!today} onClick={() => setToday(false)}>With {count(a.chosen.length, "change")}</button>
          <button aria-pressed={today} onClick={() => setToday(true)}>As it is today</button>
        </nav>
      )}
      <p className="legend"><i className="wait" /> waits <i className="gap" /> the other side is up, next try not yet due <i className="start" /> starts <i className="never" /> waits for ever</p>
      <div className="chart">
        <div className="axis"><small className="unit">minutes</small><div>{ticks(end).map((t) => <small key={t} style={{ left: at(t) }}>{t / 60}</small>)}</div><small>ready</small></div>
        {rows.map((w) => (
          <button key={w.id} className="row" aria-expanded={open === w.id} onClick={() => setOpen(open === w.id ? "" : w.id)}>
            <span>{short(w.id)}</span>
            <div>{bars(p[w.id], end).map((b, i) => <i key={i} className={b.kind} style={{ left: at(b.from), width: at(b.to - b.from) }} />)}</div>
            <b className={p[w.id].ready === null ? "bad" : ""}>{p[w.id].ready === null ? "never" : clock(p[w.id].ready!)}</b>
          </button>
        ))}
      </div>
      {row && (
        <div className="box" role="status">
          <h3>{open}</h3>
          {row.steps.length === 0 && <p>It waits for nothing and starts at once.</p>}
          <ol>{row.steps.map((s, i) => (
            <li key={i}>
              {s.to === null ? <b className="bad">From {clock(s.from)}, for ever: </b> : <b>{clock(s.from)} to {clock(s.to)}: </b>}
              waits for {list(s.on.map(short))}. {s.why} <small>line {s.line}{s.to !== null && s.up !== null && s.to - s.up > 1 && `. It was up at ${clock(s.up)}, but the next try came at ${clock(s.to)}.`}</small>
            </li>))}
          </ol>
        </div>
      )}
      {lost > 30 && <p className="fine">Up to {clock(lost)} minutes on one service go by between two tries. Kubernetes doubles that gap after each failure, so a longer wait also brings a longer gap.</p>}
    </section>
  );
}

export function Loops({ a, hard, setChosen, setHard }: { a: Answer; hard: string[]; setChosen: (f: (old: string[]) => string[]) => void; setHard: (f: (old: string[]) => string[]) => void }) {
  return (
    <section id="loops">
      <h2>2. What holds it</h2>
      {a.loops_now === 0 && <p>No service needs itself, directly or through others.</p>}
      {a.loops_now > 0 && a.loops.length === 0 && <p className="good">All loops are open with the changes you chose.</p>}
      {a.loops.map((x, i) => (
        <article key={x.members.join()} className="loop">
          <h3>Loop {i + 1}: {x.members.length === 1 ? `${short(x.members[0])} needs itself` : `${list(x.members.map(short))} need each other`}</h3>
          <ul className="links">{x.links.map((l, j) => (
            <li key={j}>
              <b>{short(l.who)}</b> <span aria-label="needs">→</span> <b>{list(l.on.map(short))}</b> <em>{RULES[l.rule]}</em>
              <small>{l.why}</small>
              <code>line {l.line}: {l.text}</code>
            </li>))}
          </ul>
          {x.behind.length > 0 && <p className="fine">Also waiting until this loop opens: {list(x.behind.map(short))}.</p>}
          <h4>Ways to cut a link</h4>
          {x.options.length === 0 && <p>There is no change this app can write for this loop. It has to be solved by hand.</p>}
          <div className="cuts">{x.options.map((o) => (
            <button key={o.id} onClick={() => setChosen((old) => pick(old, o.id))}>
              <b>{o.title}</b><small>{count(o.days, "day")}. {o.gives_up}</small>{!o.allowed && <small className="bad">Not in the advice: you ruled this kind out.</small>}
            </button>))}
          </div>
        </article>
      ))}
      {a.chosen.length > 0 && (
        <div className="chosen">
          <h3>Chosen changes</h3>
          <ul>{a.mine.fixes.map((f) => <li key={f.id}><span>{f.title}</span><button onClick={() => setChosen((old) => old.filter((x) => x !== f.id))}>Take back</button></li>)}</ul>
          <button onClick={() => setChosen(() => [])}>Take all back</button>
        </div>
      )}
      {a.asks.length > 0 && (
        <details open={a.hard.length > 0}>
          <summary>{count(a.asks.length, "call")} between services that may matter too</summary>
          <p>These programs call another service while they run. The files do not say whether they can start without the answer. Tick the ones that cannot.</p>
          {a.asks.map((x) => (
            <label key={x.id} className="tick">
              <input type="checkbox" checked={hard.includes(x.id)} onChange={(e) => { const on = e.target.checked; setHard((old) => (on ? pick(old, x.id) : old.filter((h) => h !== x.id))); }} />
              <span>{short(x.who)} cannot start without {short(x.on)} <small>line {x.line}</small></span>
            </label>))}
        </details>
      )}
      <details>
        <summary>What is taken as up from the first minute</summary>
        <ul>{[...a.outside, "The cluster's API, its saved objects, the machines and the routing of service addresses on them."].map((x) => <li key={x}>{x}</li>)}{a.notes.map((x) => <li key={x}>{x}</li>)}</ul>
      </details>
    </section>
  );
}

export function save(name: string, text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
  const link = Object.assign(document.createElement("a"), { href: url, download: name });
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function Take({ a }: { a: Answer }) {
  const [copied, setCopied] = useState("");
  const plan = a.chosen.length ? a.mine : a.advice ?? a.mine, text = note(a, plan);
  const copy = () => navigator.clipboard.writeText(text).then(() => setCopied("Copied."), () => setCopied("The browser did not allow it. Select the text and copy it."));
  return (
    <section id="take">
      <h2>4. Take it with you</h2>
      <div className="two">
        <div>
          <h3>The note for your leadership</h3>
          <pre className="note">{text}</pre>
          <button onClick={copy}>Copy the note</button> <span role="status">{copied}</span>
        </div>
        <div>
          <h3>The changed files</h3>
          {a.files ? (
            <>
              <p>{a.checked ? "The app read the changed files again and got the same start times." : <b className="bad">Read again, the changed files give other start times. Do not use them as they are.</b>}</p>
              <pre className="diff">{a.diff.split("\n").map((l, i) => <span key={i} className={l[0] === "+" ? "add" : l[0] === "-" ? "del" : ""}>{l + "\n"}</span>)}</pre>
              <button className="main" onClick={() => save("platform.yaml", a.files)}>Download platform.yaml</button>
              <h3>To do besides the files</h3>
              <ul>{a.mine.fixes.map((f) => <li key={f.id}>{f.also}</li>)}<li>Rehearse it: start an empty cluster from these files.</li></ul>
            </>
          ) : !a.loops_now ? <p>No change is needed, so there are no new files.</p> : <p>Choose changes in step 2, or press <b>Use the advised changes</b>. The edited lines then show here.</p>}
        </div>
      </div>
    </section>
  );
}
