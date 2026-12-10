import { useEffect, useState, type ReactNode } from "react";
import { createRoot } from "react-dom/client";

const session = Math.random().toString(36).slice(2);

async function gql<T>(query: string, variables: object = {}): Promise<T> {
  const res = await fetch("/graphql", {
    method: "POST",
    headers: { "content-type": "application/json", "x-session": session },
    body: JSON.stringify({ query, variables }),
  });
  const body = await res.json();
  if (body.errors) throw new Error(body.errors[0].message);
  return body.data;
}

type Hook = { hook: string; label: string; ads: number; spend: number; hookRate: number; ctr: number; roas: number; low: number; high: number; verdict: string; adIds: string[] };
type Ad = { id: string; platform: string; line: string; spend: number; revenue: number; hook: string; evidence: string };
type Play = { id: string; rule: string; why: string; status: string };
type Eval = { hook: string; total: number; right: number; wrong: number; abstained: number };
type Explanation = { text: string; advice: string; source: string; rejected: string };
type Tagged = { label: string; by: string; note: string; evidence: string; history: { verdict: string; roas: number } | null };

const FAKE = "Offer hooks win with a ROAS of 6.4, so put the whole budget there.";

const Badge = ({ v }: { v: string }) => <span className={`badge ${v.replace(/ /g, "-")}`}>{v}</span>;

function Table({ head, children }: { head: string[]; children: ReactNode }) {
  return (
    <div className="scroll">
      <table>
        <thead><tr>{head.map((h) => <th key={h}>{h}</th>)}</tr></thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  );
}

