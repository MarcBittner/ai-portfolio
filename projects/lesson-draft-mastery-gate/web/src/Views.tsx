import { type ReactNode, useEffect, useRef } from "react";
import type { Proposal } from "./App";
import { creditLine } from "./core/cartridge";
import { betterOption, highVerb, passageState, percent, fmt, type Report, RISK } from "./core/check";
import { findPassage, LETTERS, LINK, objectiveOf, PICTURE, type Question } from "./core/parse";
import { absolutePicks, echoPicks, longestPicks, type Shortcut, type ShortcutId } from "./core/shortcuts";

const oneIn = (p: number) => (p === 1 ? "right" : p === 0 ? "wrong" : `right 1 time in ${fmt(1 / p)}`);

export function QuestionList(p: { r: Report; way: Shortcut; pick: (id: ShortcutId) => void; rewrite: (n: number) => void; busy: string; proposal: Proposal | null; edit: (line: number) => void; use: (x: Proposal) => void; drop: () => void }) {
  const { r, way } = p;
  if (!r.doc.questions.length) return <p>No questions to show yet. Open <b>Edit or paste a draft</b> and add them under “## Mastery check”.</p>;
  return (
    <>
      <h2>Ways to pass without the lesson</h2>
      <p className="small">Pick one to see its answers below. A way may pass at most {percent(RISK)} of the time, tries included.</p>
      <div className="scroll">
        <table className="ways">
          <thead><tr><th scope="col">A student who</th><th scope="col">Right, on average</th><th scope="col">Passes</th></tr></thead>
          <tbody>
            {r.shortcuts.map((s) => (
              <tr key={s.id} className={s.id === way.id ? "on" : ""}>
                <th scope="row"><label title={s.how}><input type="radio" name="way" checked={s.id === way.id} onChange={() => p.pick(s.id)} /> {s.name}</label></th>
                <td>{fmt(s.expected)} of {r.doc.questions.length}</td>
                <td className={s.chance > RISK ? "warn" : ""}>{percent(s.chance)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="small">{way.how}</p>
      <h2>The questions, with that student's picks</h2>
      {r.doc.questions.map((q, i) => (
        <QuestionBox key={`${q.n}-${q.line}`} {...p} q={q} picks={way.picks[i]} skip={way.perQuestion[i]} learn={r.learner.perQuestion[i]} />
      ))}
    </>
  );
}

function givenAway(q: Question): string {
  const only = (x: number[]) => x.length === 1 && x[0] === q.answer;
  if (only(longestPicks(q))) return "The key stands out by its length.";
  if (only(echoPicks(q))) return "The key repeats the words of the question.";
  if (only(absolutePicks(q))) return "Only the key has no absolute word.";
  return "";
}

function QuestionBox(p: Parameters<typeof QuestionList>[0] & { q: Question; picks: number[]; skip: number; learn: number }) {
  const { r, q, picks } = p;
  const goal = objectiveOf(r.doc, q);
  const state = passageState(r.doc, q);
  const wrongKey = q.answer >= 0 && state === "taught" && betterOption(q) >= 0;
  const clue = givenAway(q);
  const mine = p.proposal?.n === q.n ? p.proposal : null;
  return (
    <article className="q">
      <h3><span>Question {q.n}</span> {q.stem}</h3>
      <ul>
        {q.options.map((o, i) => (
          <li key={i} className={`${picks.includes(i) ? "picked" : ""} ${i === q.answer ? "key" : ""}`}>
            <span className="letter">{LETTERS[i]}</span><span className="said">{o}</span>
            {picks.includes(i) && <span className="tag pick">{picks.length > 1 ? "may pick" : "picks"}</span>}
            {i === q.answer && <span className="tag">key</span>}
          </li>
        ))}
      </ul>
      <p className="marks">
        <span className={p.skip === 1 ? "bad" : ""}>Skipped the lesson: {oneIn(p.skip)}</span>
        <span className={p.learn < 1 ? "bad" : "good"}>Learned it: {q.answer < 0 ? "no key" : wrongKey ? "marked wrong, the key is wrong" : p.learn < 1 ? `not taught, ${oneIn(p.learn)}` : "right"}</span>
        <span>{goal ? `Objective ${goal.n}` : "No objective"}</span>
      </p>
      <p className="passage">{state === "none" ? "No passage named." : <>{state === "missing" ? <b className="bad">Not in the lesson: </b> : state === "off" ? <b className="bad">About something else: </b> : "Taught by: "}“{q.passage}”</>}</p>
      {q.why && <p className="passage">Feedback after answering: {q.why}</p>}
      {(clue || mine) && (
        <p className="clue">{clue} <button disabled={!!p.busy} onClick={() => p.rewrite(q.n)}>{p.busy === `q${q.n}` ? "Writing…" : "Rewrite this question"}</button></p>
      )}
      {mine && (
        <div className="proposal" role="status">
          <p><b>{mine.by}</b> {mine.notes.join(" ")}</p>
          {mine.question && (
            <>
              <p>{mine.question.stem}</p>
              <ul>{mine.question.options.map((o, i) => <li key={i} className={i === mine.question!.answer ? "key" : ""}><span className="letter">{LETTERS[i]}</span><span className="said">{o}</span>{i === mine.question!.answer && <span className="tag">key</span>}</li>)}</ul>
              <p className="passage">Taught by: “{mine.question.passage}”</p>
              {mine.question.why && <p className="passage">Feedback after answering: {mine.question.why}</p>}
            </>
          )}
          {mine.text ? <button className="main" onClick={() => p.use(mine)}>Use this version</button> : <button className="main" onClick={() => p.edit(q.line)}>Edit question {q.n}</button>} <button onClick={p.drop}>Keep the old one</button>
        </div>
      )}
    </article>
  );
}

export function ObjectiveMap({ r }: { r: Report }) {
  if (!r.doc.objectives.length) return <p>No objectives yet. List them under “## Objectives” in <b>Edit or paste a draft</b>.</p>;
  return (
    <>
      <h2>From standard to passage to question</h2>
      <p className="small">Each objective needs {r.settings.perObjective} or more questions, and each question a passage that teaches it.</p>
      <div className="scroll">
        <table className="map">
          <thead><tr><th scope="col">Objective</th><th scope="col">Question</th><th scope="col">Where the lesson teaches it</th></tr></thead>
          <tbody>
            {r.doc.objectives.map((o) => {
              const own = r.doc.questions.filter((q) => objectiveOf(r.doc, q) === o);
              const verb = highVerb(o.text);
              const head = (
                <th scope="rowgroup" rowSpan={Math.max(1, own.length)}>
                  {o.n}. {o.text} {o.code && <span className="code">{o.code}</span>}
                  <span className={own.length < r.settings.perObjective ? "small bad" : "small"}>{own.length} of {r.settings.perObjective} questions needed{verb ? `. “${verb}” needs a question with a case` : ""}</span>
                </th>
              );
              if (!own.length) return <tr key={o.n}>{head}<td colSpan={2} className="bad">No question tests this.</td></tr>;
              return own.map((q, i) => {
                const state = passageState(r.doc, q);
                return <tr key={`${o.n}-${q.n}`}>{i === 0 && head}<td>{q.n}. {q.stem}</td><td className={state === "taught" ? "" : "bad"}>{state === "taught" ? `“${q.passage}”` : state === "missing" ? "Not in the lesson" : state === "off" ? "The passage is about something else" : "No passage named"}</td></tr>;
              });
            })}
          </tbody>
        </table>
      </div>
    </>
  );
}

function inline(raw: string): ReactNode[] {
  const out: ReactNode[] = [];
  let at = 0;
  const found = [...raw.matchAll(PICTURE)].map((m) => ({ m, pic: true })).concat([...raw.matchAll(LINK)].map((m) => ({ m, pic: false }))).sort((a, b) => a.m.index - b.m.index);
  for (const { m, pic } of found) {
    if (m.index < at) continue;
    out.push(raw.slice(at, m.index).replace(/\*\*/g, ""));
    if (!pic) out.push(/^https?:\/\//i.test(m[2]) ? <a key={m.index} href={m[2]} rel="noreferrer noopener" target="_blank">{m[1]}</a> : m[1]);
    else if (/^media\/(next-word|robot-head)\.svg$/.test(m[2])) out.push(<img key={m.index} src={`/${m[2]}`} alt={m[1]} />);
    else out.push(<span key={m.index} className="nopic">Picture, not loaded here: {m[1] || m[2]}</span>);
    at = m.index + m[0].length;
  }
  out.push(raw.slice(at).replace(/\*\*/g, ""));
  return out;
}

export function LessonPage({ r }: { r: Report }) {
  const { doc } = r;
  const rests = new Map<number, number[]>();
  for (const q of doc.questions) for (const i of findPassage(doc, q.passage).slice(0, 1)) rests.set(i, [...(rests.get(i) ?? []), q.n]);
  if (!doc.lesson.length) return <p>No lesson text yet.</p>;
  return (
    <div className="page">
      <h2>{doc.title}</h2>
      <p className="small">As students will read it. A mark shows which questions rest on a paragraph.</p>
      {doc.lesson.map((b, i) => {
        const on = rests.get(i);
        const mark = on && <span className="rest">Question{on.length > 1 ? "s" : ""} {on.join(", ")} rest{on.length > 1 ? "" : "s"} on this</span>;
        if (b.kind === "heading") return <h3 key={i}>{b.raw}</h3>;
        if (b.kind === "row") return <p key={i} className="row">{b.raw}{mark}</p>;
        return <div key={i} className={`para ${b.kind} ${on ? "has" : ""}`}>{b.kind === "item" && "• "}{inline(b.raw)}{mark}</div>;
      })}
      {doc.credits.length > 0 && <><h3>Picture credits</h3>{doc.credits.map((c) => <p key={c.line} className="small">{creditLine(c)}</p>)}</>}
    </div>
  );
}

export function Editor({ text, jump, change, load, say, max }: { text: string; jump: { line: number } | null; change: (t: string) => void; load: (t: string, name: string) => void; say: (s: string) => void; max: number }) {
  const box = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    const el = box.current;
    if (!jump || !el) return;
    const lines = el.value.split("\n");
    const start = lines.slice(0, jump.line).reduce((n, l) => n + l.length + 1, 0);
    el.focus({ preventScroll: true });
    el.setSelectionRange(start, start + (lines[jump.line]?.length ?? 0));
    // Wrapped lines make the height per line uneven, so the share of characters is the better guess.
    el.scrollTop = Math.max(0, (start / Math.max(1, el.value.length)) * el.scrollHeight - el.clientHeight / 3);
    el.scrollIntoView({ block: "nearest" });
  }, [jump]);
  const open = async (f: File | undefined) => {
    if (!f) return;
    if (f.size > max * 4) { say(`${f.name} is too large. One lesson may have ${max.toLocaleString("en-US")} characters.`); return; }
    const t = await f.text().catch(() => "\0");
    if (t.includes("\0")) { say(`${f.name} is not a plain text file. Save the draft as .txt or .md first.`); return; }
    load(t, f.name);
  };
  return (
    <>
      <h2><label htmlFor="draft">Paste your own draft, or change this one</label></h2>
      <p className="small">The checks run while you type. The draft stays in this browser. When a model is connected, <b>Rewrite this question</b> and <b>Draft the missing passage</b> send the lesson text and that question to it.</p>
      <textarea id="draft" ref={box} value={text} onChange={(e) => change(e.target.value)} spellCheck={false} rows={24} />
      <p><label className="file">Open a .txt or .md file <input type="file" accept=".txt,.md,text/plain,text/markdown" onChange={(e) => { void open(e.target.files?.[0]); e.target.value = ""; }} /></label></p>
      <details>
        <summary>The form a draft needs</summary>
        <pre>{`## Objectives
1. Explain why tides rise. [your standard code]

## Lesson
### A heading
Your text. ![What the picture shows](chart.png)

## Media
- chart.png | Title | Creator | Source | CC BY 4.0

## Mastery check
1. What makes the tide rise?
A) The moon
B) The wind
Answer: A
Objective: 1
Passage: "the exact words of the lesson that teach it"
Why: Feedback the student sees.`}</pre>
        <p className="small">Passage, Why and Media are optional to paste. The app asks for what is missing.</p>
      </details>
    </>
  );
}
