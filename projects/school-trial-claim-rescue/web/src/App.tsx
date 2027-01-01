import { useMemo, useRef, useState } from "react";
import { bestPlan, CLAIM_NAME, many, money, planLines, STATUS_NAME, type Advice } from "./advise";
import { AttritionChart } from "./Chart";
import { parseTrial, toCsv } from "./csv";
import { CHATBOT_SCHOOL, DEFAULTS, evaluate, LOW_USE, MAX_GAP, NO_REPAIR, openings, pct, sd, type Plan, type Result, type Settings, type Status, type Student } from "./engine";
import { noteFor, noteText, PROMISE, type NoteFacts } from "./note";
import { sampleTrial } from "./sample";

const SAMPLE = sampleTrial();
const ICON: Record<Status, string> = { stands: "✓", limits: "!", lost: "✕" };
const RATING = {
  full: ["✓", "Without reservations", "Few enough schools and students are lost, so chance still decides who is compared."],
  limited: ["!", "With reservations at best", ""],
  fails: ["✕", "Does not meet standards", `The groups start more than ${MAX_GAP} SD apart and chance no longer explains it.`],
} as const;

type Field = { key: keyof Settings; label: string; low: number; high: number; step: number };
const FIELDS: [string, Field[]][] = [
  ["What the proposal assumed", [
    { key: "plannedEffect", label: "Expected effect (SD)", low: 0.01, high: 2, step: 0.01 },
    { key: "plannedContrast", label: "Planned gap in AI use between groups (0 to 1)", low: 0.05, high: 1, step: 0.05 },
    { key: "r2School", label: "School score variance explained by fall scores", low: 0, high: 0.95, step: 0.05 },
    { key: "r2Student", label: "Student score variance explained by fall scores", low: 0, high: 0.95, step: 0.05 },
    { key: "r2SchoolRecords", label: "School variance explained with state scores added", low: 0, high: 0.95, step: 0.05 },
    { key: "r2StudentRecords", label: "Student variance explained with state scores added", low: 0, high: 0.95, step: 0.05 },
  ]],
  ["How the tool is used", [
    { key: "useBar", label: "Minutes a week that count as real use", low: 0, high: 600, step: 5 },
    { key: "chatbotStrength", label: "How much another chatbot is worth next to the tool (0 to 1)", low: 0, high: 1, step: 0.1 },
    { key: "coachReach", label: "Share of non-users that coaching wins over", low: 0, high: 1, step: 0.1 },
    { key: "updateWeek", label: "Week of the vendor update", low: 1, high: 60, step: 1 },
    { key: "nowWeek", label: "Week now", low: 2, high: 60, step: 1 },
    { key: "testWeek", label: "Week of the spring test", low: 2, high: 60, step: 1 },
  ]],
  ["What repairs cost ($)", [
    { key: "costWinBack", label: "Testing in one school that left", low: 0, high: 1e6, step: 500 },
    { key: "costRecords", label: "State scores from one district", low: 0, high: 1e6, step: 500 },
    { key: "costCoach", label: "Coaching in one school", low: 0, high: 1e6, step: 500 },
    { key: "costHold", label: "Vendor fee to hold the named version", low: 0, high: 1e6, step: 500 },
    { key: "costSplit", label: "Vendor fee to run two versions", low: 0, high: 1e6, step: 500 },
  ]],
];

/** Keeps what was typed until it is a number in range, so a half-typed value never reaches the results. */
function Num({ f, value, onChange }: { f: Field; value: number; onChange: (v: number) => void }) {
  const [text, setText] = useState<string | null>(null);
  const shown = text ?? String(value);
  const v = Number(shown), whole = f.step >= 1;
  const bad = shown.trim() === "" || !Number.isFinite(v) || v < f.low || v > f.high || (whole && !Number.isInteger(v));
  return (
    <label className="num">
      <span>{f.label}</span>
      <input inputMode="decimal" value={shown} aria-invalid={bad}
        onChange={(e) => {
          const n = Number(e.target.value);
          setText(e.target.value);
          if (e.target.value.trim() !== "" && Number.isFinite(n) && n >= f.low && n <= f.high && (!whole || Number.isInteger(n))) onChange(n);
        }}
        onBlur={() => setText(null)} />
      {bad && <small className="error">{whole ? "A whole number" : "A number"} from {f.low} to {f.high.toLocaleString("en-US")}. Still using {value}.</small>}
    </label>
  );
}

