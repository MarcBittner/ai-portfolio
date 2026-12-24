"use client";
import { type ReactNode, useEffect, useState } from "react";
import type { NightState } from "@/pipeline/night.ts";
import type { Attempt } from "@/pipeline/refusals.ts";
import type { Score } from "@/proof/evaluate.ts";
import type { Report } from "@/proof/types.ts";
import type { Fresh } from "@/server/model.ts";
import { Counts, LineTable } from "./report.tsx";
import { Button, Fail, Section, call, childName, n } from "./ui.tsx";

/** Runs a request and keeps its state: waiting, answer, error. */
function useAsk<T>() {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const ask = async (f: () => Promise<T>) => {
    setBusy(true);
    setError(null);
    try { setData(await f()); } catch (e) { setData(null); setError((e as Error).message); } finally { setBusy(false); }
  };
  return { data, error, busy, ask };
}

const Fact = ({ name, children }: { name: string; children: ReactNode }) => (
  <div className="flex flex-wrap items-baseline justify-between gap-x-4 border-t border-line py-2 first:border-t-0"><dt>{name}</dt><dd className="font-semibold tabular-nums">{children}</dd></div>
);

export function RunFacts({ state }: { state: NightState }) {
  const [price, setPrice] = useState({ in: "", out: "" });
  const l = state.ledger;
  const [pin, pout] = [Number.parseFloat(price.in), Number.parseFloat(price.out)];
  const cost = pin >= 0 && pout >= 0 ? (l.tokensIn * pin + l.tokensOut * pout) / 1e6 : null;
  const input = "mt-1 block w-full rounded-md border border-line bg-white px-3 py-2";
  return (
    <Section id="run" title="What this run did" intro="Counted from the call ledger: one row is written before every step begins and closed when its result is stored.">
      <div className="grid gap-6 md:grid-cols-2">
        <dl className="rounded-md border border-line bg-sheet px-4 py-2">
          <Fact name="Finished steps run twice">{l.finishedTwice}</Fact>
          <Fact name="Calls in flight that had to be sent again">{l.lostCalls}</Fact>
          <Fact name="All steps repeated after a kill">{l.lostSteps}</Fact>
          <Fact name="Calls the writer refused">{l.refused}</Fact>
          <Fact name="Time for the whole run">{state.seconds === null ? "not finished" : `${state.seconds.toFixed(1)} seconds`}</Fact>
          <Fact name="Lines worked out per second of proof time">{state.counts.linesPerSecond === null ? "0" : n(state.counts.linesPerSecond)}</Fact>
        </dl>
        <dl className="rounded-md border border-line bg-sheet px-4 py-2">
          <Fact name="Lesson cores written">{l.cores}</Fact>
          <Fact name="Writer calls saved by sharing cores">{l.coreCallsSaved}</Fact>
          <Fact name="Writer calls">{n(l.calls)}</Fact>
          <Fact name="Writer calls per ready lesson">{l.callsPerReady ? l.callsPerReady.toFixed(2) : "0"}</Fact>
          <Fact name="Tokens sent to the writer">{n(l.tokensIn)}</Fact>
          <Fact name="Tokens the writer answered">{n(l.tokensOut)}</Fact>
        </dl>
      </div>
      <p className="mt-3 max-w-[75ch] text-[14px] text-soft">A core is the maths for one skill and grade. It is proved once and used again by its hash; only the theme layer is written per child, and it may not change a number. The writer here answers from files after 0.9 seconds. Tokens are the prompts a model would get and the stored answers, counted with the o200k_base tokenizer.</p>
      <div className="mt-4 grid max-w-xl gap-3 sm:grid-cols-2">
        <label className="text-[15px]">Price per million tokens sent<input className={input} inputMode="decimal" value={price.in} onChange={(e) => setPrice({ ...price, in: e.target.value })} /></label>
        <label className="text-[15px]">Price per million tokens answered<input className={input} inputMode="decimal" value={price.out} onChange={(e) => setPrice({ ...price, out: e.target.value })} /></label>
      </div>
      <p className="mt-2 text-[15px]" aria-live="polite">{cost === null ? "Type both prices to see what these tokens would cost." : <>These tokens would cost <strong>{cost.toFixed(4)}</strong>{l.ready ? <>, or <strong>{(cost / l.ready).toFixed(5)}</strong> per ready lesson</> : null}, in the currency of your prices.</>}</p>
    </Section>
  );
}

