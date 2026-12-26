import { useEffect, useRef, useState } from "react";
import { CallError, call } from "./api";
import LetterCard from "./LetterCard";
import { NAMES, ROUTES, VERDICT, afterTeaching, entry, mergeLetters, missedPractice, money, nextStep, openHeldBack, outcome } from "./flow";
import type { Entry, Inputs, Letter, Reading, Result, Route, Sheet, Tally } from "./types";

interface Work { sheet: Sheet; letters: Letter[]; inputs: Inputs; reading: Reading; stale: boolean; log: Entry[] }
interface Sample { sheet: Sheet; letters: Letter[]; inputs: Inputs; model: boolean }

const KEY = "letter-gate-1";
const FIELDS: [string, string, number, number][] = [
  ["volume", "Letters a month", 1, 1_000_000], ["share_error", "Notices of error, % of mail", 0, 100],
  ["share_info", "Information requests, % of mail", 0, 100], ["share_hardship", "Hardship letters, % of mail", 0, 100],
  ["read_min", "Minutes to sort one by hand", 0, 240], ["confirm_min", "Minutes for a desk to confirm the type", 0, 240],
  ["reroute_min", "Extra minutes when it lands on the wrong desk", 0, 240], ["rate", "Cost of an hour, $", 0, 1000],
  ["miss_cost", "Cost of one missed clock, $", 0, 1_000_000], ["running", "Monthly cost to run the AI, $", 0, 1_000_000],
  ["sample_pct", "Spot check of ordinary mail, %", 0, 100], ["tolerance_pct", "Miss rate you accept, %", 1, 50],
];
const MODES = {
  shadow: ["Shadow run", "AI sorts, a person still reads everything"],
  sampling: ["Spot checks", "A person reads a share of the ordinary mail"],
  hands_off: ["Hands off", "Nobody reads the ordinary mail"],
};

function stored(): Work | null {
  try {
    const w = JSON.parse(localStorage.getItem(KEY) ?? "null") as Work | null;
    return w?.sheet && w.letters?.length && w.reading?.answers && w.inputs && w.log ? w : null;
  } catch { return null; }
}

function Score({ title, note, t }: { title: string; note: string; t: Tally }) {
  return (
    <div className="score">
      <h3>{title}</h3>
      <p className={`big ${t.missed ? "bad" : ""}`}>{t.missed} <span>of {t.clock} clock letters missed</span></p>
      <p className="small">{note}</p>
      <p className="small">{t.n} letters: {t.right} right, {t.person} to a person, {t.wrong_desk} wrong desk, {t.false_alarm} false alarm</p>
    </div>
  );
}