const Chip = ({ s }: { s: Status }) => <span className={`chip ${s}`}><b aria-hidden>{ICON[s]}</b> {STATUS_NAME[s]}</span>;

function Stepper({ label, value, max, onChange }: { label: string; value: number; max: number; onChange: (v: number) => void }) {
  return (
    <div className="stepper">
      <span>{label}</span>
      <span className="steps">
        <button aria-label={`Fewer: ${label}`} disabled={value <= 0} onClick={() => onChange(value - 1)}>−</button>
        <output>{value} of {max}</output>
        <button aria-label={`More: ${label}`} disabled={value >= max} onClick={() => onChange(value + 1)}>+</button>
      </span>
    </div>
  );
}

function Choice<T extends string>({ name, value, options, onChange }: { name: string; value: T; options: [T, string, string][]; onChange: (v: T) => void }) {
  return (
    <>
      {options.map(([v, label, price]) => (
        <label className="choice" key={v}>
          <input type="radio" name={name} checked={value === v} onChange={() => onChange(v)} />
          <span>{label}</span><span className="price">{price}</span>
        </label>
      ))}
    </>
  );
}

function saved(): { settings: Settings; plan: Plan } {
  try {
    const d = JSON.parse(sessionStorage.getItem("trial") ?? "{}");
    return { settings: { ...DEFAULTS, ...d.settings }, plan: { ...NO_REPAIR, ...d.plan } };
  } catch {
    return { settings: DEFAULTS, plan: NO_REPAIR };
  }
}