function App() {
  const [data, setData] = useState<{ hooks: Hook[]; ads: Ad[]; playbook: Play[]; evaluation: Eval[] }>();
  const [open, setOpen] = useState("");
  const [why, setWhy] = useState<Explanation>();
  const [line, setLine] = useState("Sick of waking up thirsty at 4am?");
  const [tagged, setTagged] = useState<Tagged>();
  const [check, setCheck] = useState<{ ok: boolean; reason: string }>();
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  const run = async (name: string, fn: () => Promise<void>) => {
    setBusy(name);
    setError("");
    try { await fn(); } catch (e) { setError((e as Error).message); }
    setBusy("");
  };

  useEffect(() => {
    run("load", async () =>
      setData(await gql(`{ hooks { hook label ads spend hookRate ctr roas low high verdict adIds }
        ads { id platform line spend revenue hook evidence }
        playbook { id rule why status }
        evaluation { hook total right wrong abstained } }`)),
    );
  }, []);

  if (!data) return <main><h1>Ad creative hook analyst</h1><p>{error || "Loading…"}</p></main>;

  return (
    <main>
      <h1>Ad creative hook analyst</h1>
      <p>Which opening lines are making money? An agent tags each ad's hook, code works out which hooks win, and you decide what goes in the team playbook.</p>
      <p className="muted">{data.ads.length} synthetic ads for a made-up drink brand. No real ad data. <a href="https://github.com/MarcBittner/ai-portfolio/tree/main/projects/ad-creative-hook-analyst">Code and design notes</a></p>
      {error && <p className="out bad">{error}</p>}

      <section>
        <h2>1. What is winning</h2>
        <Table head={["Hook", "Verdict", "Return on ad spend", "Hook rate", "Click rate", "Ads", "Spend"]}>
          {data.hooks.map((h) => (
            <tr key={h.hook}>
              <td><button className="ghost" onClick={() => setOpen(open === h.hook ? "" : h.hook)}>{h.label}</button></td>
              <td><Badge v={h.verdict} /></td>
              <td>{h.roas}</td><td>{h.hookRate}%</td><td>{h.ctr}%</td><td>{h.ads}</td><td>${h.spend.toLocaleString("en-US")}</td>
            </tr>
          ))}
        </Table>
        <p className="muted">Click a hook to see its ads. "Winning" means the whole 90% range of its lead over the other ads is above zero. Under 4 ads or $2,000 of spend, no call is made.</p>
        {open && (
          <Table head={["Ad", "Platform", "Opening line", "Tagged because"]}>
            {data.ads.filter((a) => data.hooks.find((h) => h.hook === open)?.adIds.includes(a.id)).map((a) => (
              <tr key={a.id}><td>{a.id}</td><td>{a.platform}</td><td className="wrap">{a.line}</td><td className="muted">“{a.evidence}”</td></tr>
            ))}
          </Table>
        )}
      </section>

      <section>
        <h2>2. Ask the strategist why</h2>
        <div className="row">
          <button disabled={busy === "why"} onClick={() => run("why", async () => setWhy((await gql<{ explain: Explanation }>("mutation { explain { text advice source rejected } }")).explain))}>
            {busy === "why" ? "Thinking (can take a minute)…" : "Explain the winners"}
          </button>
          <button className="ghost" onClick={() => run("check", async () => setCheck((await gql<{ check: { ok: boolean; reason: string } }>("mutation($t: String!) { check(text: $t) { ok reason } }", { t: FAKE })).check))}>
            Try to slip in a made-up number
          </button>
        </div>
        {why && (
          <div className="out" data-testid="why">
            <p>{why.text}</p>
            {why.advice && <p><strong>Why, and what to try next:</strong> {why.advice}</p>}
            {why.rejected && <p><strong>{why.rejected}</strong></p>}
            <p className="muted">{why.source}</p>
          </div>
        )}
        {check && (
          <div className={`out ${check.ok ? "" : "bad"}`} data-testid="check">
            <p>Planted draft: “{FAKE}”</p>
            <p><strong>{check.ok ? "Passed" : `Blocked: ${check.reason}.`}</strong></p>
          </div>
        )}
      </section>

      <section>
        <h2>3. Check a new opening line</h2>
        <div className="row">
          <input aria-label="Opening line" value={line} maxLength={200} onChange={(e) => setLine(e.target.value)} />
          <button disabled={busy === "tag"} onClick={() => run("tag", async () => setTagged((await gql<{ tag: Tagged }>("mutation($l: String!) { tag(line: $l) { label by note evidence history { verdict roas } } }", { l: line })).tag))}>
            {busy === "tag" ? "Tagging…" : "Tag it"}
          </button>
        </div>
        {tagged && (
          <div className="out" data-testid="tagged">
            <p><strong>{tagged.label}</strong> <span className="muted">by {tagged.by}: {tagged.note}</span></p>
            {tagged.history && <p>Ads like this so far: <Badge v={tagged.history.verdict} /> return on ad spend {tagged.history.roas}.</p>}
          </div>
        )}
      </section>

      <section>
        <h2>4. Team playbook</h2>
        <p className="muted">The agent proposes; nothing is remembered until you approve it. Approved rules are given to the strategist next time.</p>
        <Table head={["Proposed rule", "Why", "Your call"]}>
          {data.playbook.map((p) => (
            <tr key={p.id}>
              <td className="wrap">{p.rule}</td>
              <td className="wrap muted">{p.why}</td>
              <td>
                {p.status === "proposed" ? (
                  <span className="row">
                    {[true, false].map((ok) => (
                      <button key={String(ok)} className={ok ? "" : "ghost"} onClick={() => run("decide", async () => {
                        const { decide } = await gql<{ decide: Play[] }>("mutation($i: ID!, $a: Boolean!) { decide(id: $i, approve: $a) { id rule why status } }", { i: p.id, a: ok });
                        setData({ ...data, playbook: decide });
                      })}>{ok ? "Approve" : "Reject"}</button>
                    ))}
                  </span>
                ) : <Badge v={p.status} />}
              </td>
            </tr>
          ))}
        </Table>
      </section>

      <section>
        <h2>5. How well the tagger does</h2>
        <p className="muted">Rules only, on {data.evaluation.reduce((t, r) => t + r.total, 0)} lines that are not in the ad data. When no rule fits it says "unclear" and asks the model, instead of guessing.</p>
        <Table head={["Hook", "Right", "Wrong", "Left unclear", "Lines"]}>
          {data.evaluation.map((r) => <tr key={r.hook}><td>{r.hook}</td><td>{r.right}</td><td>{r.wrong}</td><td>{r.abstained}</td><td>{r.total}</td></tr>)}
        </Table>
      </section>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
