import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";

const CHOICES = [
  ["As issued", "the request of December 7, unchanged"],
  ["Amendment 1", "the security lead’s past system may also be “moderate impact” (a failure does serious harm), not only high (severe harm)"],
  ["Amendment 2", "the migration lead’s past mainframe move must have ended in the last three years, not five"],
];
const TOUR = [
  "Press “Find the experts”. One line says how many requirements somebody has really done.",
  "The open requirement comes first, with the two people who come closest and the one condition each lacks.",
  "Requirement 1 is open now. Press a name to see how we know. Press “Draft invitation” to get three sentences to copy.",
  "Choose an amendment above and watch the headline move. An invitation drafted before is marked if its text changed.",
];

async function get(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || "The server did not answer.");
  return res.json();
}

const MEANING = [
  [/(?<!or )high[ -]impact(?: system)?/, "a failure would do severe harm"],
  [/authorization to operate/, "the formal approval to run a system"],
];

// A trade word gets its meaning right beside it.
function explained(text) {
  return MEANING.reduce((out, [word, meaning]) => out.replace(word, (m) => `${m} (${meaning})`), text);
}

function Marked({ text, marks }) {
  const out = [];
  let at = 0;
  for (const [a, b] of marks) {
    out.push(text.slice(at, a), <mark key={a}>{text.slice(a, b)}</mark>);
    at = b;
  }
  out.push(text.slice(at));
  return <blockquote>“{out}”</blockquote>;
}

function Change({ change, amendment }) {
  const a = change.old.split(" ");
  const b = change.new.split(" ");
  let s = 0;
  while (s < a.length && a[s] === b[s]) s++;
  let e = 0;
  while (e < a.length - s && e < b.length - s && a[a.length - 1 - e] === b[b.length - 1 - e]) e++;
  const words = (list, cut, Tag) => (
    <>
      {list.slice(0, s).join(" ")}{" "}
      {cut.length > 0 && <Tag>{cut.join(" ")}</Tag>}{" "}
      {list.slice(list.length - e).join(" ")}
    </>
  );
  return (
    <div className="changed">
      <strong>Changed by Amendment {amendment}.</strong>
      <div>Old: {words(a, a.slice(s, a.length - e), "del")}</div>
      <div>New: {words(b, b.slice(s, b.length - e), "ins")}</div>
    </div>
  );
}

function Invitation({ draft, quote }) {
  const [copied, setCopied] = useState("");
  const box = useRef(null);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(draft.text);
      setCopied("Copied. Nothing was sent.");
    } catch {
      box.current.select();
      setCopied("Your browser did not allow copying. The text is selected: copy it by hand.");
    }
  };
  return (
    <div>
      {draft.quote !== quote && <p><span className="state">Older text</span>This draft was written for the older text.</p>}
      <textarea ref={box} readOnly value={draft.text} aria-label={`Draft invitation to ${draft.name}`} />
      <div className="actions"><button onClick={copy}>Copy text</button><small role="status">{copied}</small></div>
    </div>
  );
}

function Expert({ person, req, draft, onDraft, held }) {
  const [chain, setChain] = useState(false);
  return (
    <div className="person">
      <h3>
        <button className="link" aria-expanded={chain} onClick={() => setChain(!chain)}>{person.name}</button>
        {held && <> <span className="state">Held: a person must decide</span></>}
      </h3>
      {person.total && <p className="soft">{person.total}</p>}
      {person.jobs.map((job) => (
        <div key={job.role + job.years}>
          <p className="soft">{job.role}, {job.employer}, {job.years}</p>
          <Marked text={job.quote} marks={job.marks} />
          {chain && <p className="chain">{job.chain.join(" › ")}</p>}
        </div>
      ))}
      {held ? <p className="soft">{person.reason}</p> : (
        <button onClick={() => onDraft(req, person)}>{draft ? "Draft again" : "Draft invitation"}</button>
      )}
      {draft && <Invitation draft={draft} quote={req.quote} />}
    </div>
  );
}

function ReadYourself({ list }) {
  if (!list.length) return null;
  return (
    <div className="person">
      <h3>Read these yourself</h3>
      <p className="soft">The search puts these jobs high, but nothing in them proves this kind of work. Not counted.</p>
      <ul>{list.map((p) => <li key={p.id}><strong>{p.name}</strong>, {p.role}, {p.office}: “{p.sentence}”</li>)}</ul>
    </div>
  );
}

function Earlier({ req, drafts }) {
  const listed = new Set(req.experts.map((p) => p.id));
  const gone = Object.entries(drafts).filter(([k, d]) => k.startsWith(`${req.number}:`) && !listed.has(d.person));
  return gone.map(([k, d]) => (
    <div className="person" key={k}>
      <h3>Drafted earlier for {d.name}</h3>
      <p className="soft">{d.name} is no longer listed for this requirement.</p>
      <Invitation draft={d} quote={req.quote} />
    </div>
  ));
}