export function App() {
  const [rows, setRows] = useState<Student[]>(SAMPLE);
  const [fileName, setFileName] = useState("");
  const [fileErrors, setFileErrors] = useState<string[]>([]);
  const [{ settings, plan }, setState] = useState(saved);
  const [advice, setAdvice] = useState<Advice | null>(null);
  const [note, setNote] = useState<{ facts: NoteFacts; source: string; reason: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState("");
  const [assume, setAssume] = useState(false);
  const turn = useRef(0);
  const noteBox = useRef<HTMLElement>(null);
  const claimsBox = useRef<HTMLElement>(null);

  const open = useMemo(() => openings(rows, settings), [rows, settings]);
  const now = useMemo(() => evaluate(rows, settings, NO_REPAIR), [rows, settings]);
  const result = useMemo(() => evaluate(rows, settings, plan), [rows, settings, plan]);
  const lines = useMemo(() => planLines(plan, result, rows, settings), [plan, result, rows, settings]);
  const repaired = lines.length > 0;
  const over = result.cost - settings.budget;

  function change(next: { settings?: Partial<Settings>; plan?: Partial<Plan> }, keepAdvice: Advice | null = null) {
    const s = { settings: { ...settings, ...next.settings }, plan: { ...plan, ...next.plan } };
    setState(s);
    setAdvice(keepAdvice);
    setNote(null);
    setBusy(false);
    turn.current++;
    if (rows === SAMPLE) try { sessionStorage.setItem("trial", JSON.stringify(s)); } catch { /* storage may be off; the page works without it */ }
  }
  const set = (p: Partial<Plan>) => change({ plan: p });
  const show = (box: typeof claimsBox) => requestAnimationFrame(() => box.current?.scrollIntoView({ block: "start" }));

  function load(next: Student[], name: string) {
    setRows(next);
    setFileName(name);
    setFileErrors([]);
    setState({ settings: name ? settings : DEFAULTS, plan: NO_REPAIR });
    setAdvice(null);
    setNote(null);
    setBusy(false);
    turn.current++;
    if (!name) try { sessionStorage.removeItem("trial"); } catch { /* as above */ }
  }

  async function read(file: File | undefined) {
    if (!file) return;
    if (file.size > 10_000_000) return setFileErrors(["The file is over 10 MB."]);
    const r = parseTrial(await file.text());
    if (r.errors.length) setFileErrors(r.errors);
    else {
      load(r.rows, file.name);
      show(claimsBox);
    }
  }

  function download() {
    const url = URL.createObjectURL(new Blob([toCsv(SAMPLE)], { type: "text/csv" }));
    Object.assign(document.createElement("a"), { href: url, download: "invented-trial.csv" }).click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  async function writeNote() {
    const mine = ++turn.current, facts = noteFor(now, result, lines, settings);
    setBusy(true);
    setCopied("");
    let out = { facts, source: "rules", reason: "The server did not answer." };
    try {
      const r = await fetch("/api/note", {
        method: "POST", headers: { "content-type": "application/json" }, signal: AbortSignal.timeout(30000),
        body: JSON.stringify({ opening: facts.opening, plan: facts.plan, claims: facts.claims.map(({ id, status, text }) => ({ id, status, text })) }),
      });
      if (r.ok) {
        const d = await r.json();
        out = { source: d.source, reason: d.reason, facts: { ...d.note, claims: d.note.claims.map((c: { id: string }, i: number) => ({ ...c, name: facts.claims[i].name })) } };
      }
    } catch { /* the plain note is shown */ }
    if (mine !== turn.current) return;
    setNote(out);
    setBusy(false);
    show(noteBox);
  }

  async function copy() {
    try {
      await navigator.clipboard.writeText(noteText(note!.facts));
      setCopied("Copied.");
    } catch {
      setCopied("The browser blocked copying. Select the text instead.");
    }
  }

  const weeksWrong = !(settings.updateWeek < settings.nowWeek && settings.nowWeek <= settings.testWeek);
  const a = now.schools;
  const ratingWhy = (r: Result) =>
    r.rating !== "limited" ? RATING[r.rating][2] :
    r.assignmentBroken ? "You chose schools by what they did after assignment. However the loss count looks, chance no longer decides who is compared." :
    `${r.schools.low ? "Students" : "Schools"} left unevenly, but fall scores are ${sd(Math.abs(r.baselineGap))} apart, inside the ${MAX_GAP} limit.`;

  return (
    <>
      <header>
        <div className="wrap">
          <p className="eyebrow">For the lead researcher of a school trial of an AI tool</p>
          <h1>Your trial drifted. Which promises can it still keep?</h1>
          <p className="lede">Schools leave, the vendor changes the tool mid-year, comparison students find a chatbot. See what the trial can still tell the funder, and which repairs are worth the money.</p>
          <div className="actions">
            <button className="primary" onClick={() => { const b = bestPlan(rows, settings); change({ plan: b.plan }, b); show(claimsBox); }} disabled={weeksWrong}>Find the best repairs for {money(settings.budget)}</button>
            <button onClick={() => { change({ plan: { ...NO_REPAIR, lowUse: open.lowUse.length ? "drop" : "leave", chatbotSchools: open.chatbot.length ? "drop" : "keep" } }); show(claimsBox); }}
              disabled={weeksWrong || !(open.lowUse.length + open.chatbot.length)}>Try the tempting fix: drop the weak schools</button>
            <button className="quiet" onClick={() => load(SAMPLE, "")}>Reset sample data</button>
          </div>
          <p className="source">{fileName ? `Your file ${fileName}. It stays in this browser.` : "Invented sample: an AI math tutor in grade 7, 44 schools, half assigned to it by chance."} Week {settings.nowWeek} of {settings.testWeek}. No spring results are used or needed.</p>
        </div>
      </header>

      <main className="wrap">
        {weeksWrong && <p className="banner" role="alert">The weeks are out of order. The update must come before the week now, and the spring test after it. Correct them under Assumptions and costs.</p>}

        <section aria-labelledby="h-since">
          <h2 id="h-since">Since schools were assigned</h2>
          <ul className="events">
            <li><b>{a.lostTool} of {a.tool}</b> tool schools left, against {a.lostComparison} of {a.comparison} comparison schools</li>
            <li><b>Week {settings.updateWeek}</b> the vendor replaced the version. By spring, {pct(now.namedShare)} of use will be on the one you named</li>
            <li><b>{pct(now.use)}</b> of tool students use it {settings.useBar} minutes a week. {many(open.lowUse.length, "school")} hardly {open.lowUse.length === 1 ? "uses" : "use"} it</li>
            <li><b>{pct(now.chatbotShare)}</b> of comparison students use another chatbot weekly. {many(open.chatbot.length, "school")} {open.chatbot.length === 1 ? "has" : "have"} {pct(CHATBOT_SCHOOL)} or more</li>
          </ul>
        </section>

        <div className="cols">
          <div>
            <section ref={claimsBox} aria-labelledby="h-claims">
              <h2 id="h-claims">What you promised the funder</h2>
              <div className="claims" aria-live="polite">
                {result.claims.map((c, i) => (
                  <details key={c.id} className={`claim ${c.status}`}>
                    <summary>
                      <span className="promise"><small>{CLAIM_NAME[c.id]}</small>{PROMISE[c.id]}</span>
                      <span className="states">
                        {repaired && <span className="was"><small>Today</small><Chip s={now.claims[i].status} /></span>}
                        <span><small>{repaired ? "With your repairs" : "Today"}</small><Chip s={c.status} /></span>
                      </span>
                      <span className="say"><b>What to say now:</b> {c.say}</span>
                      <span className="more">Why</span>
                    </summary>
                    <p>{c.why}</p>
                  </details>
                ))}
              </div>
            </section>

        {advice && (
          <section className="card advice" aria-labelledby="h-advice">
            <h2 id="h-advice">Why these repairs</h2>
            <p>{advice.tried} plans compared. The main result counts first, then all four claims, then the evidence rating. Price breaks a tie.</p>
            {advice.items.length ? <ul>{advice.items.map((i) => <li key={i.key}><b>{i.label}, {money(i.cost)}.</b> {i.loss}</li>)}</ul> : <p><b>No repair within {money(settings.budget)} changes a claim.</b></p>}
            <p>{advice.next ? <><b>{money(advice.next.extra)} more would change this:</b> {advice.next.gain}.</> : <b>More money would not raise another claim.</b>} Leaving schools out is not among the plans, because it picks schools by what they did after assignment.</p>
          </section>
        )}

            <section aria-labelledby="h-evidence">
              <h2 id="h-evidence">Why: the two tests behind each claim</h2>
              <div className="tests">
                <div className="card">
                  <h3>1. Would an evidence review still accept it?</h3>
                  <p className={`rating ${result.rating}`}><b aria-hidden>{RATING[result.rating][0]}</b> {RATING[result.rating][1]}</p>
                  <p>{ratingWhy(result)}</p>
                  <AttritionChart now={now.schools} plan={repaired ? result.schools : null} boundary={settings.boundary} broken={result.assignmentBroken} />
                  <Table now={now} result={result} repaired={repaired} rows={[
                    ["Schools lost, both groups", (r) => `${r.schools.overall.toFixed(1)}%`],
                    ["Points apart, schools", (r) => `${r.schools.differential.toFixed(1)} (${r.schools.allowed === null ? "none" : r.schools.allowed.toFixed(1)} allowed)`],
                    ["Points apart, students", (r) => `${r.students.differential.toFixed(1)} (${r.students.allowed === null ? "none" : r.students.allowed.toFixed(1)} allowed)`],
                    ["Fall scores, tool minus comparison", (r) => sd(r.baselineGap)],
                  ]} />
                  {result.rating === "full" && <p className="hint">Room left before the rating falls: {result.room.tool === 0 ? "none for tool schools" : `${many(result.room.tool, "tool school")}`}, {result.room.comparison === 0 ? "none for comparison schools" : many(result.room.comparison, "comparison school")}.</p>}
                </div>
                <div className="card">
                  <h3>2. Could the trial still find the effect?</h3>
                  <Bars items={[["As proposed", now.planned.power], ["Today", now.power], ...(repaired ? [["With your repairs", result.power] as [string, number]] : [])]} />
                  <p>The chance of a significant result if the tool does what the proposal expected. The mark is at 80%.</p>
                  <Table now={now} result={result} repaired={repaired} rows={[
                    ["Schools and students analysed", (r) => `${r.analysed.schools} and ${r.analysed.students.toLocaleString("en-US")}`],
                    ["Gap in AI use between groups", (r) => r.contrast.toFixed(2)],
                    ["Effect to expect", (r) => `${r.expectedEffect.toFixed(3)} SD`],
                    ["Smallest effect it can find", (r) => (r.detectable === null ? "too few schools" : `${r.detectable.toFixed(3)} SD`)],
                    ["Chance for English learners", (r) => pct(r.learners.power)],
                  ]} />
                  <p className="hint">Gap in AI use = tool students who use it, minus comparison chatbot users at {settings.chatbotStrength} each. Planned: {settings.plannedContrast}. Share of score variance between schools, from your fall scores: {now.icc.toFixed(2)}.</p>
                </div>
              </div>
            </section>
          </div>

          <aside aria-labelledby="h-repairs">
            <section className="card repairs">
              <h2 id="h-repairs">Repairs</h2>
              <Num f={{ key: "budget", label: "Money left for repairs ($)", low: 0, high: 1e7, step: 1 }} value={settings.budget} onChange={(budget) => change({ settings: { budget } })} />
              <p className={`spent ${over > 0 ? "over" : ""}`} role="status"><b>{money(result.cost)}</b> of {money(settings.budget)} spent{over > 0 ? `. ${money(over)} too much` : ""}</p>
              <meter min={0} max={Math.max(1, settings.budget, result.cost)} value={result.cost} aria-label="Spent" />
              <p className="brief"><Chip s={result.claims[0].status} /> main result, {pct(result.power)} chance to find it</p>

              <fieldset><legend>Schools that left <span className="price">{money(settings.costWinBack)} each</span></legend>
                {open.leftTool + open.leftComparison === 0 && <p className="hint">No school that left can be tested.</p>}
                {open.leftTool > 0 && <Stepper label="Test students in tool schools" value={Math.min(plan.winBackTool, open.leftTool)} max={open.leftTool} onChange={(v) => set({ winBackTool: v })} />}
                {open.leftComparison > 0 && <Stepper label="Test students in comparison schools" value={Math.min(plan.winBackComparison, open.leftComparison)} max={open.leftComparison} onChange={(v) => set({ winBackComparison: v })} />}
                {open.gone > 0 && <p className="hint">{many(open.gone, "more school")} ended {open.gone === 1 ? "its" : "their"} data agreement and cannot be tested.</p>}
              </fieldset>
              {open.lowUse.length > 0 && <fieldset><legend>{many(open.lowUse.length, "tool school")} with under {pct(LOW_USE)} real use</legend>
                <Choice name="low" value={plan.lowUse} onChange={(lowUse) => set({ lowUse })} options={[["leave", "Leave as they are", "$0"], ["coach", "Coach their teachers", money(open.lowUse.length * settings.costCoach)], ["drop", "Leave them out of the analysis", "$0"]]} />
              </fieldset>}
              {open.chatbot.length > 0 && <fieldset><legend>{many(open.chatbot.length, "comparison school")} with {pct(CHATBOT_SCHOOL)} or more on chatbots</legend>
                <Choice name="chatbot" value={plan.chatbotSchools} onChange={(chatbotSchools) => set({ chatbotSchools })} options={[["keep", "Keep them and report it", "$0"], ["drop", "Leave them out of the analysis", "$0"]]} />
              </fieldset>}
              <fieldset><legend>Sharper scores</legend>
                <label className="choice"><input type="checkbox" checked={plan.records} onChange={(e) => set({ records: e.target.checked })} /><span>Get earlier state test scores from {many(open.districts, "district")}</span><span className="price">{money(open.districts * settings.costRecords)}</span></label>
              </fieldset>
              <fieldset><legend>Tool version until spring</legend>
                <Choice name="version" value={plan.version} onChange={(version) => set({ version })} options={[["run", "Let vendor updates run", "$0"], ["hold", "Hold tool schools on the named version", money(settings.costHold)], ["split", "Split tool schools at random between versions", money(settings.costSplit)]]} />
                {result.split && <p className="hint">This split can only show a difference between versions of {result.split.detectable === null ? "no size: too few schools" : `${result.split.detectable.toFixed(2)} SD or more`}. The whole tool is expected to give {result.expectedEffect.toFixed(2)}. Named version: {result.split.named.join(", ")}. Updated: {result.split.updated.join(", ")}.</p>}
              </fieldset>
              <button className="quiet" disabled={!repaired} onClick={() => set(NO_REPAIR)}>Clear repairs</button>
            </section>
          </aside>
        </div>

        <section ref={noteBox} className="card note" aria-labelledby="h-note">
          <h2 id="h-note">Note to the funder</h2>
          <button className="primary" onClick={writeNote} disabled={busy || weeksWrong}>{busy ? "Writing…" : "Write the note"}</button>
          {note ? (
            <>
              <p className="badge">{note.source === "model" ? "Worded by a language model." : "Written by fixed rules, no model."} {note.reason}</p>
              <div className="letter">{noteText(note.facts).split("\n\n").map((p, i) => <p key={i}>{p}</p>)}</div>
              <button onClick={copy}>Copy the note</button> <span role="status">{copied}</span>
            </>
          ) : <p className="hint">It states each claim as it stands now, and the repairs you chose. Its sentences go to this site's server, and to a language model if one is connected. Student rows stay in this browser, and the funder gets nothing from here.</p>}
        </section>

        <section className="card" aria-labelledby="h-file">
          <h2 id="h-file">Use your own trial</h2>
          <p>One row per student as assigned. The file is read in this browser and never uploaded.</p>
          <div className="actions">
            <label className="button">Open a CSV file<input type="file" accept=".csv,text/csv" onChange={(e) => { read(e.target.files?.[0]); e.target.value = ""; }} /></label>
            <button onClick={download}>Download the sample file</button>
          </div>
          {fileErrors.length > 0 && <div className="error" role="alert"><b>The file was not loaded. The trial on screen is unchanged.</b><ul>{fileErrors.map((e) => <li key={e}>{e}</li>)}</ul></div>}
        </section>

        <details className="card assume" open={assume || weeksWrong} onToggle={(e) => setAssume(e.currentTarget.open)}>
          <summary>Assumptions and costs</summary>
          <fieldset><legend>Which loss boundary applies</legend>
            <Choice name="boundary" value={settings.boundary} onChange={(boundary) => change({ settings: { boundary } })} options={[["cautious", "Cautious: schools may have left because of the tool", ""], ["optimistic", "Optimistic: schools left for other reasons", ""]]} />
          </fieldset>
          {FIELDS.map(([title, fields]) => <fieldset key={title}><legend>{title}</legend><div className="grid">{fields.map((f) => <Num key={f.key} f={f} value={settings[f.key] as number} onChange={(v) => change({ settings: { [f.key]: v } })} />)}</div></fieldset>)}
          <ul className="fine">
            <li>Loss boundaries and the {MAX_GAP} SD limit follow the What Works Clearinghouse standards. This is a working estimate, not a review. On the optimistic boundary the current handbook is more lenient in some cases than this page.</li>
            <li>Use and chatbot habits so far are assumed to last until the spring test. Both versions are assumed to work equally well.</li>
            <li>A repair is assumed to succeed: the school agrees, the district sends its records, the vendor holds the version.</li>
            <li>A claim stands from 80% power and is kept with limits from 50%. The version claim uses 90% and 60% of minutes, the comparison claim 5% and 50% of students. These bars are this page's own.</li>
          </ul>
        </details>
      </main>
    </>
  );
}

function Table({ now, result, repaired, rows }: { now: Result; result: Result; repaired: boolean; rows: [string, (r: Result) => string][] }) {
  return (
    <div className="scroll">
      <table>
        <thead><tr><th /><th>Today</th>{repaired && <th>With repairs</th>}</tr></thead>
        <tbody>{rows.map(([label, f]) => <tr key={label}><th scope="row">{label}</th><td>{f(now)}</td>{repaired && <td><b>{f(result)}</b></td>}</tr>)}</tbody>
      </table>
    </div>
  );
}

function Bars({ items }: { items: [string, number][] }) {
  return (
    <div className="bars">
      {items.map(([label, v]) => (
        <div key={label} className="bar" title={`${label}: ${(100 * v).toFixed(1)}%`}>
          <span>{label}</span>
          <span className="track"><span className={label === "With your repairs" ? "fill plan" : "fill"} style={{ width: `${100 * v}%` }} /><i /></span>
          <b>{pct(v)}</b>
        </div>
      ))}
    </div>
  );
}
