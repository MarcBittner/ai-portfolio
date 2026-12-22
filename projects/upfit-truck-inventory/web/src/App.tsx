import { useCallback, useEffect, useState } from "react";
import { call, type Catalog, type Draft, type FeedEntry, type Match, type Review, type SearchResult } from "./api";

const n = (value: number) => value.toLocaleString("en-US");
const TABS = ["Find a truck", "Upfitter feed", "Agent change review"] as const;

export default function App() {
  const [tab, setTab] = useState<(typeof TABS)[number]>(TABS[0]);
  const [catalog, setCatalog] = useState<Catalog>();
  const [error, setError] = useState("");
  const [round, setRound] = useState(0);

  const reload = useCallback(async () => setCatalog((await call<Catalog>("/api/v1/catalog")).data), []);
  const guard = useCallback((work: () => Promise<unknown>) => {
    setError("");
    work().catch((e: Error) => setError(e.message));
  }, []);
  useEffect(() => guard(reload), [guard, reload, round]);

  const reset = () => guard(async () => {
    await call("/api/v1/reset", undefined, "POST");
    setRound((r) => r + 1);
  });

  return (
    <main>
      <header>
        <h1>Work truck inventory: chassis and upfit</h1>
        <p>One record per truck, shared by the chassis maker, the upfitter, the dealer and the fleet buyer. All data is invented.</p>
      </header>
      <nav>
        {TABS.map((t) => (
          <button key={t} className={t === tab ? "tab on" : "tab"} onClick={() => setTab(t)}>{t}</button>
        ))}
        <button className="tab reset" onClick={reset}>Reset sample data</button>
      </nav>
      {error && <p className="bad" role="alert">{error}</p>}
      {catalog && tab === "Find a truck" && <Find key={round} catalog={catalog} guard={guard} reload={reload} />}
      {catalog && tab === "Upfitter feed" && <Feed key={round} catalog={catalog} guard={guard} reload={reload} />}
      {catalog && tab === "Agent change review" && <Changes key={round} guard={guard} />}
    </main>
  );
}

type Props = { catalog: Catalog; guard: (work: () => Promise<unknown>) => void; reload: () => Promise<void> };

