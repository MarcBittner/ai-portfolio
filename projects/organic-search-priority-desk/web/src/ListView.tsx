import { useEffect, useRef, useState } from "react";
import { briefText, forecast, writeBrief } from "./core/brief";
import { checkClaims } from "./core/claims";
import { datesFor, showDate } from "./core/cycle";
import { factsFor } from "./core/readout";
import { exampleRequest } from "./core/sample";
import { money, num, pct, shortPage, signed } from "./core/text";
import { TEAMS, TEAM_NAME, TYPES, TYPE_NAME } from "./core/types";
import type { Diagnosis, Line, Move, Plan, WorkType } from "./core/types";
import { makeItem } from "./core/work";
import { normalisePage } from "./core/csv";
import { sectionOf } from "./core/model";
import type { State } from "./state";

type Change = (label: string, f: (s: State) => State, focus?: string) => void;
interface Props {
  state: State; plan: Plan; d: Diagnosis; notes: string[]; change: Change;
  note: { label: string; focus?: string; moves: Move[] } | null; clearNote: () => void;
  onCommit: () => void; onReopen: () => void; onResults: () => void;
}

const way = (before: number, now: number) => {
  const p = pct(before, now);
  return p === 0 ? "level" : `${p > 0 ? "up" : "down"} ${Math.abs(p)}%`;
};
const STATUS = { go: "goes out", wait: "waits", held: "held", none: "no search effect", new: "new", gone: "off the list" };
const GROUPS = [
  ["go", "Goes to the teams this month", "", "going out"],
  ["wait", "Waits", "Ranked, but the hours or the page are already taken.", "waiting"],
  ["held", "Held by the claims check", "Not one hour is spent until the wording changes.", "held by claims"],
  ["none", "No search effect", "Nothing in the data says it would win clicks or citations, or it was tried and failed.", "with no search effect"],
] as const;
const SHOWN = 40;

function Causes({ d }: { d: Diagnosis }) {
  const rows = [
    ["New AI answers", d.causes.ai, "Position held, the answer took the click. Being the cited source helps. A rewrite for ranking does not."],
    ["Position", d.causes.ranking, "Other pages moved above. Refresh, merge or repair."],
    ["Click rate", d.causes.snippet, "Same position, no AI answer, fewer clicks. Title and description."],
    ["Demand", d.causes.demand, "People searched more or less. No page change alters that."],
  ] as const;
  const widest = Math.max(1, ...rows.map((r) => Math.abs(r[1])));
  return (
    <section className="causes" aria-label="Why non-branded clicks moved">
      <h2>Why non-branded clicks moved</h2>
      <ul>
        {rows.map(([name, n, means]) => (
          <li key={name} title={`${name}: ${signed(n)} clicks`}>
            <span className="cause">{name}</span>
            <span className="axis" aria-hidden="true"><i className={n < 0 ? "loss" : "gain"} style={{ width: `${(Math.abs(n) / widest) * 50}%` }} /></span>
            <b>{signed(n)}</b>
            <small>{means}</small>
          </li>
        ))}
      </ul>
    </section>
  );
}