export default function App() {
  const [work, setWork] = useState<Work | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [open, setOpen] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [inputError, setInputError] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState("");
  const [cue, setCue] = useState<Record<string, string>>({});
  const [pasted, setPasted] = useState("");
  const [own, setOwn] = useState("");
  const [ownError, setOwnError] = useState("");
  const [readerError, setReaderError] = useState("");
  const [readerNote, setReaderNote] = useState("");
  const locked = useRef(false);
  const turn = useRef(0);

  const show = (w: Work, r: Result) => {
    setWork(w); setResult(r);
    try { localStorage.setItem(KEY, JSON.stringify(w)); } catch { /* private mode: the page still works */ }
  };

  /** Runs one change at a time, so a double click cannot apply it twice. */
  async function act(label: string, job: () => Promise<unknown>, fail = setError) {
    if (locked.current) return;
    locked.current = true; turn.current++; setBusy(label); setError(""); setOwnError(""); setReaderError(""); setNote(""); setReaderNote("");
    try { await job(); } catch (e) { fail((e as Error).message); } finally { locked.current = false; setBusy(""); }
  }

  /** The numbers as typed, also those the table has not caught up with yet. */
  function typed(inputs: Inputs): Inputs {
    const out = { ...inputs };
    for (const [k, v] of Object.entries(draft)) {
      const [, label, min, max] = FIELDS.find((f) => f[0] === k)!;
      const n = v.trim() === "" ? NaN : Number(v);
      if (!(n >= min && n <= max) || (k === "volume" && !Number.isInteger(n)))
        throw new Error(`${label}: enter a ${k === "volume" ? "whole " : ""}number from ${min} to ${max.toLocaleString("en-US")}.`);
      out[k] = n;
    }
    return out;
  }

  const score = (w: Work) => call<Result>("judge", { letters: w.letters, answers: w.reading.answers, inputs: w.inputs });

  async function change(what: string, next: Partial<Work>, reader: "rules" | "model" | "paste" | "keep" = "rules") {
    const w = { ...work!, ...next };
    if (reader !== "keep") {
      w.reading = await call<Reading>("read", { sheet: w.sheet, letters: w.letters, reader, pasted: reader === "paste" ? pasted : "" });
      w.stale = false;
    }
    const r = await score(w);
    const by = reader === "model" && w.reading.by === "rules" ? `${what}, phrase rules answered` : what;
    w.log = [...w.log, entry(by, r)].slice(-20);
    show(w, r);
    return w;
  }

  /** A changed sheet is read again at once by the phrase rules. Model or pasted answers stay, marked as old. */
  const newSheet = (what: string, sheet: Sheet) =>
    work!.reading.by === "rules" ? change(what, { sheet }) : change(what, { sheet, stale: true }, "keep");

  async function fresh() {
    const s = await call<Sample>("sample");
    const reading = await call<Reading>("read", { sheet: s.sheet, letters: s.letters, reader: "rules" });
    const w: Work = { sheet: s.sheet, letters: s.letters, inputs: s.inputs, reading, stale: false, log: [] };
    const r = await score(w);
    w.log = [entry("First draft of the sheet", r)];
    setDraft({}); setInputError(""); setOwn(""); setPasted(""); setOwnError(""); setReaderError(""); setOpen(null); setCue({});
    show(w, r);
  }

  useEffect(() => {
    act("Loading", async () => {
      const w = stored();
      if (w) {
        try { show(w, await score(w)); return; } catch (e) {
          if (!(e instanceof CallError && e.refused)) throw e;
          localStorage.removeItem(KEY);
        }
      }
      await fresh();
    });
  }, []);

  useEffect(() => {
    if (!work || busy || !Object.keys(draft).length) return;
    const t = setTimeout(async () => {
      const mine = ++turn.current;
      try {
        const w = { ...work, inputs: typed(work.inputs) };
        const r = await score(w);
        if (mine !== turn.current) return;
        setInputError(""); setDraft({}); show(w, r);
      } catch (e) { if (mine === turn.current) setInputError((e as Error).message); }
    }, 350);
    return () => clearTimeout(t);
  }, [draft, work, busy]);

  if (!work || !result) {
    return <main><h1>May the AI sort borrower mail yet?</h1>
      {error ? <p className="alarm">{error} <button onClick={() => location.reload()}>Try again</button></p> : <p>Reading the letters…</p>}</main>;
  }

  const { sheet, letters, reading } = work;
  const by = new Map(reading.answers.map((a) => [a.id, a]));
  const missed = missedPractice(letters, reading.answers);
  const practice = letters.filter((x) => x.set === "practice");
  const heldCount = letters.filter((x) => x.set === "held").length;
  const reserve = letters.filter((x) => x.set === "reserve").length;
  const wrong = practice.filter((x) => by.get(x.id) && by.get(x.id)!.route !== x.truth);
  const order = [...missed, ...wrong.filter((x) => !missed.includes(x)), ...practice.filter((x) => !wrong.includes(x))];
  const step = nextStep(result, sheet, letters, work.stale);
  const current = open ? letters.find((x) => x.id === open && x.set === "practice") : undefined;
  const later = current ? [...missed, ...wrong.filter((x) => !missed.includes(x))].filter((x) => x.id !== current.id) : [];
  const jump = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: "smooth" });

  const toTop = () => window.scrollTo({ top: 0, behavior: "smooth" });

  const teachAll = () => act("teach", async () => {
    const t = await call<{ sheet: Sheet; changes: string[] }>("teach", { sheet, letters, answers: reading.answers });
    if (!t.changes.length) {
      setNote("No new wording to take. Open each missed letter and enter the words that show what it is.");
      return;
    }
    await newSheet(`Taught ${missed.length} missed ${missed.length === 1 ? "letter" : "letters"}`, t.sheet);
    setNote(t.changes.join(". ") + ".");
  });
  const teachOne = (x: Letter, words: string) => act("teach", async () => {
    const t = await call<{ sheet: Sheet; changes: string[] }>("teach", { sheet, letters: [{ ...x, words }], answers: reading.answers });
    const s = t.sheet;
    const said = words.trim().toLowerCase().replace(/\s+/g, " ");
    if (!t.changes.length && !s.cues[x.truth].includes(said)) {
      s.cues[x.truth] = [...s.cues[x.truth], said];
      t.changes.push(`${x.id}: added "${said}" to ${NAMES[x.truth]}`);
    }
    if (!t.changes.length) { setNote(`The sheet already has these words. ${reading.by !== "rules" ? "" : afterTeaching(x, by.get(x.id))}`); setOpen(null); toTop(); return; }
    const w = await newSheet(`Taught letter ${x.id}`, s);
    setNote(t.changes.join(". ") + ". " + (w.stale ? "" : afterTeaching(x, w.reading.answers.find((a) => a.id === x.id))));
    setOpen(null);
    toTop();
  });
  const setNet = (key: "unmatched_to_person" | "two_routes_to_person", on: boolean, name: string) =>
    act("net", () => newSheet(`${name}: ${on ? "on" : "off"}`, { ...sheet, [key]: on }));
  const openHeld = () => act("open", async () => {
    await change("Opened the held-back letters", { letters: openHeldBack(letters) }, "keep");
    setNote(reserve ? `You have now seen those ${heldCount} letters, so they are practice letters. ${reserve} fresh letters are held back in their place.`
      : `You have now seen those ${heldCount} letters, so they are practice letters. No unseen letters are left. Add your own below.`);
  });
  const setCues = (route: Route, list: string[], what: string) =>
    act("sheet", () => newSheet(what, { ...sheet, cues: { ...sheet.cues, [route]: list } }));
  const readAgain = (reader: "rules" | "model" | "paste") =>
    act(reader, async () => {
      const w = await change(reader === "model" ? "Asked the model" : reader === "paste" ? "Pasted answers" : "Phrase rules read again", {}, reader);
      setNote(w.reading.notice || (reader === "paste" ? pastedNote(w)
        : reader === "model" ? `${w.reading.label} read all ${letters.length} letters.` : "The phrase rules read all the letters again."));
      toTop();
    }, setReaderError);
  const pastedNote = (w: Work) => {
    const none = w.reading.answers.filter((a) => a.note.startsWith("No answer")).length;
    return `Pasted answers are in for ${letters.length - none} of ${letters.length} letters. Each was checked against its letter.`
      + (none ? ` The other ${none} count as sent to a person, so paste answers for all letters before you trust this.` : "");
  };
  const useOwn = (add: boolean) => act("own", async () => {
    const got = await call<{ letters: Letter[]; problems: string[] }>("letters", { text: own, held_only: add });
    const next = add ? mergeLetters(letters, got.letters) : got.letters;
    const keep = reading.by === "rules" ? "rules" : "model";
    await change(`${add ? "Added" : "Loaded"} ${got.letters.length} letters`, { letters: next }, reading.by === "paste" ? "rules" : keep);
    setNote(`${got.letters.length} ${got.letters.length === 1 ? "letter is" : "letters are"} in. ${got.problems.length ? `Left out: ${got.problems.slice(0, 5).join(" ")}` : ""}`);
    toTop();
  }, setOwnError);
  const save = (name: string, text: string) => {
    const url = URL.createObjectURL(new Blob([text], { type: "text/markdown" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: name });
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  };
  const playbook = () => act("playbook", async () => {
    const p = await call<{ text: string }>("playbook", { sheet, letters, answers: reading.answers, inputs: typed(work.inputs), by: reading.label, reader: reading.by });
    save("letter-sorting-playbook.md", p.text);
    setNote("The playbook is in your downloads: the decision, the test, how to run it, and the prompt.");
  });
  const copyPrompt = () => act("prompt", async () => {
    const p = await call<{ text: string }>("prompt", { sheet, letters });
    try { await navigator.clipboard.writeText(p.text); setReaderNote("The prompt and all letters are on your clipboard."); }
    catch { save("prompt.md", p.text); setReaderNote("The browser refused the clipboard, so the prompt was saved as a file."); }
  }, setReaderError);
  const reset = () => act("reset", async () => { await fresh(); setNote("The sample letters and the first draft of the sheet are back."); });

  return (
    <main aria-busy={!!busy}>
      <header>
        <div className="row between">
          <p className="kicker">Borrower letter pilot gate</p>
          <button className="quiet" onClick={reset} disabled={!!busy}>Reset sample data</button>
        </div>
        <h1>May the AI sort borrower mail yet?</h1>
        <p className="lead">For whoever brings AI to a mortgage servicing desk. A letter that reports an error, asks for loan facts or asks
          for help with payments starts a legal clock: 5 business days to acknowledge. File it as ordinary mail and nobody starts that
          clock. This gate tests the AI's instruction sheet on letters with known answers and says how far the pilot may go.</p>
      </header>

      <section className={`verdict ${result.gate.status}`} aria-live="polite">
        <div>
          <p className="kicker">Decision</p>
          <h2>{VERDICT[result.gate.status]}</h2>
          <p>{result.gate.why}</p>
          {result.gate.status === "shadow" && result.need_days !== null &&
            <p>At your volume that is about <b>{result.need_days} working {result.need_days === 1 ? "day" : "days"}</b> of mail.</p>}
          {work.stale && <p className="alarm">The sheet changed after these answers were given. Have it read again before you trust this.</p>}
          <div className="row">
            {step === "reread" && <button className="main" disabled={!!busy} onClick={() => reading.by === "model" ? readAgain("model") : jump("readers")}>
              {busy === "model" ? "The model is reading, up to 45 seconds…" : reading.by === "model" ? "Ask the AI model again" : "Bring new answers"}</button>}
            {step === "teach" && <>
              <button className="main" onClick={() => setOpen(missed[0].id)}>Open the first missed letter</button>
              <button onClick={teachAll} disabled={!!busy}>
                {missed.length === 1 ? <>Teach the sheet from the one missed</> : <>Teach the sheet from all {missed.length} missed</>}</button>
            </>}
            {step === "net" && <button className="main" disabled={!!busy}
              onClick={() => setNet("unmatched_to_person", true, "Safety net")}>Turn on the safety net</button>}
            {step === "open_held" && <button className="main" onClick={openHeld} disabled={!!busy}>Open the held-back letters</button>}
            {step === "add_letters" && <button className="main" onClick={() => jump("own")}>Add letters nobody has seen</button>}
            <button className={step === "playbook" ? "main" : ""} onClick={playbook} disabled={!!busy || work.stale}>Download the playbook</button>
          </div>
          {step === "net" && <p className="small">The sheet knows the practice letters by heart and still misses new ones. The net sends a letter to
            a person when no wording matched.</p>}
          {step === "open_held" && <p className="small">Opening them uses them up as a test. They become practice letters,
            and {reserve} fresh ones take their place.</p>}
          {note && <p className="note" role="status">{note}</p>}
        </div>
        <div className="scores">
          <Score title="Practice letters" note="You may read these and fix the sheet with them." t={result.practice} />
          <Score title="Held-back letters" note="Closed. Only their score counts for the decision." t={result.held} />
        </div>
      </section>

      <p className="readby">Read by: <b>{reading.by === "rules" ? "phrase rules, no AI model" : reading.by === "model" ? `AI model (${reading.label})` : "another tool, answers pasted in"}</b>.
        {" "}{reading.notice || (reading.by === "rules" ? "The rules look for the wording on the sheet. The decision holds for them, not for a model." : "An answer whose quote is not in the letter goes to a person.")}
        {" "}<button className="link" onClick={() => jump("readers")}>Change who reads</button></p>

      <div className="two">
        <section>
          <h2>Practice letters</h2>
          <p className="small">Press a letter to read it. The ones that went wrong come first.</p>
          <ul className="letters">
            {order.map((x) => {
              const o = outcome(x.truth, by.get(x.id)?.route ?? "person");
              return <li key={x.id}><button onClick={() => setOpen(x.id)}>
                <span className={`tag ${o === "Right" ? "ok" : o === "Missed clock" ? "bad" : "warn"}`}>{o}</span>
                <span className="text"><b>{x.id}</b> {x.text.replace(/^Loan \d+\.\s*/, "")}</span>
              </button></li>;
            })}
          </ul>
        </section>
        <section>
          <h2>Instruction sheet</h2>
          <p className="small">These lines become the prompt for a model. The phrase rules use only the wording.</p>
          <label className="check"><input type="checkbox" checked={sheet.unmatched_to_person} disabled={!!busy}
            onChange={(e) => setNet("unmatched_to_person", e.target.checked, "Safety net")} />
            <span><b>Safety net:</b> no wording matched, send it to a person</span></label>
          <label className="check"><input type="checkbox" checked={sheet.two_routes_to_person} disabled={!!busy}
            onChange={(e) => setNet("two_routes_to_person", e.target.checked, "Two types to a person")} />
            <span><b>Two types:</b> wording for two types matched, send it to a person</span></label>
          {ROUTES.map((r) => (
            <div className="route" key={r}>
              <h3>{NAMES[r]}</h3>
              <textarea aria-label={`Definition of ${NAMES[r]}`} rows={2} maxLength={600} readOnly={!!busy} key={`${r}${sheet.definitions[r]}`} defaultValue={sheet.definitions[r]}
                onBlur={(e) => {
                  const text = e.target.value;
                  if (text !== sheet.definitions[r]) act("sheet", () => newSheet(`New definition: ${NAMES[r]}`, { ...sheet, definitions: { ...sheet.definitions, [r]: text } }));
                }} />
              <div className="chips">
                {sheet.cues[r].map((c) => <button key={c} className="chip" disabled={!!busy} aria-label={`Remove ${c}`}
                  onClick={() => setCues(r, sheet.cues[r].filter((x) => x !== c), `Removed "${c}"`)}>{c} <span aria-hidden>×</span></button>)}
              </div>
              <form className="row" onSubmit={(e) => {
                e.preventDefault();
                const c = (cue[r] ?? "").trim().toLowerCase().replace(/\s+/g, " ");
                if (c.length < 2) return;
                setCue({ ...cue, [r]: "" });
                if (!sheet.cues[r].includes(c)) setCues(r, [...sheet.cues[r], c], `Added "${c}"`);
              }}>
                <input aria-label={`New wording for ${NAMES[r]}`} placeholder="New wording" maxLength={80} value={cue[r] ?? ""}
                  onChange={(e) => setCue({ ...cue, [r]: e.target.value })} />
                <button disabled={!!busy || (cue[r] ?? "").trim().length < 2 || sheet.cues[r].length >= 60}>Add</button>
              </form>
            </div>
          ))}
        </section>
      </div>

      <section>
        <h2>What a month looks like</h2>
        <p className="small">Rates come from the held-back letters, weighted by your mail. Today: {result.today.hours.toLocaleString("en-US")} hours of
          sorting, {money(result.today.cost)}. The time to answer a letter is left out, it is the same either way.</p>
        {result.modes.length > 0 ? <div className="scroll"><table>
          <thead><tr><th>Way of running</th><th>Hours</th><th>Missed clocks, as measured</th><th>Missed clocks, worst case</th>
            <th>Better than today by</th><th>In the worst case</th></tr></thead>
          <tbody>{result.modes.map((m) => {
            const earned = (m.mode === "shadow" && result.gate.status === "shadow") || (m.mode === "sampling" && result.gate.status === "release");
            return <tr key={m.mode} className={earned ? "earned" : ""}>
              <th scope="row">{MODES[m.mode][0]}{earned && <span className="tag ok">earned</span>}<br /><span className="small">{MODES[m.mode][1]}</span></th>
              <td data-label="Hours">{m.hours.toLocaleString("en-US")}</td><td data-label="Missed clocks, as measured">{m.missed.toLocaleString("en-US", { maximumFractionDigits: 0 })}</td><td data-label="Missed clocks, worst case">{m.missed_worst.toLocaleString("en-US", { maximumFractionDigits: 0 })}</td>
              <td data-label="Better than today by" className={m.net < 0 ? "loss" : ""}>{money(m.net)}</td><td data-label="In the worst case" className={m.net_worst < 0 ? "loss" : ""}>{money(m.net_worst)}</td></tr>;
          })}</tbody></table></div> : <p>No table without a held-back set that has every type of letter.</p>}
        <p className="small">Worst case: {result.held.missed} missed of {result.held.clock} still allows a true miss rate
          of {(result.upper * 100).toFixed(1)}% (95% limit). It takes {result.need_total} clock letters
          with {result.held.missed} missed to show a rate under {work.inputs.tolerance_pct}%.</p>
        <h3>Your numbers</h3>
        <div className="inputs">
          {FIELDS.map(([k, label, min, max]) => <label key={k}>{label}
            <input inputMode="decimal" value={draft[k] ?? String(work.inputs[k])} aria-describedby="input-error"
              title={`${min} to ${max.toLocaleString("en-US")}`} onChange={(e) => setDraft({ ...draft, [k]: e.target.value })} /></label>)}
        </div>
        <p id="input-error" className="alarm" role="alert">{inputError}</p>
      </section>

      <section>
        <h2>What each change did</h2>
        <div className="scroll"><table>
          <thead><tr><th>Change</th><th>Practice missed</th><th>Held back missed</th><th>Held back to a person</th><th>Month with spot checks</th><th>Decision</th></tr></thead>
          <tbody>{work.log.map((e, i) => <tr key={i}><th scope="row">{e.what}</th><td data-label="Practice missed">{e.practice}</td><td data-label="Held back missed">{e.held}</td>
            <td data-label="Held back to a person">{e.person}</td><td data-label="Month with spot checks">{e.net}</td><td data-label="Decision">{e.verdict}</td></tr>)}</tbody>
        </table></div>
      </section>

      <div className="two" id="readers">
        <section>
          <h2>Who reads the letters</h2>
          <p>The same sheet can be read by plain phrase rules, by a connected AI model, or by any chat tool you use.</p>
          <div className="row">
            <button onClick={() => readAgain("model")} disabled={!!busy}>{busy === "model" ? "The model is reading, up to 45 seconds…" : "Ask the AI model"}</button>
            <button onClick={() => readAgain("rules")} disabled={!!busy}>Use the phrase rules</button>
          </div>
          <p className="small">If no model answers, the phrase rules read the letters and the page says so.</p>
          <h3>Bring answers from another tool</h3>
          <p className="small">Copy the prompt, run it in your tool, paste what it returns. The letters travel with the prompt, so use invented or cleared ones.</p>
          <button onClick={copyPrompt} disabled={!!busy}>Copy the prompt with the letters</button>
          {readerNote && <p className="note" role="status">{readerNote}</p>}
          <label>Answers, as JSON or as CSV with id, route and quote
            <textarea rows={4} value={pasted} onChange={(e) => setPasted(e.target.value)} placeholder='[{"id": "P01", "route": "error", "quote": "late fee"}]' /></label>
          <button onClick={() => readAgain("paste")} disabled={!!busy || !pasted.trim()}>Score these answers</button>
          {readerError && <p className="alarm" role="alert">{readerError}</p>}
        </section>
        <section id="own">
          <h2>Use your own letters</h2>
          <p>Paste CSV with the columns <b>id</b>, <b>type</b> and <b>text</b>. Type is error, payoff, info, owner, hardship or general.
            The columns received (a date) and words (what gives the type away) are optional. Nothing is kept on the server.</p>
          <label>Labelled letters
            <textarea rows={6} value={own} onChange={(e) => setOwn(e.target.value)}
              placeholder={'id,type,text\n1,error,"You lost my March check and charged a late fee."\n2,general,"New phone number for my file."'} /></label>
          <div className="row">
            <button onClick={() => useOwn(true)} disabled={!!busy || !own.trim()}>Add to the held-back set</button>
            <button onClick={() => useOwn(false)} disabled={!!busy || !own.trim()}>Replace the sample</button>
          </div>
          <p className="small">Replace the sample splits each type in two: half to practise on, half held back.</p>
          {ownError && <p className="alarm" role="alert">{ownError}</p>}
        </section>
      </div>
      <footer className="small">All letters, loans and numbers are invented. The deadlines follow 12 CFR 1024.35, 1024.36 and 1024.41 in simple form.
        Compliance has the last word.</footer>
      {error && !current && <p className="toast alarm" role="alert">{error}</p>}
      {current && by.get(current.id) && <LetterCard letter={current} answer={by.get(current.id)!} busy={!!busy} error={error} onClose={() => setOpen(null)}
        onTeach={(w) => teachOne(current, w)} onNext={later.length ? () => setOpen(later[0].id) : undefined} />}
    </main>
  );
}