function Gap({ req, amendment, drafts, onDraft }) {
  return (
    <section className="card gap" aria-label={`Open requirement ${req.number}`}>
      <h3><span className="state">Open</span>{req.number}. {req.title}</h3>
      <p>Wanted: someone who {explained(req.plain)}.</p>
      <blockquote>“{req.quote}” <small>(section {req.section})</small></blockquote>
      {req.changed && <Change change={req.changed} amendment={amendment} />}
      {req.nearest.length > 0 && <p><strong>Closest, and what each lacks:</strong></p>}
      <ul>
        {req.nearest.map((p) => <li key={p.id}><strong>{p.name}</strong>: {p.lacks}.</li>)}
      </ul>
      <details>
        <summary>Their sentences</summary>
        {req.nearest.map((p) => (
          <div key={p.id}>
            <p className="soft">{p.name}, {p.job.role}, {p.job.years}</p>
            <Marked text={p.job.quote} marks={p.job.marks} />
            <p className="chain">{p.job.chain.join(" › ")}</p>
          </div>
        ))}
      </details>
      {req.held.map((p) => <Expert key={p.id} person={p} req={req} held />)}
      <ReadYourself list={req.read_yourself} />
      <Earlier req={req} drafts={drafts} />
    </section>
  );
}

function Row({ req, amendment, drafts, onDraft, open, setOpen }) {
  const n = req.all_experts.length;
  return (
    <details className="card" open={open} onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>
        <span className="state ok">✓ Covered</span>{req.number}. {req.title}
        <small> · {n} {n === 1 ? "expert" : "experts"}{req.held.length ? `, ${req.held.length} held` : ""}{req.changed ? " · changed" : ""}</small>
      </summary>
      <p>Wanted: someone who {explained(req.plain)}.</p>
      <blockquote>“{req.quote}” <small>(section {req.section})</small></blockquote>
      {req.changed && <Change change={req.changed} amendment={amendment} />}
      {n > req.experts.length && <p className="soft">The {req.experts.length} with the most recent work of {n}.</p>}
      {req.experts.map((p) => (
        <Expert key={p.id} person={p} req={req} draft={drafts[`${req.number}:${p.id}`]} onDraft={onDraft} />
      ))}
      {req.held.map((p) => <Expert key={p.id} person={p} req={req} held />)}
      <ReadYourself list={req.read_yourself} />
      <Earlier req={req} drafts={drafts} />
    </details>
  );
}

function Count() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const load = (open) => {
    if (open && !data) get("/api/count").then(setData, (e) => setError(e.message));
  };
  const line = (label, list) => (
    <li>{label}: <strong>{list.length}</strong>{list.length > 0 && <ul>{list.map((x) => <li key={x}>{x}</li>)}</ul>}</li>
  );
  return (
    <details className="card" onToggle={(e) => load(e.currentTarget.open)}>
      <summary>How often is it wrong? The check against answers written by hand</summary>
      {error && <p>{error}</p>}
      {!data && !error && <p>Counting…</p>}
      {data && (
        <>
          <p>The right answers for 40 requirements from 8 made-up solicitations were written before the matching code. The rules were fixed on 4 of them. These figures are from this run on the other {data.solicitations}: {data.requirements} requirements.</p>
          <ul>
            {line("Named somebody who has not done it", data.faults.named_wrong)}
            {line("Missed somebody who has", data.faults.missed)}
            {line("Said “nobody” although somebody has", data.faults.nobody_but_somebody)}
            {line("Named somebody where the truth is nobody", data.faults.somebody_but_nobody)}
          </ul>
          <p><strong>Same facts, looked up in the whole profile and not in one job:</strong> {data.whole_profile.length} of {data.requirements} requirements would name somebody who never did it.</p>
          <ul>{data.whole_profile.map((x) => <li key={x}><small>{x}</small></li>)}</ul>
          <p><strong>Right jobs among the first 30 of the search order</strong> (of {data.right_jobs}):</p>
          <div className="tablebox"><table><tbody>
            <tr><th>by keywords</th><td>{data.first_30.keywords}</td></tr>
            <tr><th>by meaning</th><td>{data.first_30.meaning}</td></tr>
            <tr><th>both together</th><td>{data.first_30.both}</td></tr>
          </tbody></table></div>
        </>
      )}
    </details>
  );
}

