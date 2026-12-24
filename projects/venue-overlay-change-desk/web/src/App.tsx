import { useEffect, useMemo, useState } from "react";
import { shiftOps } from "./core/counter";
import { sayDay, workingDaysBetween } from "./core/dates";
import { evaluate, usd, withRequest } from "./core/evaluate";
import { issue } from "./core/issue";
import { search } from "./core/search";
import { freshDesk, LIMITS, readDesk, type Desk } from "./core/store";
import type { Brief, CheckId, Op, Project } from "./core/types";
import { DateField, NumberField } from "./Fields";
import { BriefPage, IssuedPage, OwnPage, Reviews } from "./Pages";
import { Plan } from "./Plan";
import { LABELS, names, Register } from "./Register";

const KEY = "overlay-desk-1";
const TABS = ["Decide", "Who signs again", "Brief and rules", "Your own venue", "Issued"] as const;
type Tab = (typeof TABS)[number];
const WORDS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"];

function load(): Desk {
  try { return readDesk(localStorage.getItem(KEY)) ?? freshDesk(); } catch { return freshDesk(); }
}

export function App() {
  const [desk, setDesk] = useState(load);
  const [tab, setTab] = useState<Tab>("Decide");
  const [openId, setOpenId] = useState<string | null>(null);
  const [focus, setFocus] = useState<CheckId | null>(null);
  const [dragged, setDragged] = useState<Project | null>(null);
  const [loads, setLoads] = useState(0);
  const { project, pins, selection } = desk;
  const { brief } = project;

  useEffect(() => { try { localStorage.setItem(KEY, JSON.stringify(desk)); } catch { /* A full or closed store only means that a reload starts fresh. */ } }, [desk]);

  const found = useMemo(() => search(project, pins), [project, pins]);
  const shown = dragged ?? project;
  const result = useMemo(() => evaluate(shown, selection), [shown, selection]);
  const failing = result.checks.filter((c) => !c.ok);
  const focused = result.checks.find((c) => c.id === focus) ?? null;
  const same = found.best.ids.join() === result.ids.join();
  const dropped = project.requests.filter((r) => !found.best.ids.includes(r.id)).map((r) => r.id);

  const setOps = (id: string, ops: Op[] | null, select?: string[]) => setDesk((d) => {
    const changed = ops ? withRequest(d.project, id, ops) : { ...d.project, requests: d.project.requests.map((r) => (r.id === id && r.asked ? { ...r, ops: r.asked, asked: undefined } : r)) };
    return { ...d, project: changed, selection: select ? changed.requests.map((r) => r.id).filter((x) => select.includes(x)) : d.selection };
  });
  const onDrag = (id: string, dx: number, dy: number, done: boolean) => {
    const r = project.requests.find((q) => q.id === id)!;
    const ops = shiftOps(project.plan, r.ops, dx, dy);
    setDragged(done ? null : withRequest(project, id, ops));
    if (done && (dx || dy)) setOps(id, ops);
  };
  const setBrief = (change: Partial<Brief>) => setDesk((d) => ({ ...d, project: { ...d.project, brief: { ...d.project.brief, ...change } } }));
  const show = (d: Desk) => { setDesk(d); setFocus(null); setOpenId(null); setDragged(null); setTab("Decide"); setLoads(loads + 1); };
  const issueNow = () => {
    const made = issue(project, selection, same ? found.out : {});
    const before = { project, pins, selection };
    setDesk((d) => ({ project: made.project, pins: {}, selection: [], issued: [...d.issued.slice(-9), { revision: made.revision, text: made.text, before }] }));
    setFocus(null); setOpenId(null); setTab("Issued");
  };
  const undo = () => setDesk((d) => { const last = d.issued[d.issued.length - 1]; return { ...last.before, issued: d.issued.slice(0, -1) }; });

  const n = result.ids.length, of = project.requests.length;
  const who = !of ? "No request is open" : n === 0 ? "No request ticked" : n === of ? `All ${WORDS[n]} ${n === 1 ? "request" : "requests"} in` : `${n} of ${of} requests in`;
  const verdict = failing.length ? `the plan fails ${WORDS[failing.length]} of its eight checks` : "the plan passes all eight checks";

  return (
    <>
      <header className="block">
        <div className="name"><h1>{project.venue}</h1><p>Overlay plan, revision {project.revision}. Which change requests go into the design freeze?</p></div>
        <div className="cell"><span>Status date</span><b>{sayDay(brief.statusDate)}</b></div>
        <div className="cell"><DateField label="Design freeze" value={brief.freezeDate} onSave={(freezeDate) => setBrief({ freezeDate })} /><small>{workingDaysBetween(brief.statusDate, brief.freezeDate)} working days</small></div>
        <div className="cell"><NumberField label="Contingency left, $" value={brief.contingency} min={LIMITS.contingency[0]} max={LIMITS.contingency[1]} onSave={(contingency) => setBrief({ contingency })} /></div>
        <button onClick={() => show(freshDesk())}>Reset sample data</button>
      </header>
      <nav aria-label="Screens">{TABS.map((t) => <button key={t} aria-current={tab === t ? "page" : undefined} onClick={() => setTab(t)}>{t}{t === "Issued" && desk.issued.length ? ` (${desk.issued.length})` : ""}</button>)}</nav>
      <main key={loads}>
        {tab === "Decide" && <>
          <section className={`verdict ${failing.length ? "fail" : "pass"}`}>
            <div>
              <h2>{who}: {verdict}.</h2>
              {of > 0 && <p>{same ? "This is the best package" : "Best package"}{found.best.ok ? "" : " still fails a check"}: {found.best.ids.length ? `take ${names(found.best.ids)}` : "take none"}{dropped.length ? `, leave out ${names(dropped)}` : ""}. It costs {usd(found.best.cost)}. {found.passing} of {found.tried} possible packages pass.</p>}
            </div>
            <div className="acts">
              {!same && <button className="primary" onClick={() => { setDesk((d) => ({ ...d, selection: found.best.ids })); setFocus(null); }}>Take the best package</button>}
              <button className={same ? "primary" : ""} disabled={!!failing.length || !n} title={failing.length ? "All eight checks must pass first" : ""} onClick={issueNow}>Issue decision</button>
            </div>
          </section>
          <section className="checks" aria-label="Checks">
            {result.checks.map((c) => (
              <button key={c.id} className={`${c.ok ? "ok" : "no"} ${focus === c.id ? "on" : ""}`} aria-pressed={focus === c.id} onClick={() => setFocus(focus === c.id ? null : c.id)}>
                <span>{LABELS[c.id]}</span><b>{c.value}</b><small>{c.ok ? "Pass" : "Fail"}, {c.limit}</small>
              </button>
            ))}
          </section>
          <div className="work">
            <Register desk={desk} found={found} openId={openId} onOpen={(id) => { setOpenId(id); setFocus(null); }} update={setDesk} setOps={(...a) => { setOps(...a); setFocus(null); }} />
            <section className="sheet" aria-label="Site plan">
              <div className="caption">
                {focused ? <><div><b>{LABELS[focused.id]}.</b> {focused.notes.map((t) => <span key={t}>{t} </span>)}</div><button onClick={() => setFocus(null)}>Whole site</button></>
                  : <div>{failing.length ? "Press a red check above to see where it breaks. " : ""}Blue is what the ticked requests change, dashed is how it was. {openId && selection.includes(openId) ? `Drag ${openId} on the plan and the checks follow.` : "Open a request to move it on the plan."}</div>}
              </div>
              {found.conflicts.length > 0 && <p className="pairs"><b>Fine alone, not together:</b> {found.conflicts.slice(0, 5).map((c) => `${names(c.ids)} (${LABELS[c.check]})`).join("; ")}.</p>}
              <Plan project={shown} result={result} focus={focused} openId={openId} onDrag={onDrag} onPick={(id) => setOpenId(id)} />
            </section>
          </div>
        </>}
        {tab === "Who signs again" && <Reviews desk={desk} result={result} />}
        {tab === "Brief and rules" && <BriefPage desk={desk} update={setDesk} />}
        {tab === "Your own venue" && <OwnPage desk={desk} onLoad={show} />}
        {tab === "Issued" && <IssuedPage desk={desk} onUndo={undo} />}
      </main>
      <footer>Invented venue, departments and prices. A planning aid, not a code review.</footer>
    </>
  );
}
