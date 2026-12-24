import { Fragment, useMemo, useState } from "react";
import type { Update } from "./App";
import { VERDICT } from "./App";
import { ExceptionDraft } from "./ExceptionDraft";
import { type Cause, type Level, causeKey } from "./iam";
import { whyNot } from "./plan";
import { type AccountResult, type Finding, type Org, type Question, type Workspace, suggestAttachment } from "./rehearse";

export const shortName = (arn: string) => arn.split("/").pop()!.replace(/^arn:.*:/, "");
const day = (iso: string) => (iso ? iso.slice(0, 10) : "never");

interface Props { a: AccountResult; w: Workspace; org: Org; update: Update; openPolicy: (id: string) => void; openLoader: () => void }

function CallTable({ findings, w, update }: { findings: Finding[]; w: Workspace; update: Update }) {
  const [raw, setRaw] = useState<string | null>(null);
  const usual = ["us-east-1", "us-east-2", "us-west-1", "us-west-2"];
  return (
    <div className="scroll">
      <table className="cards">
        <thead><tr><th>Call</th><th>Region</th><th>Role or user</th><th>In the log</th><th>Last seen</th><th></th></tr></thead>
        <tbody>
          {findings.map(({ call }) => (
            <Fragment key={call.id}>
              <tr>
                <td><code>{call.action ?? `${call.service} ${call.eventName}`}</code></td>
                <td data-label="Region">
                  {call.source === "recovery plan" ? (
                    <select aria-label={`Region of ${call.action}`} value={call.region} onChange={(e) => update((x) => ({ ...x, stepRegions: { ...x.stepRegions, [call.id]: e.target.value } }))}>
                      {[...new Set([...usual, call.region])].map((r) => <option key={r}>{r}</option>)}
                    </select>
                  ) : call.region}
                </td>
                <td data-label="Role or user">{shortName(call.principal)}</td>
                <td data-label="In the log">{call.source === "log" ? (call.count === 1 ? "once" : `${call.count} times`) : "never, it is in the recovery plan"}</td>
                <td data-label="Last seen">{day(call.lastSeen)}</td>
                <td>{call.raw ? <button className="link" onClick={() => setRaw(raw === call.id ? null : call.id)}>{raw === call.id ? "Hide record" : "Show record"}</button> : call.eventName}</td>
              </tr>
              {raw === call.id && <tr><td colSpan={6}><pre>{JSON.stringify(call.raw, null, 1)}</pre></td></tr>}
            </Fragment>
          ))}
        </tbody>
      </table>
      {findings.some((f) => w.stepRegions[f.call.id]) && <p className="note">You changed a region of the recovery plan. The change plan lists it as something to confirm.</p>}
    </div>
  );
}

function Ask({ q, update }: { q: Question; update: Update }) {
  const [value, setValue] = useState("");
  const calls = q.calls.map((c) => c.action ?? c.eventName).join(", ");
  const rule = `${q.cause.sid ?? "The allow list"} ${q.cause.policyName ? `in ${q.cause.policyName} ` : ""}at ${q.cause.nodeName}`;
  if (!q.key) return (
    <div className="item">
      <p>{rule} may stop <code>{calls}</code>. The answer is open because {q.why}.</p>
      <Sign label="Who checked it, and how" button="Sign for it" done={(text) => update((x) => ({ ...x, accepted: { ...x.accepted, [q.id]: text } }))} />
    </div>
  );
  const answer = (v: string | null) => update((x) => ({ ...x, answers: { ...x.answers, [q.id]: v } }));
  const role = shortName(q.principal);
  return (
    <div className="item">
      <p><strong>What is <code>{q.key}</code> for {role}?</strong> {rule} stops <code>{calls}</code> or lets it through depending on this value, and CloudTrail does not record it.</p>
      {q.key.startsWith("aws:PrincipalTag/") && <p className="note">Look it up: <code>aws iam list-role-tags --role-name {role}</code></p>}
      <form className="inline" onSubmit={(e) => { e.preventDefault(); if (value.trim()) answer(value.trim()); }}>
        <input aria-label={`Value of ${q.key}`} placeholder="value of the tag or key" value={value} onChange={(e) => setValue(e.target.value)} />
        <button disabled={!value.trim()}>Use this value</button>
        <button type="button" className="quiet" onClick={() => answer(null)}>It is not set</button>
      </form>
    </div>
  );
}

function Sign({ label, button, done }: { label: string; button: string; done: (text: string) => void }) {
  const [text, setText] = useState("");
  return (
    <form className="inline" onSubmit={(e) => { e.preventDefault(); if (text.trim()) done(text.trim()); }}>
      <input aria-label={label} placeholder={label} value={text} onChange={(e) => setText(e.target.value)} />
      <button disabled={!text.trim()}>{button}</button>
    </form>
  );
}