export function PublishSection() {
  const tries = useAsk<Attempt[]>();
  const family = useAsk<{ child: number; seen: { id: string; child: number }[]; all: number; published: number }>();
  const [child, setChild] = useState(7);
  return (
    <Section id="publish" title="Publish without proof" intro="A lesson can only be marked published when a passed proof exists for its exact text. The rule sits in the database, so code that forgets the check cannot publish. It trusts the proof table: only the checker should be allowed to write there. The three updates run on a row made for this and are undone.">
      <Button look="pen" disabled={tries.busy} onClick={() => tries.ask(() => call("/api/refusals", {}))}>Publish without proof</Button>
      <Fail text={tries.error} />
      {tries.data && (
        <ol className="mt-4 grid gap-3 lg:grid-cols-3" aria-live="polite">
          {tries.data.map((a) => (
            <li key={a.title} className="min-w-0 rounded-md border border-line bg-sheet p-4">
              <h3 className="font-semibold">{a.title}</h3>
              <code className="mt-2 block break-words font-mono text-[13px] text-soft">{a.sql}</code>
              <p className={`mt-3 break-words font-mono text-[13px] ${a.refused ? "text-pen" : "text-tick"}`}>{a.refused ? "ERROR: " : ""}{a.message}</p>
              {a.hint && <p className="mt-1 break-words font-mono text-[13px] text-soft">HINT: {a.hint}</p>}
            </li>
          ))}
        </ol>
      )}
      <div className="mt-6 flex flex-wrap items-end gap-2">
        <label className="text-[15px]">Family of
          <select className="ml-2 min-h-11 rounded-md border border-line bg-white px-3 py-2" value={child} onChange={(e) => setChild(Number(e.target.value))}>
            {Array.from({ length: 40 }, (_, i) => <option key={i} value={i + 1}>{childName(i + 1)}</option>)}
          </select>
        </label>
        <Button disabled={family.busy} onClick={() => family.ask(() => call(`/api/family/${child}`))}>Read all lessons as this family</Button>
      </div>
      <Fail text={family.error} />
      {family.data && <p className="mt-3" aria-live="polite">The query asked for every lesson. There are {family.data.all}, {family.data.published} of them published. The family of {childName(family.data.child)} got <strong>{family.data.seen.length ? family.data.seen.map((s) => childName(s.child)).join(", ") : "none"}</strong>{family.data.seen.length ? "." : ", because its lesson is not published yet."}</p>}
    </Section>
  );
}

const EXAMPLE = `Grade: 4
Say: A field is six metres long and eight metres wide. Six times eight is forty-six.
Show: 6 m × 8 m = 48 m²
Question: There are 6 crates with 7 parts in each. Then 8 more parts arrive. How many parts are there now?
Choice: 50
Choice: 42
Choice: 100/2
Answer: 50
Calculation: 6 × 7 + 8
Hint: Find 6 × 7 = 42 first.
Step: 6 × 7 = 42 + 8 = 50`;

export type ModelChoices = { on: boolean; skills: { skill: string; grade: number }[]; themes: string[] };

export function CheckOwn({ model }: { model: ModelChoices }) {
  const [text, setText] = useState(EXAMPLE);
  const own = useAsk<{ report: Report; grade: number; ms: number }>();
  const fresh = useAsk<Fresh>();
  const [skill, setSkill] = useState(0);
  const [theme, setTheme] = useState(model.themes[0] ?? "");
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    if (!fresh.busy) return;
    setSeconds(0);
    const t = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => clearInterval(t);
  }, [fresh.busy]);
  const [visitor] = useState(() => Math.random().toString(36).slice(2));
  const select = "mt-1 block min-h-11 w-full rounded-md border border-line bg-white px-3 py-2";
  return (
    <Section id="check" title="Check your own lesson" intro="Paste one lesson, as JSON in the format of the sample files or as plain text with labels. A line without a label is read as a line on the screen. Nothing is stored.">
      <label className="block text-[15px]" htmlFor="own">Lesson</label>
      <textarea id="own" value={text} onChange={(e) => setText(e.target.value)} rows={12} spellCheck={false} className="mt-1 block w-full rounded-md border border-line bg-white p-3 font-mono text-[14px]" />
      <div className="mt-3 flex flex-wrap gap-2">
        <Button look="main" disabled={own.busy} onClick={() => own.ask(() => call("/api/check", { text }))}>Check this lesson</Button>
        <Button onClick={() => setText(EXAMPLE)}>Put the example back</Button>
      </div>
      <Fail text={own.error} />
      {own.data && (
        <div className="mt-4" aria-live="polite">
          <Counts report={own.data.report} />
          <p className="mb-3 text-[14px] text-soft">{own.data.grade >= 2 && own.data.grade <= 6 ? `Checked with the limits of grade ${own.data.grade}` : "No grade from 2 to 6 was given, so no grade limits were used"}, in {own.data.ms.toFixed(1)} ms.</p>
          <LineTable lines={own.data.report.lines} />
        </div>
      )}

      <h3 className="mt-10 text-lg font-semibold">A lesson nobody has seen before</h3>
      <p className="mt-1 max-w-[70ch] text-soft">{model.on ? "A model writes a new lesson, and the same rules prove it. It is not repaired and not stored. A small shared model may take a minute and a half, and it makes mistakes." : "No model address is set for this demo (LLM_GATEWAY_URL), so this button is off. Every lesson above is a stored draft."}</p>
      <div className="mt-3 grid max-w-2xl gap-3 sm:grid-cols-2">
        <label className="text-[15px]">Skill<select className={select} disabled={!model.on} value={skill} onChange={(e) => setSkill(Number(e.target.value))}>{model.skills.map((s, i) => <option key={i} value={i}>{`Grade ${s.grade}: ${s.skill}`}</option>)}</select></label>
        <label className="text-[15px]">Theme<select className={select} disabled={!model.on} value={theme} onChange={(e) => setTheme(e.target.value)}>{model.themes.map((t) => <option key={t}>{t}</option>)}</select></label>
      </div>
      <Button className="mt-3" disabled={!model.on || fresh.busy} onClick={() => fresh.ask(() => call("/api/write-new", { ...model.skills[skill], theme, visitor }))}>{fresh.busy ? `The model is writing, ${seconds} s` : "Write a new one now"}</Button>
      <Fail text={fresh.error} />
      {fresh.data && (
        <div className="mt-4" aria-live="polite">
          <p className="mb-1"><span className="rounded border border-blue/30 bg-blue-bg px-2 py-0.5 text-[13px] font-medium text-blue">written just now by a model</span> <span className="text-[14px] text-soft">{fresh.data.label} {n(fresh.data.tokens.in)} tokens sent, {n(fresh.data.tokens.out)} answered</span></p>
          <Counts report={fresh.data.report} />
          <div className="mt-3"><LineTable lines={fresh.data.report.lines} /></div>
        </div>
      )}
    </Section>
  );
}

