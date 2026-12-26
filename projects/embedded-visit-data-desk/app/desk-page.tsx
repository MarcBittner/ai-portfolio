"use client";

import { useEffect, useRef, useState } from "react";
import type { Desk, PatientView } from "@/lib/desk";
import { replyToClient } from "@/lib/reply";
import { CATEGORIES, FIELDS, ROADS, USES, judge, launch, roadReason, tally, type Ask, type Category, type Verdict } from "@/lib/rules";
import { APPS, SAMPLES, type App } from "@/lib/sample";

const MARK: Record<Verdict, { sign: string; label: string }> = {
  leak: { sign: "✕", label: "Goes out, but must not" },
  excess: { sign: "↑", label: "Sent, but more than the job needs" },
  sent: { sign: "↑", label: "Sent to the client's server" },
  shown: { sign: "▣", label: "Shown in the care card" },
  held: { sign: "–", label: "Held back" },
  none: { sign: "·", label: "Nothing on record" },
};
const RESULT: Record<string, string> = { stored: "stored it", repeat: "had it already", older: "refused it: older than what it holds" };
const OUTCOME: Record<string, string> = { started: "still on its way", unknown: "no answer, may have arrived", delivered: "confirmed", refused: "refused, not stored" };

const first = (p: { name: string }) => p.name.split(" ")[0];
const day = (iso: string) => new Date(iso).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });
const nameOf = (key: string) => (key === "program.action" ? "program instruction" : key === "nudge" ? "nudge" : key in FIELDS ? FIELDS[key as keyof typeof FIELDS].label.toLowerCase() : key);
const list = (keys: string[]) => keys.map(nameOf).join(", ");

type Kept = { born: string; message: string; asks: Ask[] };
const slot = (app: App) => `visit-desk:${app}`;
function kept(app: App): Kept | null {
  try {
    return JSON.parse(localStorage.getItem(slot(app)) ?? "null");
  } catch {
    return null;
  }
}
function keep(desk: Desk) {
  try {
    localStorage.setItem(slot(desk.app), JSON.stringify({ born: desk.born, message: desk.message, asks: desk.asks } satisfies Kept));
  } catch {
    // A browser that stores nothing only loses the offer to put the request back.
  }
}