export function ListView({ state, plan, d, notes, change, note, clearNote, onCommit, onReopen, onResults }: Props) {
  const [open, setOpen] = useState<string | null>(null);
  const [all, setAll] = useState(false);
  const moves = useRef<HTMLDivElement>(null);
  const label = note?.label;
  useEffect(() => {
    const box = moves.current?.getBoundingClientRect();
    if (box && (box.top < 0 || box.top > window.innerHeight - 80)) moves.current!.scrollIntoView({ block: "start" });
  }, [label]);
  const { settings: s, commitment } = state;
  const t = d.totals;
  const locked = !!commitment;
  const going = plan.lines.filter((l) => l.status === "go");
  const worth = going.reduce((sum, l) => sum + l.value, 0);
  const find = (id: string) => plan.lines.find((l) => l.id === id || l.members?.some((m) => m.id === id));
  const show = (id: string) => {
    const line = find(id);
    if (!line) return;
    setAll(true);
    setOpen(line.id);
    setTimeout(() => document.getElementById("line-" + line.id)?.scrollIntoView({ block: "center" }));
  };
  const hides = t.brandedNow > t.brandedBefore && t.openNow < t.openBefore;
  const lostElsewhere = d.causes.ranking + d.causes.ai + d.causes.snippet;
  const carried = t.openNow >= t.openBefore && d.causes.demand > 0 && lostElsewhere < 0;
  const push = s.pushes.map((p) => `“${p.topic}” (${p.channel}${p.date ? ", " + (/^\d{4}-\d\d-\d\d$/.test(p.date) ? showDate(p.date) : p.date) : ""})`).join(", ");
  const focus = note?.focus ? find(note.focus) : undefined;

  return (
    <>
      <section className="top">
        <div>
          <p className="period">{s.curLabel} against {s.prevLabel}</p>
          <h1>Clicks are {way(t.before, t.now)}. <em className={t.openNow < t.openBefore ? "down" : ""}><span className="keep">Non-branded</span> clicks are {way(t.openBefore, t.openNow)}.</em></h1>
          <p>
            Branded clicks are {way(t.brandedBefore, t.brandedNow)}
            {push && Math.abs(d.pushClicks) >= 1 ? <>: searches that name {push} brought {signed(d.pushClicks)}</> : null}.
            {hides ? ` That hides ${num(t.openBefore - t.openNow)} lost non-branded clicks.` : ""}
            {carried ? ` More searches added ${num(d.causes.demand)} non-branded clicks. Without them the site would be down ${num(-lostElsewhere)}.` : ""}
          </p>
          <dl className="figures">
            <div><dt>Non-branded clicks</dt><dd>{num(t.openBefore)} to {num(t.openNow)}</dd></div>
            <div><dt>AI answers that cite the site</dt><dd>{d.answers.tracked ? `${d.answers.cited} of ${d.answers.tracked}` : "not tracked"}</dd></div>
            <div><dt>Clicks with a hidden query</dt><dd>{num(t.hiddenNow)}, left out</dd></div>
          </dl>
          {notes.map((n) => <p key={n} className="warn">{n}</p>)}
          {t.brandedBefore + t.brandedNow === 0 && <p className="warn">No branded query found, so brand searches may be counted as non-branded. Set the brand terms under Your data.</p>}
        </div>
        <Causes d={d} />
      </section>

      {locked && (
        <p className="notice">
          This plan is with the teams and its forecasts are frozen. Launch by {showDate(commitment.dates.launch)}.{" "}
          <button onClick={onResults}>See results</button> <button onClick={onReopen}>Reopen the plan</button>
        </p>
      )}

      <div className="work">
        <section aria-label="Ranked list">
          <div className="listhead">
            <h2>One list, {going.length} {going.length === 1 ? "line goes" : "lines go"} out, worth about {money(worth)} in 28 days</h2>
            {!locked && <button className="main" disabled={!going.length} onClick={onCommit}>Commit this plan</button>}
          </div>
          <p className="jump">
            {GROUPS.map(([status, , , word]) => {
              const n = plan.lines.filter((l) => l.status === status).length;
              return n > 0 && <a key={status} href={"#group-" + status}>{n} {word}</a>;
            })}
          </p>
          {note && (
            <div className="moves" role="status" ref={moves}>
              <button className="close" onClick={clearNote} aria-label="Close">×</button>
              <strong>{note.label}</strong>
              {focus && (
                <p>
                  {focus.rank ? `#${focus.rank}, ` : ""}{focus.rank ? STATUS[focus.status] : STATUS[focus.status][0].toUpperCase() + STATUS[focus.status].slice(1)}. {focus.reason}{" "}
                  {focus.instead && find(focus.instead) && <button onClick={() => show(focus.instead!)}>Show what helps this page: {find(focus.instead)!.title}</button>}
                </p>
              )}
              {note.moves.filter((m) => m.id !== note.focus).length > 0 ? (
                <ul>
                  {note.moves.filter((m) => m.id !== note.focus).slice(0, 8).map((m) => (
                    <li key={m.id}><b>{m.title}</b>: {m.from === "new" ? "new" : STATUS[m.from]} → {STATUS[m.to]}. {m.to === "go" ? "It fits now." : m.reason}</li>
                  ))}
                </ul>
              ) : <p>Nothing else changed places.</p>}
            </div>
          )}
          {GROUPS.map(([status, name, help]) => {
            const lines = plan.lines.filter((l) => l.status === status);
            if (!lines.length) return null;
            return (
              <div key={status} id={"group-" + status} className={"group " + status}>
                <h3>{name} <span>{help}</span></h3>
                {status === "go" && <div className="cols" aria-hidden="true"><span>Rank</span><span>Work and reason</span><span>Forecast, 28 days</span><span>Hours</span><span>Value per 1% of capacity</span></div>}
                {(all ? lines : lines.slice(0, SHOWN)).map((l) => (
                  <Row key={l.id} l={l} d={d} state={state} open={open === l.id} toggle={() => setOpen(open === l.id ? null : l.id)} change={change} locked={locked} show={show} title={(id) => find(id)?.title} />
                ))}
                {!all && lines.length > SHOWN && <button onClick={() => setAll(true)}>Show {lines.length - SHOWN} more</button>}
              </div>
            );
          })}
        </section>
        <aside>
          <Request d={d} change={change} locked={locked} sample={state.sample} state={state} />
          <Capacity plan={plan} change={change} locked={locked} />
          <Readout state={state} plan={plan} d={d} />
        </aside>
      </div>
    </>
  );
}

