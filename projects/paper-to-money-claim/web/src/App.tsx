import { useCallback, useEffect, useRef, useState } from "react";
import { call, Evaluation, Fact, Folder, View } from "./api";

const HOW: Record<Fact["state"], string> = {
  read: "checked on the page by code",
  derived: "compared by code",
  confirmed: "confirmed by you",
  changed: "changed by you",
  open: "not used",
};

const TOUR = [
  { text: "Start with a move-out where the deposit came back short.", act: "Check that folder" },
  { text: "Every fact points at its line. See where the list's date stands.", act: "Show the date" },
  { text: "Change one fact: say the keys went back on September 20.", act: "Change the date" },
  { text: "A coffee stain hides a date in another folder. A person settles it.", act: "Open it and end the tour" },
];

export default function App() {
  const [folders, setFolders] = useState<Folder[]>([]);
  const [picked, setPicked] = useState("maple-court");
  const [view, setView] = useState<View | null>(null);
  const [shown, setShown] = useState("");
  const [letter, setLetter] = useState("");
  const [wantLetter, setWantLetter] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [step, setStep] = useState(-1);
  const answer = useRef<HTMLElement>(null);

  useEffect(() => {
    call<Folder[]>("/api/folders").then(setFolders, (e) => setError(e.message));
  }, []);

  const run = useCallback(async (work: () => Promise<void>) => {
    setBusy(true);
    setError("");
    try {
      await work();
    } catch (e) {
      setError(e instanceof Error ? e.message : "That did not work.");
    } finally {
      setBusy(false);
    }
  }, []);

  // A letter on screen is always written from the facts as they are now.
  async function take(next: View, letterOpen: boolean) {
    setView(next);
    if (letterOpen && !next.letter_blocker) {
      setLetter((await call<{ text: string }>(`/api/folders/${next.id}/letter`, {})).text);
    } else {
      setLetter("");
    }
  }

  function check(id: string) {
    setPicked(id);
    return run(async () => {
      const next = await call<View>(`/api/folders/${id}`);
      setWantLetter(false);
      setShown(next.queue[0] ?? next.facts.find((f) => f.field === "list_sent" || f.field === "notice_received")!.field);
      await take(next, false);
      setTimeout(() => answer.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 0);
    });
  }

  function change(id: string, field: string, value: string) {
    return run(async () => {
      const next = await call<View>(`/api/folders/${id}/facts/${field}`, { value });
      setShown(field);
      await take(next, wantLetter);
    });
  }

  function reset() {
    return run(async () => {
      await call("/api/reset", {});
      setView(null);
      setPicked("maple-court");
      setLetter("");
      setWantLetter(false);
      setStep(-1);
      window.scrollTo({ top: 0 });
    });
  }

  async function tour() {
    if (step === 0) await check("maple-court");
    if (step === 1) {
      if (view?.id !== "maple-court") await check("maple-court");
      setShown("list_sent");
      document.getElementById("page")?.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
    if (step === 2) {
      if (view?.id !== "maple-court") await check("maple-court");
      await change("maple-court", "keys_returned", "2026-09-20");
      answer.current?.scrollIntoView({ behavior: "smooth" });
    }
    if (step === 3) await check("coffee-stain");
    setStep(step === 3 ? -1 : step + 1);
  }

  const fact = view?.facts.find((f) => f.field === shown);

  return (
    <main>
      <header>
        <h1>Is a tenant or cardholder owed money back?</h1>
        <p className="lede">
          <b>In:</b> three made-up papers (letters, receipts, statements) about a rent deposit (California law) or a card
          charge taken twice (US federal rule).{" "}
          <b>Out:</b> whether money is likely owed to that person, how much, by which rule, with each fact marked on a
          picture of its paper.
        </p>
        <form onSubmit={(e) => { e.preventDefault(); check(picked); }}>
          <label htmlFor="folder">Sample folder of papers</label>
          <select id="folder" value={picked} onChange={(e) => setPicked(e.target.value)}>
            {folders.map((f) => <option key={f.id} value={f.id}>{f.title}</option>)}
          </select>
          <button type="submit" disabled={busy || folders.length === 0}>{busy ? "Reading…" : "Check this folder"}</button>
        </form>
        <p className="small">
          This is not legal advice.{" "}
          <button className="link" onClick={() => setStep(0)}>Take the 4-step tour</button>
        </p>
        {view && <button className="quiet" onClick={reset} disabled={busy}>Start over</button>}
      </header>

      {error && <p className="error" role="alert">{error}</p>}

      {view && (
        <>
          <section ref={answer} className={`answer ${view.claim.status}`} aria-live="polite">
            <p className="small">{view.title}</p>
            <h2>{view.claim.headline}</h2>
            <p>{view.claim.reason}</p>
            {view.rules.length > 0 && (
              <ul className="rules">
                {view.rules.map((r) => (
                  <li key={r.id}>
                    <b>{r.title}.</b> {r.text}{" "}
                    <a href={r.url} target="_blank" rel="noreferrer">{r.source}</a>
                  </li>
                ))}
              </ul>
            )}
            <p className="small">
              Facts read by: {view.source}. Code checked each against the page. Plain code, not the model, decided
              the claim.
            </p>
          </section>

          {view.queue.length > 0 && (
            <section className="queue">
              <h3>A person checks this</h3>
              {view.queue.map((name) => {
                const f = view.facts.find((x) => x.field === name)!;
                return (
                  <div key={`${view.id}-${name}`}>
                    <p><b>{f.label}.</b> {f.why}</p>
                    {f.box
                      ? <img className="crop" src={`/api/folders/${view.id}/crop/${name}.jpg`} alt={`Cut-out of the page for: ${f.label}`} />
                      : <p className="small">There is no cut-out. Look through the pages below.</p>}
                    <Editor fact={f} label="Confirm" busy={busy} save={(v) => change(view.id, name, v)} />
                  </div>
                );
              })}
            </section>
          )}

          <div className="columns">
            <section>
              <h3>Facts from the papers</h3>
              <p className="small">Press a fact to see it on the page. Change one and the answer follows.</p>
              <ul className="facts">
                {view.facts.map((f) => (
                  <Row key={`${view.id}-${f.field}`} fact={f} active={f.field === shown} busy={busy}
                    show={() => setShown(f.field)} save={(v) => change(view.id, f.field, v)} />
                ))}
              </ul>

              <h3>Draft letter</h3>
              <button
                onClick={() => run(async () => { setWantLetter(true); await take(view, true); })}
                disabled={busy || Boolean(view.letter_blocker)}
              >
                Write the draft letter
              </button>
              {view.letter_blocker && <p className="small">{view.letter_blocker}</p>}
              {letter && <pre className="letter">{letter}</pre>}

              {view.log.length > 0 && (
                <>
                  <h3>Who changed what</h3>
                  <ul className="log">
                    {view.log.map((l, i) => (
                      <li key={i}>
                        {l.by} {l.action} <b>{l.label}</b>: {l.old} → {l.new}, at {new Date(l.at).toLocaleTimeString("en-US")}
                      </li>
                    ))}
                  </ul>
                </>
              )}
            </section>
            <Pages key={view.id} view={view} fact={fact} />
          </div>
          <Tested />
        </>
      )}

      {step >= 0 && (
        <aside className="tour">
          <p><b>Step {step + 1} of {TOUR.length}.</b> {TOUR[step].text}</p>
          <button onClick={tour} disabled={busy}>{TOUR[step].act}</button>
          <button className="quiet" onClick={() => setStep(-1)}>Close</button>
        </aside>
      )}
    </main>
  );
}

function Editor({ fact, label, busy, save }: { fact: Fact; label: string; busy: boolean; save: (v: string) => void }) {
  const [value, setValue] = useState(fact.value ?? (fact.type === "yesno" ? "yes" : ""));
  return (
    <form className="editor" onSubmit={(e) => { e.preventDefault(); save(value); }}>
      {fact.type === "yesno" ? (
        <select aria-label={fact.label} value={value} onChange={(e) => setValue(e.target.value)}>
          <option value="yes">Yes</option>
          <option value="no">No</option>
        </select>
      ) : (
        <input aria-label={fact.label} required value={value} maxLength={12}
          type={fact.type === "date" ? "date" : "text"} inputMode={fact.type === "money" ? "decimal" : undefined}
          min={fact.type === "date" ? "2000-01-01" : undefined} max={fact.type === "date" ? "2035-12-31" : undefined}
          placeholder={fact.type === "money" ? "Amount, like 1850.00" : undefined}
          onChange={(e) => setValue(e.target.value)} />
      )}
      <button type="submit" disabled={busy}>{label}</button>
    </form>
  );
}

function Row({ fact, active, busy, show, save }: {
  fact: Fact; active: boolean; busy: boolean; show: () => void; save: (v: string) => void;
}) {
  const [editing, setEditing] = useState(false);
  return (
    <li className={`${active ? "active" : ""} ${fact.state}`}>
      <button className="fact" onClick={show} aria-pressed={active}>
        <span>{fact.label}</span>
        <b>{fact.display}</b>
        <small>{fact.paper ? `${fact.paper}, page ${fact.page} · ` : ""}{HOW[fact.state]}</small>
      </button>
      <button className="quiet" onClick={() => setEditing(!editing)}>{editing ? "Cancel" : "Change"}</button>
      {editing && <Editor fact={fact} label="Save" busy={busy} save={(v) => { setEditing(false); save(v); }} />}
    </li>
  );
}

function Pages({ view, fact }: { view: View; fact?: Fact }) {
  const [turned, setTurned] = useState<{ field: string; n: number } | null>(null);
  const n = turned && turned.field === (fact?.field ?? "") ? turned.n : fact?.page ?? 1;
  const page = view.pages[n - 1];
  const box = fact && fact.page === n ? fact.box : null;
  return (
    <section id="page" className="pages">
      <h3>{page.paper}</h3>
      <p className="small">Page {n} of {view.pages.length}, {page.how === "PDF text" ? "text taken from the PDF" : "a scan, read by text recognition (OCR)"}.</p>
      <nav>
        {view.pages.map((p) => (
          <button key={p.n} className={p.n === n ? "" : "quiet"} aria-label={`Page ${p.n}: ${p.paper}`}
            onClick={() => setTurned({ field: fact?.field ?? "", n: p.n })}>{p.n}</button>
        ))}
      </nav>
      <div className="sheet">
        <img src={`/api/folders/${view.id}/pages/${n}.jpg`} alt={`Page ${n}: ${page.paper}`} />
        {box && (
          <div className="mark" style={{
            left: `${box[0] * 100 - 0.6}%`, top: `${box[1] * 100 - 0.4}%`,
            width: `${(box[2] - box[0]) * 100 + 1.2}%`, height: `${(box[3] - box[1]) * 100 + 0.8}%`,
          }} />
        )}
      </div>
    </section>
  );
}

function Tested() {
  const [data, setData] = useState<Evaluation | null>(null);
  useEffect(() => {
    call<Evaluation>("/api/evaluation").then(setData, () => setData(null));
  }, []);
  if (!data) return null;
  return (
    <details className="tested">
      <summary>How the reading was tested</summary>
      <p>
        Measured on {data.made_on} by <code>tools/evaluate.py</code> on {data.documents} made-up papers in {data.cases} folders:
        {" "}{data.scanned} scans, {data.tilted} of them tilted, {data.smudged} with a smudged line, and papers that carry a second,
        wrong date.
      </p>
      <p>
        <b>Wrong value trusted: {data.totals.wrong}.</b> Right: {data.totals.right}. Sent to a person: {data.totals.person}.
        Folders: {data.claims.wrong} wrong answers, {data.claims.right} right, {data.claims.person} held for a person.
      </p>
      <div className="scroll">
        <table>
          <thead><tr><th>Fact</th><th>Wrong and trusted</th><th>Right</th><th>To a person</th></tr></thead>
          <tbody>
            {data.fields.map((f) => (
              <tr key={f.field}><td>{f.label}</td><td>{f.wrong}</td><td>{f.right}</td><td>{f.person}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
      <p>
        Cost of the model per folder: ${data.cost_per_case_usd.toFixed(4)}, from {data.tokens_in_per_case} tokens in and{" "}
        {data.tokens_out_per_case} out (a token is a piece of a word), at ${data.price.input} and ${data.price.output} per
        million (<a href={data.price.url} target="_blank" rel="noreferrer">list price</a>, read {data.price.opened}). Time per
        folder on the build machine: {data.reading_seconds_per_case} s to read the pages, {data.model_seconds_per_case} s for
        the model.
      </p>
      <p className="small">
        Changes are kept in SQLite for this demo. The same table and queries are tested on PostgreSQL.
      </p>
    </details>
  );
}
