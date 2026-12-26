import { Fragment, type MouseEvent, useEffect, useMemo, useRef, useState } from "react";
import { type Key, KEYS, OPTIONS, type Rules, STANDARD } from "./engine";
import { type Book, LIMITS, loadFiles, SAMPLES, type SampleId } from "./files";
import { type Choice, type Choices, compare, current, decide, diagnose, type Found, findRules, goLive, longMonthEffect, STANDARD_COUNT } from "./search";
import { dollars, explain, fixLabel, goLiveFile, howMade, monthName, note, plural, RULE } from "./words";

interface Work {
  source: SampleId | "own";
  book: Book;
  october: boolean;
  from: Rules;
  fromName: string;
  found?: Found;
  pins: Partial<Rules>;
  choices: Choices;
}

const sampleInvoices = (id: SampleId, october: boolean) =>
  october ? SAMPLES[id].october + SAMPLES[id].november.split("\n").slice(1).join("\n") : SAMPLES[id].november;
const sampleBook = (id: SampleId, october: boolean) => loadFiles(SAMPLES[id].usage, SAMPLES[id].contracts, sampleInvoices(id, october)).book!;
const start = (source: SampleId, from = STANDARD, fromName = "our standard rules"): Work =>
  ({ source, book: sampleBook(source, false), october: false, from, fromName, pins: {}, choices: {} });

const STATE = { match: "matches", fixed: "matches after a change", ours: "old amount was wrong", held: "stays on old system", open: "differs" };