function Row({ l, d, state, open, toggle, change, locked, show, title }: {
  l: Line; d: Diagnosis; state: State; open: boolean; toggle: () => void; change: Change; locked: boolean; show: (id: string) => void; title: (id: string) => string | undefined;
}) {
  const active = l.status === "go" || l.status === "wait";
  return (
    <article id={"line-" + l.id} className={open ? "row open" : "row"}>
      <button className="summary" onClick={toggle} aria-expanded={open}>
        <span className="rank">{l.rank ?? "–"}</span>
        <span className="what">
          <b>{l.title}</b>
          <small className="tags">
            {l.members ? "" : l.pages.map(shortPage).join(" + ")}
            {l.requester && <i>Asked by {l.requester}</i>}
            {l.claims.level !== "green" && <i className={l.claims.level}>{l.claims.level === "red" ? "Claims: not allowed" : "Claims: needs review"}</i>}
          </small>
          <span>{l.basis}</span>
          {l.status !== "go" && l.reason !== l.basis && <span className="reason">{l.reason}</span>}
        </span>
        <span className="cell" data-label="Forecast">{active ? <>{forecast(l).replace(" in 28 days", "")}<small>{money(l.value)}</small></> : "none"}</span>
        <span className="cell" data-label="Hours">{TEAMS.filter((k) => l.hours[k] > 0).map((k) => `${{ dev: "Dev", content: "Content", claims: "Claims", seo: "SEO" }[k]} ${l.hours[k]}`).join(", ") || "0"}</span>
        <span className="cell score" data-label="Value per 1%">{active ? `$${(l.score / 100).toFixed(2)}` : ""}</span>
      </button>
      {open && <Detail l={l} d={d} state={state} change={change} locked={locked} show={show} title={title} />}
    </article>
  );
}