export function DeskPage({ first: start, patient: wanted }: { first: Desk; patient: string }) {
  const [desk, setDesk] = useState(start);
  const [who, setWho] = useState(start.patients.some((p) => p.id === wanted) ? wanted : start.patients[0].id);
  const [message, setMessage] = useState(start.message);
  const [busy, setBusy] = useState("");
  const [note, setNote] = useState<{ text: string; bad: boolean; from: string } | null>(null);
  const [lost, setLost] = useState<Kept | null>(null);
  const running = useRef(false);

  useEffect(() => {
    const old = kept(start.app);
    if (old && old.born !== start.born && Array.isArray(old.asks) && (old.message !== start.message || JSON.stringify(old.asks) !== JSON.stringify(start.asks))) setLost(old);
    else keep(start);
  }, [start]);

  async function run(from: string, body: Record<string, unknown>) {
    if (running.current) return;
    running.current = true;
    setBusy(String(body.do));
    try {
      const res = await fetch("/api/desk", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ app: desk.app, ...body }), signal: AbortSignal.timeout(40_000) });
      const got = (await res.json()) as { desk?: Desk; notice?: string; error?: string };
      if (got.desk) {
        if (body.do === "reset") for (const a of Object.keys(APPS) as App[]) localStorage.removeItem(slot(a));
        setDesk(got.desk);
        keep(got.desk);
        if (body.do === "reset" || body.do === "restore") setMessage(got.desk.message);
        if (body.do === "reset") setWho(got.desk.patients[0].id);
        if (body.do !== "receiver" && body.do !== "line") setLost(null);
      }
      setNote(got.error ? { text: got.error, bad: true, from } : got.notice ? { text: got.notice, bad: !res.ok, from } : null);
    } catch {
      setNote({ text: "The desk did not answer. Check the connection and try again.", bad: true, from });
    } finally {
      running.current = false;
      setBusy("");
    }
  }
  function pick(id: string) {
    setWho(id);
    setNote(null);
    history.replaceState(null, "", `?app=${desk.app}&patient=${id}`);
  }

  /** The marked step of the guide does what the button of that name does, and shows where. */
  async function step(i: number) {
    if (i === 0) return run("verdict", { do: "safe" });
    document.getElementById("send")?.scrollIntoView({ block: "center" });
    await run("patient", { patient: p.id, do: ["send", "withdraw", "send", "arrive"][i - 1] });
  }

  const now = new Date(desk.now);
  const t = tally(desk.asks, desk.patients, now);
  const p = desk.patients.find((x) => x.id === who) ?? desk.patients[0];
  const unchecked = desk.asks.some((a) => a.road === "post");
  const open = desk.patients.filter((x) => x.state === "correction" || x.state === "open_risk");
  const gate = launch(desk.asks, desk.patients, now, desk.receiver, open.length);
  const [head, why] = {
    empty: ["The wish list is empty.", "Add a wish or read a request below."],
    unchecked: [
      t.leaks ? `Do not switch this on. ${t.leaks} of ${t.values} values must not go out.` : "Do not switch this on. A wish goes out unchecked.",
      `${t.leaks ? `${t.people} of ${desk.patients.length} patients are affected.` : "Today's patients all allow it. The next one may not."} The visit is posted to the client's server and nobody checks the permission.`,
    ],
    late_message: ["Do not switch this on yet. The client's server takes late messages.", "It only skips repeats. A request that hangs could bring back what a patient has withdrawn. Ask the client to keep the highest message number."],
    correction: [`Not settled. The client may hold data that ${open.length === 1 ? `${first(open[0])} does` : `${open.length} patients do`} not allow.`, `Send the correction for ${open.map(first).join(", ")}.`],
    ready: ["Safe to switch on. What goes out is checked against each permission.", `${t.excess ? `${t.excess} values are allowed, but more than the job needs. ` : ""}Now try what breaks it later: a request that hangs while the patient withdraws.`],
  }[gate];
  const said = (from: string) =>
    note?.from === from ? (
      <p className={note.bad ? "say bad" : "say"} role="status">
        {note.text}
      </p>
    ) : null;

  return (
    <>
      <header className="top">
        <div>
          <h1>What may a doctor visit send back into the client&apos;s app?</h1>
          <p>For engineers who embed doctor visits in other companies&apos; health apps. The client lists the visit data it wants. This desk checks each wish against what the patient signed, and keeps health data (PHI) off the client&apos;s server where the job does not need it.</p>
        </div>
        <button onClick={() => run("top", { do: "reset" })} disabled={!!busy}>Reset sample data</button>
      </header>
      {said("top")}
      <nav className="apps" aria-label="Client apps">
        {/* Plain links: the router would show its old copy of a desk on "back". */}
        {(Object.keys(APPS) as App[]).map((a) => (
          <a key={a} href={`/?app=${a}`} aria-current={a === desk.app ? "page" : undefined}>{APPS[a]}</a>
        ))}
        <span>Three invented clients. All patients are invented.</span>
      </nav>

      {lost && (
        <div className="lost" role="status">
          <span>The desk was restarted and shows its sample again. This browser still has your request.</span>
          <button onClick={() => run("verdict", { do: "restore", message: lost.message, asks: lost.asks })} disabled={!!busy}>Put my request back</button>
        </div>
      )}

      <section className={gate === "ready" ? "verdict go" : "verdict stop"} aria-live="polite">
        <div>
          <h2>{head}</h2>
          <p>{why}</p>
        </div>
        <div className="row">
          {gate === "unchecked" ? (
            <button className="primary" onClick={() => run("verdict", { do: "safe" })} disabled={!!busy}>Use the safe plan</button>
          ) : (
            <button onClick={() => run("verdict", { do: "asked" })} disabled={!!busy || !desk.asks.length}>Back to the client&apos;s request</button>
          )}
        </div>
      </section>
      {said("verdict")}

      <Guide safe={!unchecked && desk.asks.length > 0} p={p} busy={!!busy} go={step} />

      <main>
        <div className="col">
          <section className="card" aria-labelledby="wishes">
            <h2 id="wishes">The wishes and how each one travels</h2>
            <ul className="legend">
              {(["leak", "sent", "excess", "shown", "held", "none"] as Verdict[]).map((v) => (
                <li key={v}><i className={`mark ${v}`} aria-hidden>{MARK[v].sign}</i>{MARK[v].label}</li>
              ))}
            </ul>
            <div className="scroll">
              <table className="wishes">
                <thead>
                  <tr>
                    <th scope="col">What the client wants, and what for</th>
                    <th scope="col">How it travels</th>
                    {desk.patients.map((x) => (
                      <th key={x.id} scope="col" className={x.id === p.id ? "who on" : "who"}>
                        <button onClick={() => pick(x.id)} aria-pressed={x.id === p.id}>{first(x)}</button>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {desk.asks.map((a, i) => (
                    <Row key={i} ask={a} pos={i} desk={desk} now={now} served={t.served[i]} chosen={p.id} pick={pick} busy={!!busy} run={(b) => run("wishes", b)} />
                  ))}
                </tbody>
              </table>
            </div>
            <div className="row">
              <button onClick={() => run("wishes", { do: "add" })} disabled={!!busy}>Add a wish</button>
            </div>
            {said("wishes")}
          </section>

          <section className="card" aria-labelledby="request">
            <h2 id="request">The client&apos;s request</h2>
            <p className="soft">Paste your own. It should hold no patient data.</p>
            <textarea aria-label="The client's request" value={message} rows={7} onChange={(e) => setMessage(e.target.value)} />
            <div className="row">
              <button onClick={() => run("request", { do: "read", message })} disabled={!!busy}>{busy === "read" ? "Reading…" : "Read the request"}</button>
              <span className="soft">
                {desk.readBy === "sample" ? "The sample was read by word rules, not by a model." : desk.readBy === "model" ? "Read by the model. Each wish quotes the client's own words." : desk.readBy === "restored" ? "Put back from this browser." : "Read by word rules, not by a model."} {desk.readNote}
              </span>
            </div>
            {said("request")}
          </section>

          <Reply asks={desk.asks} />
        </div>

        <PatientPanel desk={desk} p={p} now={now} busy={busy} run={(b) => run("patient", { patient: p.id, ...b })} said={said("patient")} pick={pick} />
      </main>
      <footer>The rules are a starting point for a privacy review, not legal advice. Each browser has a desk of its own.</footer>
    </>
  );
}

function Guide({ safe, p, busy, go }: { safe: boolean; p: PatientView; busy: boolean; go: (step: number) => void }) {
  const last = p.attempts.at(-1);
  const out = p.attempts.some((a) => a.outcome === "unknown" || a.outcome === "delivered");
  const back = !!p.withdrawnAt && last?.outcome === "delivered" && Object.keys(last.data).length === 0;
  const steps: [string, string, boolean][] = [
    ["Use the safe plan", "each wish is checked first", safe],
    ["Send the update", `${first(p)}'s visit goes to the client`, safe && out],
    ["Patient withdraws permission", "but the data may be out already", out && !!p.withdrawnAt],
    ["Send the correction", "the client must drop it", back],
    ["Let the late request arrive", "the old data tries to come back", back && p.client.waiting === 0 && p.client.log.length > 1],
  ];
  const next = steps.findIndex((s) => !s[2]);
  return (
    <ol className="guide" aria-label="Try it in five clicks">
      {steps.map(([name, what, done], i) => (
        <li key={name} className={done ? "done" : i === next ? "next" : ""}>
          {i === next ? (
            <button onClick={() => go(i)} disabled={busy}><b>{name}</b><span>{what}</span></button>
          ) : (
            <div><b>{name}</b><span>{done ? "Done" : what}</span></div>
          )}
        </li>
      ))}
    </ol>
  );
}

function Row({ ask, pos, desk, now, served, chosen, pick, busy, run }: { ask: Ask; pos: number; desk: Desk; now: Date; served: [number, number]; chosen: string; pick: (id: string) => void; busy: boolean; run: (b: Record<string, unknown>) => void }) {
  const what = FIELDS[ask.field].label;
  return (
    <tr>
      <th scope="row" className="wish">
        <select aria-label={`Field of wish ${pos + 1}`} value={ask.field} disabled={busy} onChange={(e) => run({ do: "ask", pos, field: e.target.value })}>
          {Object.entries(FIELDS).map(([k, f]) => <option key={k} value={k}>{f.label}</option>)}
        </select>
        <select aria-label={`Purpose of wish ${pos + 1}`} value={ask.use} disabled={busy} onChange={(e) => run({ do: "ask", pos, use: e.target.value })}>
          {Object.entries(USES).map(([k, u]) => <option key={k} value={k}>{u}</option>)}
        </select>
        {ask.quote && <q title={ask.quote}>{ask.quote}</q>}
      </th>
      <td className="road">
        <select aria-label={`How wish ${pos + 1} travels`} value={ask.road} disabled={busy} onChange={(e) => run({ do: "ask", pos, road: e.target.value })}>
          {Object.entries(ROADS).map(([k, r]) => <option key={k} value={k}>{r}</option>)}
        </select>
        <small>{roadReason(ask)} {served[1] > 0 && <b>{ask.road === "post" ? `Wrong for ${served[1] - served[0]} of ${served[1]}.` : `Works for ${served[0]} of ${served[1]}.`}</b>}</small>
        <button className="link" onClick={() => run({ do: "remove", pos })} disabled={busy} aria-label={`Remove wish ${pos + 1}: ${what}`}>Remove</button>
      </td>
      {desk.patients.map((x) => {
        const j = judge(ask, x, now);
        const text = `${first(x)}: ${MARK[j.verdict].label}. ${j.why}`;
        return (
          <td key={x.id} className={x.id === chosen ? "cell on" : "cell"}>
            <button onClick={() => pick(x.id)} title={text} aria-label={text}>
              <i className={`mark ${j.verdict}`} aria-hidden>{MARK[j.verdict].sign}</i>
              <span aria-hidden>{first(x)}</span>
            </button>
          </td>
        );
      })}
    </tr>
  );
}

const STATE: Record<PatientView["state"], (p: PatientView) => { tone: string; head: string; text: string }> = {
  nothing: () => ({ tone: "calm", head: "Nothing to send.", text: "Nothing in this plan may go to the client for this patient now. The reasons are below." }),
  in_step: (p) => ({ tone: "good", head: "In step.", text: `${Object.keys(p.wouldHold).length ? "The client holds what this patient allows, and no more." : "The client confirmed that it dropped everything."}${p.checkedAt && p.checkedAt > (p.attempts.at(-1)?.at ?? "") ? " Last checked with the client's server." : ""}` }),
  due: (p) => ({ tone: "calm", head: "Update due.", text: p.attempts.at(-1)?.outcome === "unknown" ? "The last request got no answer. It may have arrived. A repeat uses the same message number." : "The client does not have the current state yet." }),
  correction: (p) => ({ tone: "alarm", head: "Correction due.", text: `The client may hold what this patient does not allow: ${list(p.wrong)}.` }),
  open_risk: (p) => ({ tone: "alarm", head: "Cannot be closed from here.", text: `The correction arrived, but an older request may still land and bring back: ${list(p.wrong)}. This receiver would store it. Check what the client holds, more than once.` }),
};

function PatientPanel({ desk, p, now, busy, run, said, pick }: { desk: Desk; p: PatientView; now: Date; busy: string; run: (b: Record<string, unknown>) => void; said: React.ReactNode; pick: (id: string) => void }) {
  const off = !!busy;
  const name = first(p);
  const gaveNone = !p.signedAt;
  const expired = !!p.expiresAt && now.getTime() > Date.parse(p.expiresAt);
  const live = !!p.signedAt && !p.withdrawnAt && !expired;
  const state = STATE[p.state](p);
  const cards = desk.asks.filter((a) => a.road === "card" && a.use === "show");
  const extra = Object.keys(p.client.data).filter((k) => !(k in p.wouldHold));
  const held = desk.asks.map((a) => ({ a, j: judge(a, p, now) }));
  return (
    <section className="card patient" id="patient" aria-labelledby="pname">
      <div className="phead">
        <h2 id="pname">{p.name}, from visit to client</h2>
        <label>Patient <select value={p.id} onChange={(e) => pick(e.target.value)}>{desk.patients.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
      </div>

      <h3>What {name} allows</h3>
      <p className="perm">
        {gaveNone ? "Never signed a permission." : p.withdrawnAt ? "Withdrew the permission." : expired ? `The permission ran out on ${day(p.expiresAt!)}.` : `Signed ${day(p.signedAt!)}, valid until ${day(p.expiresAt!)}.`}
        {p.substanceVisit && " This was a substance use visit."}
        {!p.doctorSigned && " The doctor has not signed the visit."}
      </p>
      <fieldset disabled={off || !live}>
        <legend className="hide">Parts of the permission</legend>
        {(Object.keys(CATEGORIES) as Category[]).map((c) => (
          <label key={c} className="tick">
            <input type="checkbox" checked={p.categories.includes(c)} onChange={(e) => run({ do: "categories", categories: e.target.checked ? [...p.categories, c] : p.categories.filter((x) => x !== c) })} />
            {CATEGORIES[c]}
          </label>
        ))}
      </fieldset>
      <div className="row">
        {live ? <button className="danger" onClick={() => run({ do: "withdraw" })} disabled={off}>Patient withdraws permission</button> : <button onClick={() => run({ do: "sign" })} disabled={off}>Patient signs permission</button>}
        {!p.doctorSigned && <button onClick={() => run({ do: "doctor" })} disabled={off}>Doctor signs the visit</button>}
      </div>

      <div className="two">
        <figure>
          <figcaption>{name}&apos;s phone</figcaption>
          <div className="phone">
            <div className="host"><b>{APPS[desk.app]}</b><span>{SAMPLES[desk.app].program}</span></div>
            <div className="carecard">
              <b>Care card</b>
              {cards.length ? (
                <dl>
                  {cards.map((a, i) => {
                    const j = judge(a, p, now);
                    const v = p.visit[a.field];
                    return (
                      <div key={i}>
                        <dt>{FIELDS[a.field].label}</dt>
                        <dd>{j.verdict === "shown" ? (a.field === "next_visit" ? day(String(v)) : v) : j.verdict === "none" ? "None" : "Your doctor is still writing this."}</dd>
                      </div>
                    );
                  })}
                </dl>
              ) : (
                <p>Empty. No wish uses it yet.</p>
              )}
              <small>Drawn by the care side. The client's server gets no copy.</small>
            </div>
          </div>
        </figure>
        <figure>
          <figcaption>The client&apos;s server</figcaption>
          <div className={extra.length ? "server alarm" : "server"}>
            <span>Holds now{p.client.number ? `, from message ${p.client.number}` : ""}</span>
            <pre>{Object.keys(p.client.data).length ? JSON.stringify(p.client.data, null, 1) : "nothing"}</pre>
            {extra.length > 0 && <strong>{live ? `Not allowed: ${list(extra)}` : `No valid permission for: ${list(extra)}`}</strong>}
            {p.client.waiting > 0 && <strong className="stuck">{p.client.waiting === 1 ? "1 request is" : `${p.client.waiting} requests are`} stuck on the way here</strong>}
            <span>Next message would say</span>
            <pre>{p.leaks ? "blocked until each wish is checked" : Object.keys(p.wouldHold).length ? JSON.stringify(p.wouldHold, null, 1) : "nothing"}</pre>
            <small>The demo looks inside. In real life you see this only when you ask.</small>
          </div>
        </figure>
      </div>

      <div id="send" className={`state ${state.tone}`} aria-live="polite"><b>{state.head}</b> {state.text}</div>
      <div className="row">
        <button className="primary" onClick={() => run({ do: "send" })} disabled={off}>{busy === "send" ? "Sending…" : p.state === "correction" ? "Send the correction" : "Send the update"}</button>
        {p.client.waiting > 0 && <button onClick={() => run({ do: "arrive" })} disabled={off}>Let the late request arrive</button>}
        <button onClick={() => run({ do: "check" })} disabled={off}>Check what the client holds</button>
      </div>
      {said}
      <div className="settings">
        <label>The next request
          <select value={desk.nextRequest} disabled={off} onChange={(e) => run({ do: "line", line: e.target.value })}>
            <option value="ok">gets an answer</option>
            <option value="late">hangs, and arrives late</option>
            <option value="lost">arrives, but the answer is lost</option>
            <option value="down">finds the server closed</option>
          </select>
        </label>
        <label>The client&apos;s server
          <select value={desk.receiver} disabled={off} onChange={(e) => run({ do: "receiver", receiver: e.target.value })}>
            <option value="number">keeps the highest number</option>
            <option value="repeat">only skips repeats</option>
          </select>
        </label>
      </div>

      {(p.attempts.length > 0 || p.client.log.length > 0) && (
        <div className="two logs">
          <div>
            <h3>What we sent</h3>
            <ol>{p.attempts.map((a) => <li key={a.seq}><b>Message {a.number}</b>: {Object.keys(a.data).length ? list(Object.keys(a.data)) : "drop everything"}. <em>{OUTCOME[a.outcome]}</em>{a.ms !== null && ` (${a.ms} ms)`}</li>)}</ol>
          </div>
          <div>
            <h3>What their server did</h3>
            {p.client.log.length ? <ol>{p.client.log.map((l, i) => <li key={i}><b>Message {l.number}</b>: {RESULT[l.result]}.</li>)}</ol> : <p className="soft">It has not seen a message yet.</p>}
          </div>
        </div>
      )}

      <h3>Why, wish by wish</h3>
      <ul className="why">
        {held.map(({ a, j }, i) => (
          <li key={i}><i className={`mark ${j.verdict}`} aria-hidden>{MARK[j.verdict].sign}</i><span><b>{FIELDS[a.field].label}</b>, {USES[a.use].toLowerCase()}: {MARK[j.verdict].label.toLowerCase()}. {j.why}</span></li>
        ))}
      </ul>
    </section>
  );
}

function Reply({ asks }: { asks: Ask[] }) {
  const [copied, setCopied] = useState("");
  const text = replyToClient(asks);
  const box = useRef<HTMLTextAreaElement>(null);
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied("Copied.");
    } catch {
      box.current?.select();
      setCopied("The text is selected. Copy it with your keyboard.");
    }
  }
  return (
    <section className="card" aria-labelledby="reply">
      <h2 id="reply">Your answer to the client</h2>
      <p className="soft">Written from the plan above. It changes with it.</p>
      <textarea ref={box} readOnly aria-label="Your answer to the client" value={text} rows={12} />
      <div className="row"><button onClick={copy}>Copy the answer</button><span role="status" className="soft">{copied}</span></div>
    </section>
  );
}
