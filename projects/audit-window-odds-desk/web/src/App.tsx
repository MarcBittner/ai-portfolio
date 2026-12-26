import { useCallback, useEffect, useRef, useState } from "react";
import { call } from "./api";
import { ControlRow } from "./ControlRow";
import type { Choice, Desk, Files, Settings } from "./types";
import { body, day, DEFAULTS, pct, plural, same, usd } from "./view";

const FILES: { key: keyof Files; name: string; hint: string }[] = [
  { key: "changes", name: "Changes", hint: "id, repo, author, approver, approved_at, deployed_at, scan, scan_at, emergency" },
  { key: "leavers", name: "Leavers", hint: "id, person, left_at, removed_at" },
  { key: "findings", name: "Findings", hint: "id, title, severity, found_at, fixed_at, accepted_at" },
  { key: "vendors", name: "Vendors", hint: "id, vendor, due_at, reviewed_at" },
  { key: "contracts", name: "Contracts", hint: "customer, yearly_usd, needs_by, no_gap, clean_opinion" },
];
const PLANNED: Choice = { start: DEFAULTS.start, end: DEFAULTS.end, fixes: [] };

export function App() {
  const [settings, setSettings] = useState<Settings>(DEFAULTS);
  const [choice, setChoice] = useState<Choice | null>(PLANNED); // null: whatever the search finds best
  const [letters, setLetters] = useState<string[]>([]);
  const [files, setFiles] = useState<Files | null>(null);
  const [desk, setDesk] = useState<Desk | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState<string | null>(null);
  const [copied, setCopied] = useState("");
  const top = useRef<HTMLDivElement>(null);

  const [retry, setRetry] = useState(0);
  useEffect(() => {
    const b = body(settings);
    if ("error" in b) return setError(b.error);
    const stop = new AbortController();
    const wait = setTimeout(() => {
      setBusy(true);
      call<Desk>("/api/desk", { ...b.ok, letters, files, ...(choice ? { chosen_start: choice.start, chosen_end: choice.end, fixes: choice.fixes } : {}) }, stop.signal)
        .then((d) => { setDesk(d); setError(""); setCopied(""); setBusy(false); })
        .catch((e: Error) => { if (e.name !== "AbortError") { setError(e.message); setBusy(false); } });
    }, 120);
    return () => { clearTimeout(wait); stop.abort(); };
  }, [settings, choice, letters, files, retry]);

  const reset = useCallback(() => {
    setSettings(DEFAULTS); setChoice(PLANNED); setLetters([]); setFiles(null); setOpen(null); setError(""); setRetry((n) => n + 1);
  }, []);

  if (!desk)
    return (
      <main>
        <h1>Audit window odds desk</h1>
        {error ? <p className="error" role="alert">{error}. <button onClick={reset}>Try again</button></p> : <p>Testing every record against its rule.</p>}
      </main>
    );

  const now: Choice = choice ?? { start: desk.best.start, end: desk.best.end, fixes: desk.best.fixes };
  const set = (part: Partial<Settings>) => setSettings((s) => ({ ...s, ...part }));
  const plan = (part: Partial<Choice>) => setChoice({ ...now, ...part });
  const { chosen, planned, best, ask } = desk;
  const isBest = same(chosen, best);
  const isPlanned = same(chosen, planned);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(desk.board.join("\n\n"));
      setCopied("Copied");
    } catch {
      setCopied("Your browser did not allow copying. Select the text instead");
    }
  };

  return (
    <main ref={top}>
      <header>
        <div>
          <h1>Audit window odds desk</h1>
          <p>Your SOC 2 Type II period is running. Some controls already failed, and the past cannot be repaired. See what the auditor's sample is likely to find, and what is still worth doing.</p>
        </div>
        <button onClick={reset}>Reset sample data</button>
      </header>
      {error && <p className="error" role="alert">{error}. The page still shows the last valid result.</p>}

      <section className="answer" aria-busy={busy}>
        <div className="big">
          <p>{isPlanned ? "If you change nothing" : isBest ? "With the best plan found" : "With the plan on this page"}</p>
          <b>{pct(chosen.qualified)}</b>
          <span>chance of a qualified report</span>
        </div>
        <div className="big">
          <p>Yearly contracts exposed</p>
          <b>{usd(chosen.at_risk)}</b>
          <span>{isPlanned ? "out of " + usd(chosen.contracts.reduce((a, c) => a + c.yearly, 0)) : `${usd(planned.at_risk)} if you change nothing`}</span>
        </div>
        <div className="do">
          {isBest ? (
            <p><b>This is the best of {plural(desk.tried, "plan")}</b> within {settings.budget} engineering days: {best.fixes.length ? `fix ${best.fixes.join(" and ")}, ${best.days} days` : "without a fix"}, audit {day(best.start)} to {day(best.end)}.</p>
          ) : (
            <>
              <p>{best.at_risk < chosen.at_risk - 1 ? `A better plan leaves ${usd(best.at_risk)} exposed.` : "Another plan costs less for the same exposure."}</p>
              <button className="main" onClick={() => setChoice(null)}>Find the best plan</button>
            </>
          )}
          {ask && isBest && (
            <div className="call">
              <p><b>Bigger than any fix:</b> call {ask.customer}. If they accept a letter for {ask.gap} days without a report, exposure falls to {usd(ask.at_risk)}.</p>
              <button className="main" onClick={() => { setLetters([...letters, ask.customer]); setChoice(null); }}>Assume they accept</button>
            </div>
          )}
          {desk.over_budget && <p className="warn">This plan needs {chosen.days} engineering days. You have {settings.budget}.</p>}
        </div>
      </section>

      <section>
        <div className="bar">
          <h2>What the auditor will test</h2>
          <label>Audit from
            <select value={now.start} onChange={(e) => plan({ start: e.target.value })}>
              {[...new Set([...desk.starts, now.start])].sort().map((d) => <option key={d} value={d}>{day(d)}</option>)}
            </select>
          </label>
          <label>to
            <select value={now.end} onChange={(e) => plan({ end: e.target.value })}>
              {[...new Set([...desk.ends, now.end])].sort().map((d) => <option key={d} value={d}>{day(d)}</option>)}
            </select>
          </label>
          <span className="soft">Report around {day(chosen.report)}{chosen.gap > 0 ? `, ${chosen.gap} days not covered since the last one` : ""}</span>
        </div>
        <p className="keys"><i className="some past" /> records, no failure <i className="bad past">3</i> failures that week <i className="some out" /> outside the window <i className="ahead" /> still to come</p>
        {desk.controls.map((c, i) => (
          <ControlRow key={c.id} c={c} desk={desk} months={i === 0} files={files} open={open === c.id} fixed={now.fixes.includes(c.id)}
            cost={settings.days[c.id] ?? String(c.days)} onCost={(v) => set({ days: { ...settings.days, [c.id]: v } })}
            onOpen={() => setOpen(open === c.id ? null : c.id)}
            onFix={() => plan({ fixes: now.fixes.includes(c.id) ? now.fixes.filter((f) => f !== c.id) : [...now.fixes, c.id] })} />
        ))}
        <p className="soft">How a test is judged here: no failure in the sample is clean. One failure makes the auditor draw a second sample. Any further failure fails the test, and a failed test costs the clean opinion. Agree the sample sizes with your auditor.</p>
      </section>

      <section>
        <h2>Contracts that wait for the report</h2>
        <div className="scroll">
          <table className="deals">
            <thead><tr><th>Customer</th><th className="num">A year</th><th className="num">Exposed</th><th>Why</th><th>Contract forbids a gap</th></tr></thead>
            <tbody>
              {chosen.contracts.map((c) => (
                <tr key={c.customer}>
                  <td>{c.customer}</td><td className="num">{usd(c.yearly)}</td><td className="num"><b>{usd(c.at_risk)}</b></td><td>{c.why}</td>
                  <td>{!desk.forbid_gap.includes(c.customer) ? "no" : <label className="tick"><input type="checkbox" checked={letters.includes(c.customer)} aria-label={`${c.customer} accepts a letter`}
                    onChange={() => setLetters(letters.includes(c.customer) ? letters.filter((l) => l !== c.customer) : [...letters, c.customer])} /> accepts a letter</label>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="board">
        <h2>For the board</h2>
        {desk.board.map((b) => <p key={b}>{b}</p>)}
        <button onClick={() => void copy()}>Copy the text</button> <span role="status">{copied}</span>
      </section>

      <section>
        <h2>Your limits</h2>
        <div className="limits">
          <label>Engineering days you have<input type="number" min={0} value={settings.budget} onChange={(e) => set({ budget: e.target.value })} /></label>
          <label>Largest sample<input type="number" min={5} value={settings.largest_sample} onChange={(e) => set({ largest_sample: e.target.value })} /></label>
          <label>Longest gap, in days<input type="number" min={0} value={settings.longest_gap} onChange={(e) => set({ longest_gap: e.target.value })} /></label>
          <label>Days from end to report<input type="number" min={0} value={settings.report_after} onChange={(e) => set({ report_after: e.target.value })} /></label>
        </div>
      </section>

      <OwnData key={files ? "own" : "sample"} settings={settings} own={!!files} onLoad={(f, dates) => {
        setFiles(f); setLetters([]); setOpen(null); setSettings((s) => ({ ...s, ...dates, days: {} }));
        setChoice({ start: dates.start, end: dates.end, fixes: [] }); top.current?.scrollIntoView();
      }} />
    </main>
  );
}

type Dates = Pick<Settings, "today" | "last_report_end" | "start" | "end">;

function OwnData({ settings, own, onLoad }: { settings: Settings; own: boolean; onLoad: (f: Files, d: Dates) => void }) {
  const [draft, setDraft] = useState<Files | null>(null);
  const [dates, setDates] = useState<Dates>({ today: settings.today, last_report_end: settings.last_report_end, start: settings.start, end: settings.end });
  const [error, setError] = useState("");

  const begin = async () => {
    setError("");
    try {
      setDraft(await call<Files>("/api/sample"));
    } catch (e) {
      setError((e as Error).message);
    }
  };
  const pick = async (key: keyof Files, f: File | undefined) => {
    if (!f) return;
    if (f.size > 3_000_000) return setError(`${f.name} is larger than 3 MB`);
    const text = await f.text();
    setError("");
    setDraft((d) => d && { ...d, [key]: text });
  };
  const check = async () => {
    const b = body({ ...settings, ...dates, days: {} });
    if ("error" in b) return setError(b.error);
    try {
      await call("/api/desk", { ...b.ok, files: draft });
      setError("");
      onLoad(draft!, dates);
    } catch (e) {
      setError((e as Error).message);
    }
  };

  return (
    <section>
      <h2>Test your own exports</h2>
      <p>Five CSV tables and four dates. The server tests them and keeps no copy.{own ? " You are looking at your own data." : ""}</p>
      {!draft ? <button onClick={() => void begin()}>Open the tables</button> : (
        <>
          <div className="limits">
            {([["today", "Today"], ["last_report_end", "Last report ended"], ["start", "Planned start"], ["end", "Planned end"]] as const).map(([k, name]) => (
              <label key={k}>{name}<input type="date" value={dates[k]} onChange={(e) => setDates({ ...dates, [k]: e.target.value })} /></label>
            ))}
          </div>
          <div className="files">
            {FILES.map((f) => (
              <div key={f.key}>
                <label htmlFor={f.key}><b>{f.name}</b></label><small>{f.hint}</small>
                <textarea id={f.key} spellCheck={false} value={draft[f.key]} onChange={(e) => setDraft({ ...draft, [f.key]: e.target.value })} />
                <input type="file" accept=".csv,text/csv,text/plain" aria-label={`${f.name} file`} onChange={(e) => { void pick(f.key, e.target.files?.[0]); e.target.value = ""; }} />
              </div>
            ))}
          </div>
          <button className="main" onClick={() => void check()}>Test this data</button>
        </>
      )}
      {error && <p className="error" role="alert">{error}. Nothing on the page has changed.</p>}
    </section>
  );
}