function Detail({ l, d, state, change, locked, show, title }: { l: Line; d: Diagnosis; state: State; change: Change; locked: boolean; show: (id: string) => void; title: (id: string) => string | undefined }) {
  const [wording, setWording] = useState(l.wording);
  const [copied, setCopied] = useState("");
  const brief = writeBrief(l, d, state.commitment?.dates ?? datesFor(state.settings.launchBy));
  const section = d.pages.find((p) => p.page === l.pages[0])?.section ?? sectionOf(l.pages[0]);
  const live = wording !== l.wording ? checkClaims(wording, "", section) : l.claims;
  const publishes = !l.members && ["snippet", "refresh", "cite", "new"].includes(l.type);
  const edit = (label: string, e: State["edits"][string]) => change(label, (s) => ({ ...s, edits: { ...s.edits, [l.id]: { ...s.edits[l.id], ...e } } }), l.id);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(briefText(brief));
      setCopied("Copied");
    } catch {
      setCopied("The browser refused. Select the text instead.");
    }
  };
  return (
    <div className="detail">
      {l.instead && title(l.instead) && <p><button onClick={() => show(l.instead!)}>Show what helps this page: {title(l.instead)}</button></p>}
      {publishes && (
        <form className="wording" onSubmit={(e) => { e.preventDefault(); edit("Wording checked again", { wording: wording.trim() }); }}>
          <label>{l.type === "new" ? "Working title, which is also the search it should win" : "Planned wording"}
            <input value={wording} maxLength={200} disabled={locked} onChange={(e) => setWording(e.target.value)} placeholder="What the page would say" />
          </label>
          <p className={"claim " + live.level}>{live.reasons.join(" ")}</p>
          <div className="buttons">
            {live.suggestion && <button type="button" disabled={locked} onClick={() => setWording(live.suggestion!)}>Use “{live.suggestion}”</button>}
            <button disabled={locked || wording.trim() === l.wording}>Check and re-rank</button>
          </div>
        </form>
      )}
      {!l.members && (
        <fieldset className="hours" disabled={locked}>
          <legend>Hours for this work</legend>
          {TEAMS.map((k) => (
            <label key={k}>{TEAM_NAME[k]}
              <NumberBox value={l.hours[k]} max={500} onChange={(n) => edit(`${TEAM_NAME[k]} hours for “${l.title}” set to ${n}`, { hours: { ...state.edits[l.id]?.hours, [k]: n } })} />
            </label>
          ))}
        </fieldset>
      )}
      <div className="brief">
        <div className="listhead"><h4>Brief for the teams</h4><button onClick={copy}>{copied || "Copy brief"}</button></div>
        {l.status === "held" && <p className="claim red">Do not send this brief. The wording is not allowed yet.</p>}
        {brief.blocks.map((b) => (
          <div key={b.team}>
            <h5>{b.team}, {b.hours} h</h5>
            <ul>{b.do.map((x, i) => <li key={i}>{x}</li>)}</ul>
            {b.accept.length > 0 && <><p className="done">Done when</p><ul className="checks">{b.accept.map((x) => <li key={x}>{x}</li>)}</ul></>}
          </div>
        ))}
        <div><h5>Outcome</h5><ul>{brief.outcome.map((x) => <li key={x}>{x}</li>)}</ul></div>
      </div>
      {l.source === "request" && !locked && <button onClick={() => change(`“${l.title}” dropped`, (s) => ({ ...s, requests: s.requests.filter((r) => r.id !== l.id) }))}>Drop this request</button>}
    </div>
  );
}

export function NumberBox({ value, onChange, max = 100000, step = 1, label }: { value: number; onChange: (n: number) => void; max?: number; step?: number; label?: string }) {
  const [text, setText] = useState<string | null>(null);
  const done = () => {
    if (text === null) return;
    const n = Number(text);
    if (text.trim() && Number.isFinite(n) && n !== value) onChange(Math.min(max, Math.max(0, n)));
    setText(null);
  };
  return (
    <input type="number" min={0} max={max} step={step} aria-label={label} value={text ?? String(value)} onChange={(e) => setText(e.target.value)} onBlur={done}
      onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); done(); } }} />
  );
}

function Capacity({ plan, change, locked }: { plan: Plan; change: Change; locked: boolean }) {
  return (
    <fieldset className="panel" disabled={locked}>
      <h2>Hours this month</h2>
      {TEAMS.map((k) => (
        <div className="cap" key={k}>
          <label>{TEAM_NAME[k]}
            <NumberBox value={plan.caps[k]} max={2000} onChange={(n) => change(`${TEAM_NAME[k]} hours changed from ${plan.caps[k]} to ${n}`, (s) => ({ ...s, settings: { ...s.settings, caps: { ...s.settings.caps, [k]: n } } }))} />
          </label>
          <span className="meter" aria-hidden="true"><i style={{ width: `${plan.caps[k] ? Math.min(100, (plan.used[k] / plan.caps[k]) * 100) : 0}%` }} /></span>
          <small>{num(plan.used[k])} planned, {num(plan.caps[k] - plan.used[k])} free</small>
        </div>
      ))}
      <p className="help">Rank is value divided by the share of the month a piece of work uses, added over the teams. Fewer hours for a team make its time dearer. Type a number and press Enter.</p>
    </fieldset>
  );
}