function Find({ catalog, guard, reload }: Props) {
  const types = [...new Set(catalog.bodies.map((b) => b.type))];
  const [type, setType] = useState("Service body");
  const [payload, setPayload] = useState(4000);
  const [result, setResult] = useState<SearchResult>();
  const [notes, setNotes] = useState<{ ok: boolean; text: string }[]>([]);
  const [draft, setDraft] = useState<Draft & { stock: string }>();
  const [drafting, setDrafting] = useState("");

  const search = async () => {
    const q = new URLSearchParams({ bodyType: type, minPayloadLb: String(Math.max(0, Math.min(40000, Math.round(payload) || 0))) });
    setResult((await call<SearchResult>(`/api/v1/search?${q}`)).data);
  };
  useEffect(() => guard(search), []); // eslint-disable-line react-hooks/exhaustive-deps

  const reserve = (m: Match, buyers: string[]) => guard(async () => {
    const replies = await Promise.all(buyers.map((buyer) =>
      call<{ detail: string }>(`/api/v1/trucks/${m.stock}/reservations`, { buyer, expectedVersion: m.version })));
    setNotes(replies.map((r, i) => ({ ok: r.status === 201, text: `${buyers[i]}: ${r.status} ${r.data.detail}` })));
    await reload();
    await search();
  });

  const listing = (m: Match) => guard(async () => {
    setDrafting(m.stock);
    setDraft(undefined);
    try {
      const reply = await call<Draft>(`/api/v1/trucks/${m.stock}/listing?bodyCode=${m.bodyCode}`, undefined, "POST");
      setDraft({ ...reply.data, stock: m.stock });
    } finally {
      setDrafting("");
    }
  });

  return (
    <section>
      <form onSubmit={(e) => { e.preventDefault(); setNotes([]); guard(search); }}>
        <label>Body
          <select value={type} onChange={(e) => setType(e.target.value)}>
            {types.map((t) => <option key={t}>{t}</option>)}
          </select>
        </label>
        <label>Payload needed (lb)
          <input type="number" min={0} max={40000} step={500} value={payload} onChange={(e) => setPayload(Number(e.target.value))} />
        </label>
        <button type="submit">Find trucks</button>
      </form>
      {notes.map((note) => <p key={note.text} className={note.ok ? "good" : "bad"} role="status">{note.text}</p>)}
      {result && (
        <>
          <h2>{result.matches.length} trucks match <small>{result.cached ? "from cache" : "read from the store"}</small></h2>
          <div className="scroll">
            <table>
              <thead><tr><th>Stock</th><th>Truck</th><th>Availability</th><th>Payload</th><th>Price</th><th>Dealer</th><th></th></tr></thead>
              <tbody>
                {result.matches.map((m) => (
                  <tr key={m.stock}>
                    <td>{m.stock}</td>
                    <td>{m.model}<small>{m.body} by {m.upfitter}</small></td>
                    <td><span className={m.availability === "Ready now" ? "pill good" : "pill"}>{m.availability}</span></td>
                    <td>{n(m.payloadLb)} lb</td>
                    <td>${n(m.price)}</td>
                    <td>{m.dealer}<small>{m.city}</small></td>
                    <td>
                      <div className="actions">
                        <button onClick={() => reserve(m, ["City Water Dept"])}>Reserve</button>
                        <button className="quiet" onClick={() => reserve(m, ["City Water Dept", "Metro Electric"])}>Two buyers at once</button>
                        <button className="quiet" disabled={drafting !== ""} onClick={() => listing(m)}>
                          {drafting === m.stock ? "Writing..." : "Write listing"}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {draft && (
            <article>
              <h3>Listing for {draft.stock} <span className="pill">{draft.source}</span></h3>
              <p>{draft.text}</p>
              <small>{draft.note}</small>
            </article>
          )}
          <h2>Why the others do not match</h2>
          <div className="scroll">
            <table>
              <tbody>
                {result.misses.map((m) => <tr key={m.stock}><td>{m.stock}</td><td>{m.model}</td><td>{m.reason}</td></tr>)}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}

const MESSAGES = [
  { label: "Upfitter finishes NL-5508", event: { eventId: "PTE-7001", stock: "NL-5508", sequence: 3, stage: "Ready", bodyCode: "SVC-132" } },
  { label: "Send that message again", event: { eventId: "PTE-7001", stock: "NL-5508", sequence: 3, stage: "Ready", bodyCode: "SVC-132" } },
  { label: "A late, older message", event: { eventId: "PTE-6990", stock: "NL-5508", sequence: 1, stage: "At upfitter", bodyCode: "SVC-132" } },
  { label: "A body that does not fit", event: { eventId: "PTE-7002", stock: "NL-4502", sequence: 1, stage: "At upfitter", bodyCode: "BOX-16" } },
];

function Feed({ catalog, guard, reload }: Props) {
  const [feed, setFeed] = useState<FeedEntry[]>([]);
  const load = async () => setFeed((await call<FeedEntry[]>("/api/v1/upfitter-events")).data);
  useEffect(() => guard(load), []); // eslint-disable-line react-hooks/exhaustive-deps

  const send = (event: unknown) => guard(async () => {
    await call("/api/v1/upfitter-events", event);
    await load();
    await reload();
  });

  return (
    <section>
      <p>Upfitters report progress by message. Messages arrive twice, out of order or wrong. Try each.</p>
      <div className="buttons">
        {MESSAGES.map((m) => <button key={m.label} onClick={() => send(m.event)}>{m.label}</button>)}
      </div>
      <h2>Messages received</h2>
      <div className="scroll">
        <table>
          <thead><tr><th>Message</th><th>Stock</th><th>Update no.</th><th>Result</th><th>What happened</th></tr></thead>
          <tbody>
            {feed.length === 0 && <tr><td colSpan={5}>No messages yet.</td></tr>}
            {feed.map((f, i) => (
              <tr key={feed.length - i}>
                <td>{f.eventId}</td><td>{f.stock}</td><td>{f.sequence}</td>
                <td><span className={f.outcome === "Applied" ? "pill good" : f.outcome === "Rejected" ? "pill bad" : "pill"}>{f.outcome}</span></td>
                <td>{f.detail}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <h2>Trucks</h2>
      <div className="scroll">
        <table>
          <thead><tr><th>Stock</th><th>Truck</th><th>Stage</th><th>Body</th><th>GVWR</th><th>Cab-to-axle</th><th>Reserved by</th></tr></thead>
          <tbody>
            {catalog.trucks.map((t) => (
              <tr key={t.chassis.stock}>
                <td>{t.chassis.stock}</td><td>{t.chassis.model}</td><td>{t.stage}</td>
                <td>{catalog.bodies.find((b) => b.code === t.bodyCode)?.name ?? "None"}</td>
                <td>{n(t.chassis.gvwrLb)} lb</td><td>{t.chassis.cabToAxleIn} in</td><td>{t.reservedBy ?? ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

const PROPOSALS = [
  { title: "Show more matches: allow 6 in. of cab-to-axle slack", caToleranceIn: 6, countBodyWeight: true, crewAndFuelLb: 500 },
  { title: "Simplify payload: stop subtracting body weight", caToleranceIn: 0, countBodyWeight: false, crewAndFuelLb: 500 },
  { title: "Raise the crew and fuel allowance to 525 lb", caToleranceIn: 0, countBodyWeight: true, crewAndFuelLb: 525 },
];

function Changes({ guard }: { guard: Props["guard"] }) {
  const [picked, setPicked] = useState("");
  const [review, setReview] = useState<Review>();
  const yes = (fits: boolean) => (fits ? "Fits" : "Does not fit");

  const run = ({ title, ...rules }: (typeof PROPOSALS)[number]) => guard(async () => {
    setPicked(title);
    setReview((await call<Review>("/api/v1/rule-reviews", rules)).data);
  });

  return (
    <section>
      <p>A coding agent proposes a change to the fit rules. Before a person reviews the code, the change is run against answers an upfitter has signed off and against the trucks in stock. The live rules stay as they are.</p>
      <div className="buttons">
        {PROPOSALS.map((p) => <button key={p.title} onClick={() => run(p)}>{p.title}</button>)}
      </div>
      {review && (
        <>
          <h2>{picked}: <span className={review.verdict === "Passes" ? "pill good" : "pill bad"}>{review.verdict === "Passes" ? "Passes, ready for human review" : "Blocked"}</span></h2>
          <div className="scroll">
            <table>
              <thead><tr><th>Signed-off case</th><th>Expected</th><th>With the change</th><th>Check</th></tr></thead>
              <tbody>
                {review.golden.map((g) => (
                  <tr key={g.case}>
                    <td>{g.case}</td><td>{yes(g.expected)}</td><td>{yes(g.got)}</td>
                    <td><span className={g.passed ? "pill good" : "pill bad"}>{g.passed ? "Same" : "Changed"}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <h2>
            On the trucks in stock: {review.flips.filter((f) => f.before !== f.after).length} change fit,{" "}
            {review.flips.filter((f) => f.before === f.after).length} show a different payload
          </h2>
          {review.flips.length > 0 && (
            <div className="scroll">
              <table>
                <thead><tr><th>Stock</th><th>Body</th><th>Now</th><th>With the change</th><th>Payload now</th><th>Payload after</th></tr></thead>
                <tbody>
                  {review.flips.slice(0, 8).map((f) => (
                    <tr key={f.stock + f.body}>
                      <td>{f.stock}</td><td>{f.body}</td><td>{yes(f.before)}</td><td>{yes(f.after)}</td>
                      <td>{n(f.payloadBeforeLb)} lb</td><td>{n(f.payloadAfterLb)} lb</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {review.flips.length > 8 && <p>The first 8 of {review.flips.length} are shown, fit changes first.</p>}
        </>
      )}
    </section>
  );
}