function App() {
  const [start, setStart] = useState(null);
  const [amendment, setAmendment] = useState(0);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [drafts, setDrafts] = useState({});
  const [open, setOpen] = useState({});
  const [tour, setTour] = useState(0);
  const [text, setText] = useState(null);
  const [round, setRound] = useState(0);
  const dialog = useRef(null);
  const results = useRef(null);
  const latest = useRef(0);

  useEffect(() => { get("/api/start").then(setStart, (e) => setError(e.message)); }, []);
  useEffect(() => { if (text) dialog.current.showModal(); }, [text]);

  const find = async (choice = amendment, scroll = true) => {
    const mine = ++latest.current;
    setBusy(true);
    setError("");
    try {
      const data = await get(`/api/run?amendment=${choice}`);
      if (mine !== latest.current) return;
      setResult(data);
      if (scroll) setTour((t) => (t === 1 ? 2 : t));
      if (scroll) requestAnimationFrame(() => results.current?.scrollIntoView({ behavior: "smooth" }));
    } catch (e) {
      setError(`${e.message} Press “Find the experts” again.`);
    } finally {
      if (mine === latest.current) setBusy(false);
    }
  };
  const choose = (choice) => {
    setAmendment(choice);
    if (result) find(choice);
  };
  const draft = async (req, person) => {
    try {
      const data = await get(`/api/invite?amendment=${result.amendment}&requirement=${req.number}&person=${person.id}`);
      setDrafts((d) => ({ ...d, [`${req.number}:${person.id}`]: { text: data.text, quote: req.quote, person: person.id, name: person.name } }));
    } catch (e) {
      setError(e.message);
    }
  };
  const step = async (n) => {
    setTour(n);
    if (n > 1 && !result) await find(amendment, false);
    if (n === 3) setOpen((o) => ({ ...o, 1: true }));
    const target = n === 4 || n === 1 ? ".choices" : n === 2 ? ".results" : "details.card";
    setTimeout(() => document.querySelector(target)?.scrollIntoView({ behavior: "smooth" }), 60);
  };
  const reset = () => {
    latest.current++;
    setAmendment(0); setResult(null); setBusy(false); setError(""); setDrafts({}); setOpen({}); setTour(0);
    setRound((r) => r + 1);
    window.scrollTo(0, 0);
  };

  const openReqs = result ? result.requirements.filter((r) => !r.covered) : [];
  const covered = result ? result.requirements.filter((r) => r.covered) : [];
  return (
    <main>
      <h1>Who has really done what this contract asks for?</h1>
      <p>The button reads a government request for bids (a solicitation), takes out what each key person must have done, and finds the experts who did it, with the sentence that proves it.</p>
      <p className="soft">Made-up agency, solicitation and people. Nothing is sent.</p>
      <p className="soft">
        The request: move a health agency’s records off a mainframe (a large, old computer), and name five key people (leads for the move, security, help desk, data and accessibility). You lead a bid and search 60 made-up experts, who each describe their past jobs. Today is {start?.today ?? "Monday, January 4, 2027"}; bids are due January 28.{" "}
        <button className="link" onClick={() => get(`/api/solicitation?amendment=${amendment}`).then(setText, (e) => setError(e.message))}>Read the solicitation</button>
      </p>
      <fieldset className="choices">
        <legend>Which text of the request? An amendment is the agency’s change; each stands alone.</legend>
        {CHOICES.map(([name, what], i) => (
          <label key={name}>
            <input type="radio" name="amendment" checked={amendment === i} onChange={() => choose(i)} />
            <span><strong>{name}</strong>: {what}</span>
          </label>
        ))}
      </fieldset>
      <div className="actions">
        <button className="primary" disabled={busy} onClick={() => find()}>{busy ? "Looking…" : "Find the experts"}</button>
        <button className="link" onClick={() => step(1)}>Take the tour</button>
        <button className="link" onClick={reset}>Start over</button>
      </div>
      {error && <p role="alert"><strong>{error}</strong></p>}

      {result && (
        <div className="results" ref={results} key={round}>
          <h2 aria-live="polite">{result.headline}</h2>
          {openReqs.map((r) => <Gap key={r.number} req={r} amendment={result.amendment} drafts={drafts} onDraft={draft} />)}
          <p className="soft">Looked through all {result.looked_through} jobs. One job must meet every condition; years may add up across jobs that each do.</p>
          <p className="soft">No score for a person: all conditions met or not. Then the more recent job first.</p>
          {covered.map((r) => (
            <Row key={r.number} req={r} amendment={result.amendment} drafts={drafts} onDraft={draft}
              open={!!open[r.number]} setOpen={(v) => setOpen((o) => ({ ...o, [r.number]: v }))} />
          ))}
          <Count />
          <p className="soft">Read beforehand by a Claude model; search, years, graph and decision run now. An amendment needs no new reading of the jobs.</p>
        </div>
      )}

      {text && (
        <dialog ref={dialog} onClose={() => setText(null)} aria-label="The solicitation">
          <form method="dialog"><button>Close</button></form>
          {text.change && <Change change={text.change} amendment={amendment} />}
          <pre>{text.text}</pre>
        </dialog>
      )}
      {tour > 0 && (
        <div className="tour" role="region" aria-label="Tour">
          <p><strong>Step {tour} of {TOUR.length}.</strong> {TOUR[tour - 1]}</p>
          <div className="actions">
            {tour < TOUR.length
              ? <><button onClick={() => step(tour + 1)}>Next</button><button className="link" onClick={() => setTour(0)}>Close</button></>
              : <button onClick={() => setTour(0)}>Close the tour</button>}
          </div>
        </div>
      )}
    </main>
  );
}

createRoot(document.getElementById("root")).render(<App />);
