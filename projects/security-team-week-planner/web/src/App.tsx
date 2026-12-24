import { useCallback, useEffect, useRef, useState } from "react";
import { getHire, getPlan, getSample } from "./api";
import { Dialog, ItemEditor, PasteEditor, PersonEditor, RulesEditor } from "./Editors";
import type { Answer, Give, HireOption, Item, Kind, Person, Plan, Setup } from "./types";
import { DATA, KINDS, SKILLS, WAYS, cell, compare, day, groupBy, load, missed, plural, save, withAnswer, type Change } from "./view";

type Open = { what: "item"; item: Item | null; kind: Kind } | { what: "person"; person: Person | null } | { what: "rules" }
  | { what: "paste" } | { what: "note"; to: string; text: string } | null;
interface State { setup: Setup; answers: Answer[]; because: string | null }

export default function App() {
  const [state, setState] = useState<State | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [change, setChange] = useState<{ because: string; diff: Change } | null>(null);
  const [error, setError] = useState(""), [busy, setBusy] = useState(true), [tries, setTries] = useState(0);
  const [open, setOpen] = useState<Open>(null);
  const [hire, setHire] = useState<HireOption[] | string | null>(null);
  const shown = useRef<Plan | null>(null);

  const reset = useCallback(async () => {
    setBusy(true); setError("");
    try {
      const setup = await getSample();
      shown.current = null;
      setChange(null);
      setState({ setup, answers: [], because: null });
    } catch (e) { setError((e as Error).message); setBusy(false); }
  }, []);

  useEffect(() => {
    const saved = load();
    if (saved) setState({ ...saved, because: null }); else void reset();
  }, [reset]);

  useEffect(() => {
    if (!state) return;
    save(state.setup, state.answers);
    const stop = new AbortController();
    setBusy(true); setHire(null);
    getPlan(state.setup, state.answers, stop.signal).then((next) => {
      if (state.because && shown.current) setChange({ because: state.because, diff: compare(shown.current, next) });
      shown.current = next;
      setPlan(next); setError(""); setBusy(false);
    }).catch((e: Error) => {
      if (e.name !== "AbortError") { setError(e.message); setBusy(false); }
    });
    return () => stop.abort();
  }, [state, tries]);

  if (!state || !plan) {
    return <main className="wait"><h1>Security team week planner</h1>
      {error ? <><p className="error" role="alert">{error}</p><div className="row"><button className="primary" onClick={() => (state ? setTries(tries + 1) : void reset())}>Try again</button><button onClick={reset}>Reset sample data</button></div></>
        : <p role="status">Working out the plan…</p>}</main>;
  }

  const { setup, answers } = state;
  const edit = (next: Setup, because: string) => { setOpen(null); setState({ setup: next, answers: answers.filter((a) => next.items.some((i) => i.id === a.item)), because }); };
  const reply = (g: Give, answer: Answer["answer"]) => setState({
    setup, answers: withAnswer(answers, { item: g.item, give: g.give, answer, weeks: Math.max(1, g.weeks) }),
    because: `${g.to} ${answer === "agreed" ? "agreed" : "said no"}`,
  });
  const undo = (a: Answer) => setState({ setup, answers: answers.filter((x) => x !== a), because: "The answer was taken back" });
  const title = (id: string) => setup.items.find((i) => i.id === id)?.title ?? id;
  const facts = new Map(plan.items.map((i) => [i.item, i]));
  const done = new Map(plan.done.map((d) => [d.item, d]));
  const pinch = plan.pinch;
  const pinchItems = pinch ? setup.items.filter((i) => pinch.items.includes(i.id)).sort((a, b) => a.kind.localeCompare(b.kind)) : [];
  const toAgree = plan.gives.filter((g) => !g.agreed);
  const escalations = [...plan.breaches, ...plan.already_late];
  const openItem = (item: Item) => setOpen({ what: "item", item, kind: item.kind });

  const download = () => {
    const url = URL.createObjectURL(new Blob([plan.record], { type: "text/markdown" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: "decision-record.md" });
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  const askHire = async () => {
    setHire("Trying each kind of engineer…");
    try { setHire((await getHire(setup, answers)).options); } catch (e) { setHire((e as Error).message); }
  };

  return (
    <div className={busy ? "busy" : ""}>
      <header>
        <strong>Security team week planner</strong>
        <nav><a href="#decide">Settle today</a><a href="#weeks">Who does what</a><a href="#work">The work</a><a href="#team">Team and rules</a></nav>
        <button onClick={reset}>Reset sample data</button>
      </header>
      <main>
        {error && <div className="error banner" role="alert"><p><strong>The last change could not be planned.</strong> {/[.!?]$/.test(error) ? error : `${error}.`} The plan below is still the one before it.</p><button onClick={() => setTries(tries + 1)}>Try again</button></div>}

        <section className="top">
          <p className="when">{day(setup.start, true)}, plan for {plural(setup.weeks, "week")}</p>
          {pinch ? <h1>Your team is {plural(pinch.short, "engineer-day")} short by {day(pinch.by)}</h1>
            : <h1>{plan.fits ? "Everything your team promised fits" : plan.nobody.length ? "Your team lacks a skill this work needs" : "The days add up, but the work still does not fit"}</h1>}
          <p className="lead">{plan.pinch_text ?? `Reviews, findings and projects all land in time, up to ${day(plan.ends)}.`}
            {pinch && !pinchItems.some((i) => i.kind === "project") && " No project is in this group, so pausing projects alone will not fix it."}</p>
          {pinch && <Pinch pinch={pinch} items={pinchItems} onOpen={openItem} />}
          <dl className="counts">
            <div><dt>Worked oldest first, as it comes in</dt><dd>{plural(plan.as_they_come.length, "missed date")}</dd></div>
            <div><dt>With the plan below</dt><dd>{plural(missed(plan), "missed date")}</dd></div>
            <div><dt>Given up to get there</dt><dd>{plural(plan.cost, "point")}{plan.vendor.days > 0 && <small> with ${plan.vendor.money.toLocaleString("en-US")} of vendor days</small>}</dd></div>
          </dl>
          {!plan.proven && <p className="note">This is the best plan found in the time allowed. A better one may exist.</p>}
        </section>

        <section id="decide">
          <div className="head"><h2>Settle today</h2><button onClick={download}>Download decision record</button></div>
          {change && <div className="change" role="status">
            <div className="head"><strong>{change.because}. {change.diff.added.length + change.diff.dropped.length ? "The plan changed." : "The plan stays the same."}</strong><button onClick={() => setChange(null)}>Hide</button></div>
            {change.diff.added.length > 0 && <><p>Now needed</p><ul>{change.diff.added.map((t) => <li key={t}>{t}</li>)}</ul></>}
            {change.diff.dropped.length > 0 && <><p>No longer needed</p><ul className="gone">{change.diff.dropped.map((t) => <li key={t}>{t}</li>)}</ul></>}
            {change.diff.before !== change.diff.after && <p>Missed dates: {change.diff.before} before, {change.diff.after} now.</p>}
          </div>}
          {!toAgree.length && !escalations.length && <p>Nothing is waiting for an answer.</p>}

          {escalations.length > 0 && <h3>Escalate</h3>}
          {plan.breaches.map((b) => (
            <article key={b.item} className="ask late">
              <div><p className="to">Head of Security and {b.to}</p><h4>{b.what}</h4>
                <p>Every way out is closed:</p>
                <ul>{b.ruled_out.map((r) => <li key={r.give}><b className={r.kind}>{r.kind === "red_line" ? "Red line" : r.kind === "refused" ? "Refused" : "No help"}</b> {r.way}: {r.why}</li>)}</ul></div>
              <div className="row"><button onClick={() => setOpen({ what: "note", to: `Head of Security and ${b.to}`, text: b.note })}>Read the note</button></div>
            </article>
          ))}
          {plan.already_late.map((e) => (
            <article key={e.item} className="ask late">
              <div><p className="to">{e.to}</p><h4>{e.what}</h4><p>{e.why}</p></div>
              <div className="row"><button onClick={() => setOpen({ what: "note", to: e.to, text: e.note })}>Read the note</button></div>
            </article>
          ))}

          {groupBy(toAgree, (g) => g.to).map(([to, gives]) => (
            <div key={to}><h3>Ask the {to}</h3>
              {gives.map((g) => (
                <article key={g.item + g.give} className="ask">
                  <div><h4>{g.what}</h4><p><b>If they say no:</b> {g.if_no_price}</p>{g.if_no_steps.length > 0 && <ul>{g.if_no_steps.map((s) => <li key={s}>{s}</li>)}</ul>}</div>
                  <div className="row">
                    <button className="primary" disabled={busy} onClick={() => reply(g, "agreed")}>They agreed</button>
                    <button disabled={busy} onClick={() => reply(g, "refused")}>They said no</button>
                    <button onClick={() => setOpen({ what: "note", to, text: g.note })}>Read the note</button>
                  </div>
                </article>
              ))}
            </div>
          ))}

          {answers.length > 0 && <><h3>Answers so far</h3>
            <ul className="answers">{answers.map((a) => (
              <li key={a.item + a.give}><b className={a.answer}>{a.answer === "agreed" ? "Agreed" : "Refused"}</b> {WAYS[a.give]}: {title(a.item)}
                {a.answer === "refused" && a.give === "vendor" && " (holds for all vendor days)"}
                {plan.stale_answers.some((s) => s.item === a.item && s.give === a.give) && " (no longer possible, set aside)"}
                <button onClick={() => undo(a)}>Take back</button></li>
            ))}</ul></>}
        </section>

        <section id="weeks">
          <h2>Who does what</h2>
          <div className="scroll"><table className="grid">
            <thead><tr><th>Person</th>{plan.weeks.map((w) => <th key={w.monday}>Week of {day(w.monday).slice(4)}{w.holidays > 0 && <small> {plural(w.holidays, "holiday")}</small>}</th>)}</tr></thead>
            <tbody>{plan.load.map((l) => (
              <tr key={l.person}><th scope="row">{l.person}<small>{l.booked} of {l.available} days booked</small></th>
                {plan.weeks.map((w) => <td key={w.monday}>{cell(plan, l.person, w.monday).map((c) => {
                  const give = done.get(c.item)?.give;
                  return <div key={c.item} className={`job ${setup.items.find((i) => i.id === c.item)?.kind}`}><b>{c.days}d</b> {give === "vendor" ? "Brief the vendor: " : give === "light" ? "Light review: " : ""}{title(c.item)}</div>;
                })}</td>)}
              </tr>
            ))}</tbody>
          </table></div>
          <p className="key"><span className="job review">Design reviews</span> <span className="job finding">Findings</span> <span className="job project">Projects</span></p>
          <p>Days asked for and planned: {(Object.keys(KINDS) as Kind[]).map((k) => `${KINDS[k].toLowerCase()} ${plan.split.asked[k]} and ${plan.split.planned[k]}`).join(", ")}.</p>
        </section>

        <section id="work">
          <div className="head"><h2>The work</h2><button onClick={() => setOpen({ what: "paste" })}>Paste work from your tracker</button></div>
          {(["finding", "review", "project"] as Kind[]).map((kind) => (
            <div key={kind}>
              <div className="head"><h3>{KINDS[kind]}</h3><button onClick={() => setOpen({ what: "item", item: null, kind })}>Add</button></div>
              <div className="scroll"><table>
                <thead><tr><th>Title</th>{kind === "finding" && <><th>Scanner</th><th>Priority</th></>}<th>Data</th><th>Days</th><th>Needs</th>
                  <th>{kind === "finding" ? "Fix due" : kind === "review" ? "Launch" : "Due"}</th><th>Our part by</th><th>In the plan</th></tr></thead>
                <tbody>{setup.items.filter((i) => i.kind === kind).sort((a, b) => (facts.get(a.id)?.level ?? 0) - (facts.get(b.id)?.level ?? 0)).map((i) => {
                  const f = facts.get(i.id), d = done.get(i.id);
                  if (!f) return null;
                  return <tr key={i.id}>
                    <td><button className="link" onClick={() => openItem(i)}>{i.title}</button></td>
                    {kind === "finding" && <><td>{i.severity}</td><td><b className={`p p${f.level}`}>P{f.level}</b></td></>}
                    <td>{DATA[i.data ?? "none"]}</td><td>{i.days}</td><td>{i.needs.map((s) => SKILLS[s]).join(" + ")}</td>
                    <td>{kind === "finding" ? day(f.fix_due) : kind === "review" ? day(i.launch) : day(i.due) || "End of plan"}</td>
                    <td>{day(f.due)}</td>
                    <td>{f.later ? "After these weeks" : d?.finish ? `Done ${day(d.finish)}` : d?.give === "pause" ? "Paused" : "No room"}</td>
                  </tr>;
                })}</tbody>
              </table></div>
            </div>
          ))}
        </section>

        <section id="team">
          <div className="head"><h2>Team and rules</h2><div className="row"><button onClick={() => setOpen({ what: "person", person: null })}>Add a person</button><button onClick={() => setOpen({ what: "rules" })}>Change rules and prices</button></div></div>
          <div className="scroll"><table>
            <thead><tr><th>Person</th><th>Skills</th><th>Days a week</th><th>Days away</th></tr></thead>
            <tbody>{setup.people.map((p) => (
              <tr key={p.name}><td><button className="link" onClick={() => setOpen({ what: "person", person: p })}>{p.name}</button></td>
                <td>{p.skills.map((s) => SKILLS[s]).join(", ")}</td><td>{p.days_per_week}</td><td>{p.off?.map((o) => day(o)).join(", ") || "None"}</td></tr>
            ))}</tbody>
          </table></div>
          <h3>Case for one more engineer</h3>
          <p>Plans the same weeks again as if one more engineer, four days a week, had been there from day one.</p>
          <button onClick={askHire} disabled={typeof hire === "string" && hire.endsWith("…")}>Try each kind of engineer</button>
          {typeof hire === "string" && <p role="status">{hire}</p>}
          {Array.isArray(hire) && <div className="scroll"><table>
            <thead><tr><th>Another</th><th>Points given up</th><th>Dates with no way out</th><th>No longer needed</th></tr></thead>
            <tbody>{hire.map((h) => (
              <tr key={h.like}><td>{h.like}{!h.proven && <small> (not proven best)</small>}</td><td>{h.cost} (now {plan.cost})</td><td>{h.misses}</td>
                <td>{h.no_longer_needed.map((g) => `${WAYS[g.give]}: ${g.title}`).join("; ") || "Nothing changes"}</td></tr>
            ))}</tbody>
          </table></div>}
        </section>
        <footer>The team, the work and the prices are invented. Your changes stay in this browser.</footer>
      </main>

      {open?.what === "item" && <ItemEditor key={open.item?.id ?? "new"} setup={setup} item={open.item} kind={open.kind} onClose={() => setOpen(null)}
        facts={open.item && <Facts plan={plan} item={open.item} />} onSave={(s) => edit(s, "The work changed")} />}
      {open?.what === "person" && <PersonEditor setup={setup} person={open.person} onClose={() => setOpen(null)} onSave={(s) => edit(s, "The team changed")} />}
      {open?.what === "rules" && <RulesEditor setup={setup} onClose={() => setOpen(null)} onSave={(s) => edit(s, "The rules changed")} />}
      {open?.what === "paste" && <PasteEditor setup={setup} onClose={() => setOpen(null)} onSave={(s) => edit(s, "Work was added")} />}
      {open?.what === "note" && <Note to={open.to} text={open.text} onClose={() => setOpen(null)} />}
    </div>
  );
}

function Pinch({ pinch, items, onOpen }: { pinch: NonNullable<Plan["pinch"]>; items: Item[]; onOpen: (i: Item) => void }) {
  const has = (100 * pinch.available) / pinch.needed;
  return (
    <figure className="pinch">
      <div className="bar" aria-hidden="true">
        {items.map((i) => <span key={i.id} className={i.kind} style={{ width: `${(100 * i.days) / pinch.needed}%` }}>{i.days}d</span>)}
        <i style={{ left: `${has}%` }} />
      </div>
      <figcaption><span>{pinch.available} days there</span><span>{pinch.needed} days needed</span></figcaption>
      <ul>{items.map((i) => <li key={i.id}><button className="link" onClick={() => onOpen(i)}>{i.title}</button> {plural(i.days, "day")}</li>)}</ul>
    </figure>
  );
}

function Facts({ plan, item }: { plan: Plan; item: Item }) {
  const f = plan.items.find((i) => i.item === item.id);
  if (!f) return null;
  return (
    <div className="facts">
      {f.level && <><p><b className={`p p${f.level}`}>P{f.level}</b> {f.note}, so by {day(f.fix_due)}.</p><ul>{f.why.map((w) => <li key={w}>{w}</li>)}</ul></>}
      {f.promise && <p>Answer promised by {day(f.promise)}. Last day before the launch is at risk: {day(f.due)}.</p>}
      <p>{f.able.length ? `Can be done by: ${f.able.join(", ")}.` : "Nobody on the team has all the skills this needs."}</p>
      {f.red_lines.length > 0 && <><p>Red lines, whatever the price:</p><ul>{f.red_lines.map((r) => <li key={r.give}><b className="red_line">No {WAYS[r.give]}</b>: {r.why}</li>)}</ul></>}
    </div>
  );
}

function Note({ to, text, onClose }: { to: string; text: string; onClose: () => void }) {
  const area = useRef<HTMLTextAreaElement>(null);
  const [copied, setCopied] = useState("");
  const copy = async () => {
    area.current?.select();
    try { await navigator.clipboard.writeText(text); setCopied("Copied."); } catch { setCopied("The text is selected. Copy it with your keyboard."); }
  };
  return (
    <Dialog title={`Note to the ${to}`} onClose={onClose}>
      <textarea ref={area} readOnly rows={14} value={text} aria-label="Note text" />
      <div className="row"><button className="primary" onClick={copy}>Copy the note</button><span role="status">{copied}</span></div>
      <p>Nothing is sent from here.</p>
    </Dialog>
  );
}