export function App() {
  const [work, setWork] = useState<Work>(() => start("fernway"));
  const [picked, setPicked] = useState<string>();
  const [onlyOpen, setOnlyOpen] = useState(false);
  const [files, setFiles] = useState(false);
  const [own, setOwn] = useState<string[]>();
  const { book, found, pins, source } = work;
  const customer = source === "own" ? "Your customer" : SAMPLES[source].name;
  const rules = found?.rules ?? work.from;
  const choices = useMemo(() => current(book, rules, work.choices), [book, rules, work.choices]);

  const rows = useMemo(() => compare(book, rules, choices), [book, rules, choices]);
  const status = useMemo(() => (found ? goLive(book, found, choices) : undefined), [book, found, choices]);
  const cases = useMemo(
    () => (found && !status!.weak ? goLive(book, found, {}).open.map((o) => ({ ...o, candidates: diagnose(book, found.rules, o.account) })) : []),
    [book, found],
  );
  const go = !!status?.ready;
  const verdict = useRef<HTMLElement>(null);
  // The last decision is often made far below the verdict, so bring the answer to the reader.
  useEffect(() => { if (go) verdict.current?.scrollIntoView({ block: "nearest" }); }, [go]);

  const matched = rows.filter((r) => r.old === r.ours).length;
  const gap = rows.reduce((n, r) => n + Math.abs(r.ours - r.old), 0);
  const months = [...new Set(book.invoices.map((i) => i.month))].sort();

  const open = (next: Work) => { setWork(next); setPicked(undefined); setOnlyOpen(false); };
  const search = (over: Partial<Work> = {}) => {
    const w = { ...work, ...over };
    setWork({ ...w, found: findRules(w.book, w.from, w.pins) });
    setPicked(undefined);
  };
  const pin = (key: Key, value?: string) => {
    if (!found) return setWork({ ...work, from: { ...work.from, [key]: value! }, fromName: "the rules set below" });
    const next = { ...pins, [key]: value } as Partial<Rules>;
    if (!value) delete next[key];
    search({ pins: next });
  };
  const choose = (account: string, choice?: Choice) => {
    if (choice) return setWork({ ...work, choices: decide(work.choices, account, choice) });
    const { [account]: _, ...rest } = work.choices;
    setWork({ ...work, choices: rest });
  };
  const whyFor = (account: string) => cases.find((c) => c.account === account)?.candidates.map((c) => explain(c, book.contracts.get(account)!)) ?? [];

  const text = found && status ? note(book, found, status, choices, whyFor) : "";

  const show = (account: string) => {
    setPicked(account);
    setOnlyOpen(false);
    requestAnimationFrame(() => document.getElementById(`row-${encodeURIComponent(account)}`)?.scrollIntoView({ block: "center" }));
  };

  const comparison = (
    <section>
      <h2>Old invoices against ours</h2>
      <p className="hint">
        Press an account to see how our total is made.{" "}
        <label className="check"><input type="checkbox" checked={onlyOpen} onChange={(e) => setOnlyOpen(e.target.checked)} /> Only those that differ</label>
      </p>
      <div className="scroll">
        <table>
          <thead><tr><th>Account</th><th>Month</th><th className="n">Difference</th><th className="n">Old invoice</th><th className="n">Ours</th><th>State</th></tr></thead>
          <tbody>
            {rows.filter((r) => !onlyOpen || r.old !== r.ours).map((r) => {
              const same = r.old === r.ours;
              const state = status?.accounts.find((a) => a.account === r.account)?.state;
              const shown = picked === r.account;
              return (
                <Fragment key={`${r.account}${r.month}`}>
                  <tr className={same ? "" : "differs"} id={r === rows.find((x) => x.account === r.account) ? `row-${encodeURIComponent(r.account)}` : undefined}>
                    <td><button className="link" aria-expanded={shown} onClick={() => setPicked(shown ? undefined : r.account)}>{r.account}</button></td>
                    <td>{monthName(r.month, "short")}</td>
                    <td className="n gap">{same ? "0" : dollars(r.ours - r.old, true)}</td>
                    <td className="n old">{dollars(r.old)}</td>
                    <td className="n ours">{dollars(r.ours)}</td>
                    <td>{same ? (state === "fixed" ? STATE.fixed : STATE.match) : STATE[state === "ours" || state === "held" ? state : "open"]}</td>
                  </tr>
                  {shown && r.line && (
                    <tr className="made">
                      <td colSpan={6}>
                        {howMade(r.line, r.contract, r.rules).map((l) => <div key={l}>{l}</div>)}
                      </td>
                    </tr>
                  )}
                </Fragment>
              );
            })}
            {onlyOpen && !gap && <tr><td colSpan={6}>None. All match.</td></tr>}
          </tbody>
        </table>
      </div>
    </section>
  );

  return (
    <div onClickCapture={ignoreDoubleClick}>
      <header>
        <div>
          <h1>First invoice parallel run</h1>
          <p>For the engineer who moves a new customer onto your billing system. Price their old invoices again from raw usage, and find out why the totals differ before the first new invoice goes out.</p>
        </div>
        <nav aria-label="Customer">
          {(Object.keys(SAMPLES) as SampleId[]).map((id) => (
            <button key={id} aria-pressed={source === id} onClick={() => source !== id && open(start(id))}>{SAMPLES[id].name}</button>
          ))}
          <button aria-pressed={source === "own"} aria-expanded={files} onClick={() => setFiles(!files)}>Use your own files</button>
          <button className="quiet" onClick={() => { setFiles(false); open(start("fernway")); }}>Reset sample data</button>
        </nav>
      </header>

      {files && (
        <OwnFiles
          key={`${source}${work.october}`}
          texts={source === "own" ? own! : [SAMPLES[source].usage, SAMPLES[source].contracts, sampleInvoices(source, work.october)]}
          onLoad={(loaded, texts) => { setOwn(texts); setFiles(false); open({ source: "own", book: loaded, october: true, from: STANDARD, fromName: "our standard rules", pins: {}, choices: {} }); }}
        />
      )}

      <main>
        <section ref={verdict} className={`verdict ${go ? "go" : ""}`} aria-live="polite">
          {!found && (
            <>
              <h2>Not ready. {matched} of {plural(rows.length, "old invoice")} {matched === 1 ? "matches" : "match"} {work.fromName}.</h2>
              <p>
                {customer}, {months.map((m) => monthName(m)).join(" and ")}.{" "}
                {gap
                  ? `The ${rows.length - matched} that ${rows.length - matched === 1 ? "differs is" : "differ are"} off by ${dollars(gap)} in all. How did the old system close a month, round units or split a fee?`
                  : "Other rules may fit these invoices as well. The search shows which."}
              </p>
              <button className="primary" onClick={() => search()}>Find the rules behind the old invoices</button>
              <small>Tries all {STANDARD_COUNT.toLocaleString("en-US")} combinations of the eight rules below.</small>
            </>
          )}
          {found && status!.weak && (
            <>
              <h2>Not ready. The best rules explain only {found.matched} of {found.total} old invoices.</h2>
              <p>That is under half, so the rules below are a guess. Check that the three files cover the same accounts, months and units, and undo any rule you set yourself.</p>
            </>
          )}
          {found && !status!.weak && status!.undecided.length > 0 && (
            <>
              <h2>Not ready. One set of rules explains {found.matched} of {found.total} old invoices, but {plural(status!.undecided.length, "rule")} cannot be settled.</h2>
              {status!.undecided.map((key) => {
                const e = found.evidence.find((x) => x.key === key)!;
                const effect = key === "fee" && e.tied.includes("actual") && e.tied.includes("thirty") ? longMonthEffect(book) : undefined;
                return (
                  <div className="question" key={key}>
                    <p>
                      <b>{RULE[key].ask}</b> These invoices fit {e.tied.map((v) => `"${RULE[key].values[v]}"`).join(" and ")} equally well.
                      {!!effect?.cents && ` In a month with 31 days the two would differ by ${dollars(effect.cents)} over ${plural(effect.invoices, "invoice")}.`}
                    </p>
                    <div className="row">
                      {e.tied.map((v) => <button key={v} onClick={() => pin(key, v)}>Customer says: {RULE[key].values[v]}</button>)}
                    </div>
                  </div>
                );
              })}
              {source !== "own" && !work.october && (
                <button className="primary" onClick={() => search({ october: true, book: sampleBook(source, true) })}>Add October invoices</button>
              )}
              {source === "own" && <small>Another month of old invoices can settle it too. Press "Use your own files" and add its lines.</small>}
            </>
          )}
          {found && !status!.weak && !status!.undecided.length && !go && (
            status!.open.length ? (
              <>
                <h2>Not ready. The rules explain {found.matched} of {found.total} old invoices. {plural(status!.open.length, "account")} still {status!.open.length === 1 ? "needs" : "need"} a decision.</h2>
                <p>Every rule below is settled. What is left is not a rule: it is one account at a time.</p>
              </>
            ) : <h2>Not ready. Every account stays on the old system.</h2>
          )}
          {go && (
            <>
              <h2>Ready. {plural(status!.going, "account")} can go live{status!.held ? `, ${status!.held} ${status!.held === 1 ? "stays" : "stay"} on the old system` : ""}.</h2>
              <p>Each account matches its old invoices to the cent, or has a decision from you.</p>
              <div className="row">
                <button className="primary" onClick={() => save(customer, goLiveFile(customer, rules, status!, choices))}>Download go-live file</button>
                {source === "fernway" && (
                  <button onClick={() => open(start("quillon", rules, `the rules found for ${customer}`))}>Start the next customer with these rules</button>
                )}
              </div>
            </>
          )}
          {book.notes.map((n) => <small key={n}>{n}</small>)}
        </section>

        {!found && comparison}

        <div className={cases.length ? "columns" : ""}>
          <section className="found">
            <h2>{found ? "Rules behind the old invoices" : "Billing rules used for the comparison"}</h2>
            <p className="hint">{found ? "Change a rule and the search runs again around it." : "Change a rule and the comparison above follows."}</p>
            <ul className="rules">
              {KEYS.map((key) => {
                const e = found?.evidence.find((x) => x.key === key);
                return (
                  <li key={key} className={e?.undecided ? "undecided" : ""}>
                    <label>
                      <span>{RULE[key].name}</span>
                      <select value={rules[key]} onChange={(x) => pin(key, x.target.value)}>
                        {OPTIONS[key].map((v) => <option key={v} value={v}>{RULE[key].values[v]}</option>)}
                      </select>
                    </label>
                    {e && !status!.weak && (
                      <p>
                        {pins[key] ? (
                          <>
                            Set by you. {e.costs ? `This leaves ${plural(e.costs, "more invoice")} unexplained.` : "It costs no invoice."}{" "}
                            <button className="link" onClick={() => pin(key)}>Undo</button>
                          </>
                        ) : e.undecided ? "Not settled: another value fits as well."
                          : <span title={e.next!.accounts.join(", ")}>
                              Next best, "{RULE[key].values[e.next!.value]}", explains {e.next!.loses} fewer.{e.next!.loses < 3 && ` Thin proof: ${e.next!.accounts.join(", ")}.`}
                            </span>}
                      </p>
                    )}
                    {e && status!.weak && pins[key] && <p>Set by you. <button className="link" onClick={() => pin(key)}>Undo</button></p>}
                  </li>
                );
              })}
            </ul>
          </section>

          {cases.length > 0 && (
            <section>
              <h2>Accounts the rules do not explain</h2>
              <p className="hint">For each one, the page looks for a single change that makes all its invoices match.</p>
              {cases.map(({ account, difference, candidates }) => {
                const contract = book.contracts.get(account)!, choice = choices[account];
                const now = status!.accounts.find((a) => a.account === account)!;
                return (
                  <article key={account} className={now.state}>
                    <h3><button className="link" onClick={() => show(account)}>{account}</button><span>{difference ? `ours ${dollars(difference, true)}` : "months differ"}</span></h3>
                    {candidates.length === 0 && <p>No single change explains this. Ask how the old invoice was made.</p>}
                    {candidates.length > 1 && <p><b>{candidates.length} explanations fit.</b> Ask before you choose.</p>}
                    {candidates.map((c, i) => <p key={i}>{explain(c, contract)}</p>)}
                    {now.state === "open" ? (
                      <div className="row">
                        {candidates.map((c, i) => c.fix && <button key={i} onClick={() => choose(account, { kind: "fix", fix: c.fix! })}>{fixLabel(c.fix)}</button>)}
                        {candidates.length > 0 && <button onClick={() => choose(account, { kind: "ours", difference })}>Old amount was wrong</button>}
                        <button onClick={() => choose(account, { kind: "hold" })}>Keep on old system</button>
                      </div>
                    ) : (
                      <p className="done">
                        {choice?.kind === "fix" ? `${fixLabel(choice.fix)}: now matches.` : choice?.kind === "hold" ? "Stays on the old system." : `Old amount was wrong. We bill ${dollars(Math.abs(difference))} ${difference > 0 ? "more" : "less"}.`}{" "}
                        <button className="link" onClick={() => choose(account)}>Undo</button>
                      </p>
                    )}
                  </article>
                );
              })}
            </section>
          )}
        </div>

        {found && comparison}

        {found && !status!.weak && (
          <section>
            <h2>{go ? "What to tell the customer" : "What to ask the customer"}</h2>
            <pre>{text}</pre>
            <CopyButton key={text} text={text} />
          </section>
        )}
      </main>
      <footer>All customers, accounts and prices are invented. Your files are read in this browser tab and are not sent anywhere. A reload starts again with the sample.</footer>
    </div>
  );
}