function Request({ d, change, locked, sample, state }: { d: Diagnosis; change: Change; locked: boolean; sample: boolean; state: State }) {
  const offered = sample && !state.requests.some((r) => r.pages[0] === exampleRequest.page) && !state.last;
  const [form, setForm] = useState({ page: offered ? shortPage(exampleRequest.page) : "", type: "refresh" as WorkType, who: offered ? exampleRequest.requester : "", wording: "", other: "", searches: "" });
  const [error, setError] = useState("");
  const set = (k: keyof typeof form) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });
  const full = (typed: string) => {
    const page = normalisePage(typed);
    return d.pages.find((p) => p.page === page || shortPage(p.page) === typed.trim())?.page ?? page;
  };
  const send = () => {
    if (!form.page.trim()) return setError("Name the page first.");
    const page = full(form.page);
    const known = d.pages.some((p) => p.page === page);
    if (form.type !== "new" && !known) return setError("That page is not in the export. Pick one from the list, or choose New page.");
    if (form.type === "new" && known) return setError("That page exists already. Choose another kind of work or a new address.");
    if (form.type === "new" && !form.wording.trim()) return setError("Say which search the new page should win.");
    if (form.type === "new" && !(Number(form.searches) > 0)) return setError("Give the searches in 28 days, or no outcome can be forecast.");
    const pages = [page];
    if (form.type === "consolidate") {
      const other = full(form.other);
      if (!form.other.trim() || other === page || !d.pages.some((p) => p.page === other)) return setError("Name the second page, one that is in the export.");
      pages.push(other);
    }
    const item = makeItem(form.type, pages, {
      source: "request", requester: form.who.trim() || "a colleague", wording: form.wording.trim(),
      ...(form.type === "new" ? { searches: Math.min(1e9, Number(form.searches)), title: `New page: ${form.wording.trim()}` } : {}),
    });
    setError("");
    setForm({ page: "", type: "refresh", who: "", wording: "", other: "", searches: "" });
    change(`Request ranked: ${item.title}`, (s) => {
      const { [item.id]: _, ...edits } = s.edits;
      return { ...s, edits, requests: [...s.requests.filter((r) => r.id !== item.id), item] };
    }, item.id);
  };
  return (
    <fieldset className="panel" disabled={locked}>
      <h2>Rank a request</h2>
      <form onSubmit={(e) => { e.preventDefault(); send(); }}>
        <label>Page<input list="pages" value={form.page} onChange={set("page")} maxLength={300} placeholder="/learn/…" /></label>
        <datalist id="pages">{d.pages.slice(0, 2000).map((p) => <option key={p.page} value={shortPage(p.page)} />)}</datalist>
        <label>Kind of work<select value={form.type} onChange={set("type")}>{TYPES.map((k) => <option key={k} value={k}>{TYPE_NAME[k]}</option>)}</select></label>
        {form.type === "consolidate" && <label>Page to merge into it<input list="pages" value={form.other} onChange={set("other")} maxLength={300} /></label>}
        <label>{form.type === "new" ? "Search it should win" : "Planned wording, if any"}<input value={form.wording} onChange={set("wording")} maxLength={200} /></label>
        {form.type === "new" && <label>Searches in 28 days<input type="number" min={1} value={form.searches} onChange={set("searches")} /></label>}
        <label>Asked by<input value={form.who} onChange={set("who")} maxLength={60} /></label>
        {error && <p className="error" role="alert">{error}</p>}
        <button className="main">Rank it</button>
      </form>
    </fieldset>
  );
}

function Readout({ state, plan, d }: { state: State; plan: Plan; d: Diagnosis }) {
  const [out, setOut] = useState<{ text: string; source: string; why: string; of: Plan } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const write = async () => {
    setBusy(true);
    setError("");
    try {
      const r = await fetch("api/readout", {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify(factsFor(d, plan, state.settings, state.commitment?.dates ?? datesFor(state.settings.launchBy), state.last)),
      });
      if (!r.ok) throw new Error();
      setOut({ ...(await r.json()), of: plan });
    } catch {
      setError("The server did not answer. The list still works. Try again in a moment.");
    }
    setBusy(false);
  };
  return (
    <section className="panel">
      <h2>Monday readout</h2>
      <p className="help">Sends the totals and work titles on this screen, not your export.</p>
      <button className="main" onClick={write} disabled={busy}>{busy ? "Writing…" : "Write the readout"}</button>
      {error && <p className="error" role="alert">{error}</p>}
      {out && (
        <div className="readout" role="status">
          <p className="source">{out.source === "model" ? "Written by a language model. Code checked its numbers, its ranks and its wording." : `Written by fixed rules. ${out.why}`}</p>
          {out.of !== plan && <p className="warn">The list changed after this was written.</p>}
          {out.text.split(/\n{2,}/).map((p, i) => <p key={i}>{p}</p>)}
        </div>
      )}
    </section>
  );
}
