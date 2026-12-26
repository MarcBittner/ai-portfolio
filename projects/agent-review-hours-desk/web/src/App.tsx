import { useCallback, useEffect, useRef, useState } from "react";
import { getPlan, getSample, Refused, runTest } from "./api.ts";
import { Board } from "./Board.tsx";
import { DataPage } from "./DataPage.tsx";
import { TestPanel } from "./TestPanel.tsx";
import { Trust } from "./Trust.tsx";
import type { Answer, Desk, Sample } from "./types.ts";
import { addHours, canFreeze, count, days, hours, hoursLabel, hurried, listed, nextStep, percent, sayDate, start, switchLabel, withRun } from "./words.ts";

const KEPT = "review-hours-desk-1";
const opening = (s: Sample): Desk => ({ tables: s.tables, today: s.today, version: s.version, limit: s.limit, hours: {}, own: false, run: null });

function kept(): Desk | null {
  try {
    return JSON.parse(sessionStorage.getItem(KEPT) ?? "null");
  } catch {
    return null;
  }
}

function keep(d: Desk) {
  try {
    sessionStorage.setItem(KEPT, JSON.stringify(d));
  } catch {
    // A full or blocked store only costs the reader the state after a reload.
  }
}

function useRoute() {
  const [hash, setHash] = useState(location.hash);
  useEffect(() => {
    const on = () => { setHash(location.hash); if (location.hash === "#data" || location.hash === "#week") window.scrollTo(0, 0); };
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  return hash === "#data" ? "data" : "week";
}

function Ways({ a }: { a: Answer }) {
  const { everything: e, trust: t, plan: p } = a.ways;
  const rows: [string, string, typeof e][] = [
    ["Review everything, faster", `${percent(e.pace ?? 1)} of the planned time for each change`, e],
    ["Trust the agent", "only its own flags wait", t],
    ["This plan", "full reviews where a miss costs most", p],
  ];
  const top = Math.max(...rows.map(([, , w]) => w.repair_days)) || 1;
  return (
    <section>
      <h2>Repair to expect from what goes out</h2>
      <ul className="ways">
        {rows.map(([name, text, w]) => (
          <li key={name} className={w === p ? "ours" : undefined}>
            <span><b>{name}</b><small>{text}</small></span>
            <span className="bar" aria-hidden="true"><i style={{ width: `${(w.repair_days / top) * 100}%` }} /></span>
            <span className="num"><b>{days(w.repair_days)} days</b><small>{w.out} go out, {w.wait} {w.wait === 1 ? "waits" : "wait"}</small></span>
          </li>
        ))}
      </ul>
      <p className="fine">
        The first line spreads the hours evenly and lets anybody review anything, so it is priced too kindly. Hurried reviews on record took
        {" "}{percent(a.pace.quick)} of the planned time and full ones {percent(a.pace.full)}; a pace between them counts in proportion.
        A change that waits adds no repair here, but it does not ship either.
      </p>
    </section>
  );
}

function People({ a, busy, onHours }: { a: Answer; busy: boolean; onHours: (name: string, h: number) => void }) {
  return (
    <section>
      <h2>Reviewers and their hours</h2>
      <p className="text">Change the hours and the plan follows. Nobody reviews a change they steered themselves.</p>
      <ul className="people">
        {a.people.map((p) => (
          <li key={p.name}>
            <span><b>{p.name}</b><small>{p.areas.join(", ")}</small></span>
            <span className="num">{+p.used.toFixed(2)} of {hours(p.hours)} used</span>
            <span className="step">
              <button aria-label={`Half an hour less for ${p.name}`} disabled={busy || p.hours <= 0} onClick={() => onHours(p.name, Math.max(0, p.hours - 0.5))}>-</button>
              <b>{hours(p.hours)}</b>
              <button aria-label={`Half an hour more for ${p.name}`} disabled={busy || p.hours >= 60} onClick={() => onHours(p.name, Math.min(60, p.hours + 0.5))}>+</button>
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}

function Update({ text }: { text: string }) {
  const [done, setDone] = useState("");
  useEffect(() => setDone(""), [text]);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setDone("Copied.");
    } catch {
      setDone("The browser did not allow it. Select the text and copy it by hand.");
    }
  };
  return (
    <section id="update" className="panel">
      <h2>The update for your CTO</h2>
      <p className="fine">Written by fixed rules from the plan above. No language model takes part.</p>
      <pre className="note">{text}</pre>
      <div className="actions"><button onClick={copy}>Copy the update</button><span role="status">{done}</span></div>
    </section>
  );
}

export function App() {
  const [sample, setSample] = useState<Sample | null>(null);
  const [desk, setDesk] = useState<Desk | null>(null);
  const [a, setAnswer] = useState<Answer | null>(null);
  const [draft, setDraft] = useState<Desk | null>(null);
  const [busy, setBusy] = useState("");
  const [wrong, setWrong] = useState("");
  const [showUpdate, setShowUpdate] = useState(false);
  const turn = useRef(0);
  const route = useRoute();

  const show = useCallback((d: Desk, answer: Answer) => {
    setDesk(d);
    setAnswer(answer);
    keep(d);
  }, []);

  /** Only the last request may change the page, so a slow answer cannot undo a newer one. */
  const go = useCallback(async (label: string, work: () => Promise<Desk>) => {
    const mine = ++turn.current;
    setBusy(label);
    setWrong("");
    try {
      const d = await work();
      const answer = await getPlan(d);
      if (mine === turn.current) show(d, answer);
      return mine === turn.current;
    } catch (e) {
      if (mine === turn.current) setWrong(e instanceof Refused ? e.message : "That did not work. Try again.");
      return false;
    } finally {
      if (mine === turn.current) setBusy("");
    }
  }, [show]);

  const open = useCallback(() => {
    void go("open", async () => {
      const s = await getSample();
      setSample(s);
      const old = kept();
      if (!old) return opening(s);
      try {
        await getPlan(old);
        return old;
      } catch {
        return opening(s);
      }
    });
  }, [go]);
  useEffect(open, [open]);

  if (!sample || !desk || !a) {
    return (
      <main className="wait">
        <h1>Agent review hours desk</h1>
        {wrong ? <><p className="bad">{wrong}</p><button className="main" onClick={open}>Try again</button></> : <p className="lead">Planning the week...</p>}
      </main>
    );
  }

  const to = (id: string) => setTimeout(() => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" }), 60);
  const step = nextStep(desk, a, sample);
  const kinds = { person: 0, agent: 0, wait: 0 };
  for (const d of a.decisions) kinds[d.kind]++;
  const stuck = a.decisions.filter((d) => d.kind === "wait" && d.blocks);
  const extra = a.missing && Object.entries(a.missing).map(([n, h]) => `${count(h, "more hour")} from ${n}`);
  const ready = canFreeze(a);
  const [full, quick] = [a.catch.full, a.catch.quick];
  const reset = () => {
    setDraft(null);
    setShowUpdate(false);
    location.hash = "#week";
    void go("reset", async () => opening(sample));
    window.scrollTo(0, 0);
  };
  const test = () => go("test", async () => {
    const run = await runTest();
    return { ...desk, run, tables: { ...desk.tables, tests: withRun(desk.tables.tests, desk.version, run) } };
  });
  const change = (part: Partial<Desk>) => void go("plan", async () => ({ ...desk, ...part }));

  return (
    <>
      <header className="top">
        <a className="mark" href="#week">Agent review hours desk</a>
        <nav>
          <a href="#week" aria-current={route === "week" ? "page" : undefined}>This week</a>
          <a href="#data" aria-current={route === "data" ? "page" : undefined}>Your data</a>
          <button className="plain" onClick={reset}>Reset sample data</button>
        </nav>
      </header>
      {route === "data" ? (
        <DataPage draft={draft ?? desk} current={desk} sample={sample} onDraft={setDraft} onUse={(d, answer) => {
          turn.current++;
          setBusy("");
          setDraft(null);
          setShowUpdate(false);
          show(d, answer);
          location.hash = "#week";
        }} />
      ) : (
        <main aria-busy={busy !== ""}>
          <section className="brief">
            <p className="who">
              <b>For the person who runs the release call: which of the changes that agents wrote and reviewed must a person still look at this week?</b>{" "}
              {desk.own ? "Your data" : "Sample data from an invented audio plug-in team"}, {sayDate(desk.today)}.
            </p>
            <h1>
              {kinds.person} of {count(a.decisions.length, "change")} get a full human review. {kinds.agent} can go out on the agent's word.
              {kinds.wait > 0 && <span className={stuck.length ? "bad" : undefined}> {kinds.wait} {kinds.wait === 1 ? "waits" : "wait"}.</span>}
            </h1>
            {stuck.length > 0 && (
              <p className="alarm">
                <b>{start(listed(a.held))} cannot freeze:</b> {listed(stuck.map((d) => `${d.id} ${d.title}`))} {stuck.length === 1 ? "has" : "have"} no reviewer with time.{" "}
                {extra ? <>{listed(extra)} would clear {stuck.length === 1 ? "it" : "them"}.</> : a.searched ? "More hours cannot fix this. Move the change or find a second reviewer." : "The search for the missing hours took too long."}
              </p>
            )}
            {ready && <p className="state"><b>{ready.title}</b> {ready.text}</p>}
            <p className="lead">
              Full reviews of everything take {hours(a.need_hours)}. Your reviewers have {hours(a.have_hours)}.
              {full[1] > 0 && quick[1] > 0 && <> {hurried(a.catch)} less than half the planned time, people found <b>{quick[0]} of {quick[1]}</b> defects the agent had let pass. With more, <b>{full[0]} of {full[1]}</b>.</>}
            </p>
            {!desk.own && desk.version === sample.next_version && (
              <p className="state">
                {desk.run
                  ? <><b>Agent version {desk.version} is tested.</b> {desk.run.by === "rules" && "This app's fixed rules stood in for the agent. "}Its word is enough again in {listed(a.areas.filter((r) => r.word).map((r) => r.name)) || "no area"}.</>
                  : <><b>Agent version {desk.version} is new.</b> What version {sample.version} proved does not count for it, so most changes need a person until it is tested.</>}
              </p>
            )}
            <div className="actions">
              {step === "switch" && <><button className="main" disabled={busy !== ""} onClick={() => change({ version: sample.next_version })}>{switchLabel(sample.next_version)}</button>
                <span className="hint">The agent gets a new model this week. See what its word is worth then.</span></>}
              {step === "test" && <><button className="main" disabled={busy !== ""} onClick={async () => { if (await test()) to("test"); }}>{busy === "test" ? "Reviewing 56 changes..." : "Run the known-bug test"}</button>
                <span className="hint">The agent reviews 42 changes with a planted bug and 14 clean ones, now.</span></>}
              {step === "hours" && <><button className="main" disabled={busy !== ""} onClick={() => change({ hours: { ...desk.hours, ...addHours(a) } })}>{hoursLabel(a.missing!)}</button>
                <span className="hint">{a.fewest ? "The fewest hours that let" : "Enough hours to let"} {listed(a.held)} freeze.</span></>}
              <button className={step === "update" ? "main" : undefined} onClick={() => { setShowUpdate(true); to("update"); }}>Write the update</button>
              {desk.run && <a href="#test" onClick={(e) => { e.preventDefault(); to("test"); }}>See the test</a>}
            </div>
            <div role="status">{wrong && <p className="bad">{wrong}</p>}</div>
          </section>
          <Ways a={a} />
          <Trust a={a} limit={desk.limit} version={desk.version} busy={busy !== ""} onLimit={(limit) => change({ limit })} />
          {desk.run && <TestPanel run={desk.run} />}
          <Board a={a} />
          <People a={a} busy={busy !== ""} onHours={(name, h) => change({ hours: { ...desk.hours, [name]: h } })} />
          {showUpdate && <Update text={a.update} />}
          <footer>
            <h2>How the hours are shared out</h2>
            <p>
              A change may leave without a person when the expected repair is within your limit, the agent raised no flag and the area is not marked
              "always a person". The rest need somebody who knows the area. First the plan holds back as few release blockers as it can, then as few
              changes as it can. Then it loses the fewest days, counting repair and review time together. Hours stay unused when a review would
              cost more than it saves.
            </p>
          </footer>
        </main>
      )}
    </>
  );
}