function CopyButton({ text }: { text: string }) {
  const [said, setSaid] = useState("Copy text");
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text); // missing on a page without https
      setSaid("Copied");
    } catch {
      setSaid("Select the text and copy it");
    }
  };
  return <button onClick={copy}>{said}</button>;
}

/** The page changes under the pointer, so the second press of a double click would hit a button nobody chose. */
let last = { at: -Infinity, x: 0, y: 0 };
function ignoreDoubleClick(e: MouseEvent) {
  const press = { at: e.timeStamp, x: e.clientX, y: e.clientY };
  const again = e.detail > 0 && press.at - last.at < 500 && Math.hypot(press.x - last.x, press.y - last.y) < 12;
  last = press;
  if (again && (e.target as Element).closest("button")) e.stopPropagation();
}

function save(customer: string, content: object) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([JSON.stringify(content, null, 2)], { type: "application/json" }));
  link.download = `${customer.toLowerCase().replaceAll(" ", "-")}-go-live.json`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 10_000);
}

const PARTS = [
  ["Usage", "event_id, account, used_at, received_at, units"],
  ["Contracts", "account, start_date, platform_fee, discount_pct, minimum, tiers"],
  ["Old invoices", "account, month, total"],
];

function OwnFiles({ texts, onLoad }: { texts: string[]; onLoad: (book: Book, texts: string[]) => void }) {
  const [values, setValues] = useState(texts);
  const [errors, setErrors] = useState<string[]>([]);
  const set = (index: number, value: string) => setValues((v) => v.map((old, i) => (i === index ? value : old)));
  const pick = async (index: number, file?: File) => {
    if (!file) return;
    if (file.size > LIMITS.bytes) return setErrors([`${PARTS[index][0]}: ${file.name.slice(0, 60)} is over ${LIMITS.bytes / 1e6} MB.`]);
    setErrors([]);
    set(index, await file.text());
  };
  return (
    <section className="own">
      <h2>Your own files</h2>
      <p className="hint">Three CSV files. The boxes hold what is compared now, so you can also change a line and compare again. Prices are per 1,000 units.</p>
      <div className="three">
        {PARTS.map(([name, columns], i) => (
          <div key={name}>
            <label htmlFor={`own${i}`}>{name}</label>
            <small>{columns}</small>
            <textarea id={`own${i}`} spellCheck={false} value={values[i]} onChange={(e) => set(i, e.target.value)} />
            <input type="file" accept=".csv,text/csv,text/plain" aria-label={`${name} file`} onChange={(e) => pick(i, e.target.files?.[0])} />
          </div>
        ))}
      </div>
      {errors.length > 0 && <ul className="errors" role="alert">{errors.map((e) => <li key={e}>{e}</li>)}</ul>}
      <button className="primary" onClick={() => { const got = loadFiles(values[0], values[1], values[2]); if (got.book) onLoad(got.book, values); else setErrors(got.errors); }}>Compare these files</button>
    </section>
  );
}