function Path({ title, levels, other, openPolicy, mark }: { title: string; levels: Level[]; other: Level[]; openPolicy: (id: string) => void; mark: string }) {
  const known = new Set(other.flatMap((l) => l.policies.map((p) => `${l.id}/${p.id}/${JSON.stringify(p.doc)}`)));
  return (
    <div className="path">
      <h4>{title}</h4>
      <ol>
        {levels.map((l) => (
          <li key={l.id}>
            <span>{l.name}</span>
            <div>{l.policies.map((p) => {
              const changed = !known.has(`${l.id}/${p.id}/${JSON.stringify(p.doc)}`);
              return <button key={p.id} className={`policy ${changed && !p.awsManaged ? mark : ""}`} onClick={() => openPolicy(p.id)}>{p.name}</button>;
            })}</div>
          </li>
        ))}
      </ol>
    </div>
  );
}

export function Detail({ a, w, org, update, openPolicy, openLoader }: Props) {
  const [draft, setDraft] = useState<string | null>(null);
  const causes = new Map<string, { cause: Cause; findings: Finding[] }>();
  for (const f of a.breaks) for (const cause of f.after.causes) {
    const k = causeKey(cause);
    if (!causes.has(k)) causes.set(k, { cause, findings: [] });
    causes.get(k)!.findings.push(f);
  }
  const lost = a.controls.filter((c) => c.state === "lost");
  const held = a.account.id in w.held;
  const mine = w.exceptions.filter((e) => e.account === a.account.id);
  const hold = (reason: string) => update((x) => ({ ...x, held: { ...x.held, [a.account.id]: reason } }));
  const release = () => update((x) => { const next = { ...x.held }; delete next[a.account.id]; return { ...x, held: next }; });
  const moveTo = (to: string) => update((x) => { const moves = { ...x.moves }; if (to === a.account.parent) delete moves[a.account.id]; else moves[a.account.id] = to; return { ...x, moves }; });
  const first = lost[0]?.control.id;
  const suggestion = useMemo(() => (first ? suggestAttachment(w, a.account.id, first) : null), [w, a.account.id, first]);
  const unprotected = (sid: string | null, policy: string | null) => w.org.noExceptions.includes(`${policy}/${(sid ?? "").replace(/(Ex\d+(Ends|Region)?)+$/, "")}`);
  const covered = Object.entries(a.account.dataEvents ?? {});
  const answers = Object.entries(w.answers).filter(([id]) => id.startsWith(`${a.account.id}|`));
  const signed = Object.entries(w.accepted).filter(([id]) => id.includes(a.account.id));
  const drop = (field: "answers" | "accepted", id: string) => update((x) => { const next = { ...x[field] }; delete next[id]; return { ...x, [field]: next } as Workspace; });

  return (
    <section id="detail" className="detail" aria-label={a.account.name}>
      <div className="detail-top">
        <div>
          <h2>{a.account.name} <span className={`tag ${a.verdict}`}>{VERDICT[a.verdict]}</span></h2>
          <p className="note">{a.account.id}{a.account.about ? `. ${a.account.about}` : ""}</p>
        </div>
        <div className="inline">
          <label>Destination <select value={w.moves[a.account.id] ?? a.account.parent!} onChange={(e) => moveTo(e.target.value)}>
            {org.nodes.filter((n) => n.kind !== "account").map((n) => <option key={n.id} value={n.id}>{n.name}{n.id === a.account.parent ? " (today)" : ""}</option>)}
          </select></label>
          {a.moving && (held ? <button className="quiet" onClick={release}>Put back in the wave</button> : <button className="quiet" onClick={() => hold(whyNot(a, w))}>Hold back</button>)}
        </div>
      </div>

      {[...causes.values()].map(({ cause, findings }) => {
        const key = causeKey(cause);
        const never = cause.kind === "deny" && unprotected(cause.sid, cause.policyId);
        return (
          <div className="block stop" key={key}>
            <h3>{findings.length} kind{findings.length === 1 ? "" : "s"} of call would stop</h3>
            <p>
              {cause.kind === "deny" ? <>Denied by rule <strong>{cause.sid ?? "without Sid"}</strong> in <button className="link" onClick={() => openPolicy(cause.policyId!)}>{cause.policyName}</button>, attached at {cause.nodeName}.</>
                : <>No policy at <strong>{cause.nodeName}</strong> allows it. Every level from the root down must allow a call.</>}
            </p>
            <CallTable findings={findings} w={w} update={update} />
            {never ? (
              <p><strong>This rule allows no exceptions.</strong> The workload has to change before it moves. {!held && <button onClick={() => hold(`${cause.sid} allows no exceptions, the workload has to change first`)}>Hold back until it changes</button>}</p>
            ) : draft === key ? <ExceptionDraft a={a} w={w} cause={cause} update={update} close={() => setDraft(null)} />
              : !held && <button onClick={() => setDraft(key)}>Draft an exception</button>}
          </div>
        );
      })}

      {lost.length > 0 && (
        <div className="block stop">
          <h3>{lost.length} guardrail{lost.length === 1 ? "" : "s"} would be lost</h3>
          <p>Blocked today, open at {a.to.name}: {lost.map((c) => c.control.name.toLowerCase()).join("; ")}.</p>
          {suggestion ? (
            <button onClick={() => update((x) => ({ ...x, attachments: [...x.attachments, { nodeId: suggestion.nodeId, policyId: suggestion.policy.id }] }))}>
              Attach {suggestion.policy.name} to {suggestion.nodeName} ({suggestion.newlyBlocked ? `stops ${suggestion.newlyBlocked} more kinds of call` : "stops no logged call"})
            </button>
          ) : <p>No existing policy closes this gap. Open one below and add the rule.</p>}
        </div>
      )}

      {(a.questions.length > 0 || a.blindSpots.length > 0) && (
        <div className="block unknown">
          <h3>The log cannot answer this</h3>
          {a.questions.map((q) => <Ask key={q.id} q={q} update={update} />)}
          {a.blindSpots.map((s) => (
            <div className="item" key={s.id}>
              <p><strong>{s.service.toUpperCase()} data events were off in this account.</strong> {s.sid} in {s.policyName} at {s.nodeName} can stop such calls. {s.loaded ? `The ${s.loaded} you loaded ${s.loaded === 1 ? "is" : "are"} replayed. Whether that covers every client is for a person to say.` : "No record shows whether it would."}</p>
              <div className="inline"><button onClick={openLoader}>Load data events</button><span>or</span><Sign label="Who confirmed it, and how" button="Sign for it" done={(text) => update((x) => ({ ...x, accepted: { ...x.accepted, [s.id]: `${a.account.name}, ${s.service} against ${s.sid}: ${text}` } }))} /></div>
            </div>
          ))}
        </div>
      )}

      {a.mismatches.length > 0 && (
        <div className="block unknown">
          <h3>The log contradicts the policies</h3>
          <p>These calls worked, yet today's policies in this file would deny them. One of the two is out of date, so nothing below can be trusted until that is settled.</p>
          <CallTable findings={a.mismatches} w={w} update={update} />
        </div>
      )}
      {a.already.length > 0 && <div className="block"><h3>Already blocked today</h3><p>These recovery steps fail now, with or without the move.</p><CallTable findings={a.already} w={w} update={update} /></div>}
      {a.touched && !a.worked && <div className="block unknown"><h3>No log for this account</h3><p>Without calls to replay there is no basis for a yes. <button className="link" onClick={openLoader}>Load a CloudTrail log</button>.</p></div>}
      {a.verdict === "go" && <div className="block go"><h3>The logged calls that work today still work at {a.to.name}</h3><p>No recovery step stops and no guardrail is lost.</p></div>}
      {(mine.length > 0 || answers.length > 0 || signed.length > 0) && (
        <div className="block">
          <h3>Decided for this account</h3>
          <ul className="plain">
            {mine.map((e) => <li key={e.id}>Exception for {shortName(e.principal)} until {e.until}: {e.actions.join(", ")}. <button className="link" onClick={() => update((x) => ({ ...x, exceptions: x.exceptions.filter((o) => o !== e) }))}>Remove</button></li>)}
            {answers.map(([id, v]) => <li key={id}><code>{id.split("|").pop()}</code> of {shortName(id.split("|")[1])} is {v === null ? "not set" : `"${v}"`}. <button className="link" onClick={() => drop("answers", id)}>Remove</button></li>)}
            {signed.map(([id, v]) => <li key={id}>Signed for: {v} <button className="link" onClick={() => drop("accepted", id)}>Remove</button></li>)}
          </ul>
        </div>
      )}

      <div className="block">
        <h3>What it inherits</h3>
        <div className="paths">
          <Path title={`Today, under ${a.from.name}`} levels={a.levelsBefore} other={a.levelsAfter} openPolicy={openPolicy} mark="leaves" />
          <Path title={a.moving ? `After the move, under ${a.to.name}` : "With your drafts"} levels={a.levelsAfter} other={a.levelsBefore} openPolicy={openPolicy} mark="arrives" />
        </div>
        <p className="note">Dashed: left behind. Solid blue: new or changed for this account. Press a policy to read or edit it.</p>
      </div>

      <div className="block">
        <h3>Standard guardrails, tried by an ordinary admin role</h3>
        <div className="scroll"><table className="cards">
          <thead><tr><th>Attempt</th><th>Call and region</th><th>Today</th><th>After</th></tr></thead>
          <tbody>{a.controls.map((c) => (
            <tr key={c.control.id} className={c.state}>
              <td>{c.control.name}</td><td><code>{c.control.action}</code> {c.control.region}</td>
              <td data-label="Today">{c.before ? "Blocked" : "Open"}</td><td data-label="After"><strong>{c.after ? "Blocked" : "Open"}</strong>{c.state === "lost" ? ", lost" : c.state === "gained" ? ", gained" : ""}</td>
            </tr>))}</tbody>
        </table></div>
        <p className="note">
          Evidence: {a.worked.toLocaleString("en-US")} successful calls{a.account.logDays ? ` over ${a.account.logDays} days` : ""}. Data events: {covered.length ? covered.map(([s, n]) => `${s} (${n === "on" ? "on" : `${n} loaded record${n === 1 ? "" : "s"}`})`).join(", ") : "off"}.
          {a.opened.length > 0 && ` ${a.opened.length} kind${a.opened.length === 1 ? "" : "s"} of call that a policy refuses today would no longer be blocked by one.`}
        </p>
      </div>
    </section>
  );
}