type EvalResult = { holdout: Score; stories: Score; dev: Score; slips: { id: string; set: string; line: string; context: string; label: string; got: string; reason: string }[] };

export function EvalSection() {
  const run = useAsk<EvalResult>();
  const row = (name: string, s: Score) => (
    <tr className="border-t border-line align-top">
      <th scope="row" className="min-w-40 px-3 py-2 text-left font-medium">{name}</th>
      <td className="px-3 py-2 tabular-nums"><strong className={s.wrongPassed ? "text-pen" : "text-tick"}>{s.wrongPassed}</strong> of {s.wrong}</td>
      <td className="px-3 py-2 tabular-nums">{s.rightStopped} of {s.right}</td>
      <td className="px-3 py-2 tabular-nums">{s.notChecked} of {s.lines}</td>
    </tr>
  );
  return (
    <Section id="eval" title="How good is the checker?" intro="240 labelled lines, half right and half wrong, were written before the checker. 60 of them were kept aside and not looked at until the rules were finished. The first column matters most: a wrong line that was passed reaches a child.">
      <Button disabled={run.busy} onClick={() => run.ask(() => call("/api/eval", {}))}>Run the evaluation</Button>
      <Fail text={run.error} />
      {run.data && (
        <div className="mt-4" aria-live="polite">
          <div className="overflow-x-auto rounded-md border border-line bg-sheet">
            <table className="w-full border-collapse text-[15px]">
              <thead className="text-left text-[13px] text-soft"><tr><th className="px-3 py-2 font-medium">Lines</th><th className="px-3 py-2 font-medium">Wrong lines passed</th><th className="px-3 py-2 font-medium">Right lines stopped</th><th className="px-3 py-2 font-medium">Not checked, for a person</th></tr></thead>
              <tbody>{row("60 lines kept aside", run.data.holdout)}{row("40 stories kept aside later", run.data.stories)}{row("180 lines the rules were built on", run.data.dev)}</tbody>
            </table>
          </div>
          <p className="mt-2 text-[14px] text-soft">Worked out just now in {Math.round((run.data.holdout.seconds + run.data.stories.seconds + run.data.dev.seconds) * 1000)} ms. The lines are invented, so this says how the rules do on such lines, not how often a model makes a mistake. The misses among the first 60 are listed below and were left as they are. The 40 stories came later: a review found that the rules passed a story when the question asked for a number it had already given. They were written before that repair and scored once after it: 0 of 20 wrong stories passed, 1 of 20 right ones was stopped, 20 of 40 were not checked. The stopped one led to one more repair, so the row above is a little better than new stories would do.</p>
          {run.data.slips.length > 0 && (
            <ul className="mt-4 grid gap-2">
              {run.data.slips.map((s) => <li key={s.id} className="rounded-md border border-line bg-sheet px-3 py-2 text-[15px]"><strong>{s.label === "wrong" ? "Wrong, but passed" : "Right, but stopped"}</strong> ({s.id}, {s.set === "dev" ? "built on" : "kept aside"}): {s.line}{s.context && <span className="text-soft"> [{s.context}]</span>} <span className="text-soft">{s.reason}</span></li>)}
            </ul>
          )}
        </div>
      )}
    </Section>
  );
}
