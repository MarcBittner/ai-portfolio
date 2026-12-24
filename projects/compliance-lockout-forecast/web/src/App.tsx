import { useEffect, useMemo, useRef, useState } from "react";
import { asText, changeSet } from "./changes";
import { ACTIVE_DAYS, ENCRYPT_DAYS, type Cause } from "./compliance";
import { decide, HORIZON } from "./decide";
import { date, fixesFor, replay, type Fix } from "./fixes";
import { forecast, type Person } from "./forecast";
import { dayAfter, type Tenant } from "./graph";
import { HINT, replaceSection, SECTIONS, type Section } from "./parse";
import { sample } from "./sample";
import { ADVICE, CAUSE, chain } from "./words";

const SAMPLE = sample();
const START = { day: 4, capacity: 10, fixes: [] as string[] };

/** The choices live in the address, so a reload or the back button keeps them. The tenant data never does. */
function fromHash() {
  const q = new URLSearchParams(location.hash.slice(1));
  const n = (key: string, fallback: number, max: number) => {
    const v = Number(q.get(key) ?? fallback);
    return Number.isInteger(v) && v >= 0 && v <= max ? v : fallback;
  };
  return { day: n("day", START.day, 14), capacity: n("desk", START.capacity, 9999), fixes: (q.get("fix") ?? "").split(",").filter(Boolean) };
}
const pick = (t: Tenant) => (t.conditionalAccessPolicies.find((p) => p.state === "enabledForReportingButNotEnforced") ?? t.conditionalAccessPolicies[0]).id;

export function App() {
  const [base, setBase] = useState(SAMPLE);
  const [policyId, setPolicyId] = useState(() => pick(SAMPLE));
  const [choice, setChoice] = useState(fromHash);
  const [filter, setFilter] = useState<Cause | "all">("all");
  const [open, setOpen] = useState<string | null>(null);
  const [limit, setLimit] = useState(12);
  const [resets, setResets] = useState(0);
  const { day, capacity, fixes } = choice;

  useEffect(() => {
    const back = () => setChoice(fromHash());
    addEventListener("popstate", back);
    return () => removeEventListener("popstate", back);
  }, []);
  const change = (next: Partial<typeof START>, step = true) => {
    const c = { ...choice, ...next };
    setChoice(c);
    history[step ? "pushState" : "replaceState"](null, "", `#day=${c.day}&desk=${c.capacity}${c.fixes.length ? `&fix=${c.fixes.map(encodeURIComponent).join(",")}` : ""}`);
  };

  const { tenant, done } = useMemo(() => replay(base, policyId, day, fixes), [base, policyId, day, fixes]);
  const now = useMemo(() => forecast(tenant, policyId, day), [tenant, policyId, day]);
  const verdict = useMemo(() => decide(tenant, policyId, day, capacity), [tenant, policyId, day, capacity]);
  const offers = useMemo(() => fixesFor(tenant, policyId, day), [tenant, policyId, day]);
  const policy = tenant.conditionalAccessPolicies.find((p) => p.id === policyId)!;
  const own = base !== SAMPLE;

  const use = (t: Tenant) => {
    setBase(t);
    setPolicyId(t.conditionalAccessPolicies.some((p) => p.id === policyId) ? policyId : pick(t));
    setFilter("all");
    setOpen(null);
  };
  const reset = () => {
    setBase(SAMPLE);
    setPolicyId(pick(SAMPLE));
    setFilter("all");
    setOpen(null);
    setLimit(12);
    setResets(resets + 1);
    change(START);
  };

  const causes = useMemo(() => {
    const out = new Map<Cause, { locked: number; partial: number }>();
    const count = (list: Person[], key: "locked" | "partial") => list.forEach((p) => {
      const c = out.get(p.cause) ?? { locked: 0, partial: 0 };
      c[key]++;
      out.set(p.cause, c);
    });
    count(now.locked, "locked");
    count(now.partial, "partial");
    return [...out].sort((a, b) => b[1].locked - a[1].locked || b[1].partial - a[1].partial);
  }, [now]);
  const people = [...now.locked.map((p) => ({ ...p, locked: true })), ...now.partial.map((p) => ({ ...p, locked: false }))].filter((p) => filter === "all" || p.cause === filter);
  // A repair disappears once applied and the next one moves up, so a second quick press would hit something else.
  const pressed = useRef(0);
  const apply = (id: string) => {
    if (Date.now() - pressed.current < 500) return;
    pressed.current = Date.now();
    change({ fixes: [...fixes.filter((f) => f !== id && !sameGrace(f, id)), id] });
  };
  const goTo = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: "smooth" });
  const offer = (f: Fix) => <Offer key={f.id} fix={f} before={now.locked.length} onApply={() => apply(f.id)} />;
  const emergency = offers.filter((f) => f.kind === "emergency");
  const grace = offers.filter((f) => f.kind === "grace");

  return (
    <main>
      <header>
        <div>
          <h1>Compliance lockout forecast</h1>
          <p>You are about to switch on <b>{policy.displayName}</b>. This runs the last sign-ins again as if it were on, and shows who gets locked out, why, and what to repair first.</p>
          <p className="for">For the engineer who runs Intune and Conditional Access. {own ? "It now uses the lists you pasted." : `Sample tenant: ${base.users.length} invented accounts.`}</p>
        </div>
        <button className="quiet" onClick={reset}>Start over with the sample</button>
      </header>

      <section id="answer" className={`verdict ${verdict.level}`} aria-live="polite">
        <h2>{verdict.headline}</h2>
        <p>{verdict.reason}</p>
        {causes[0]?.[1].locked > 0 && <p>Biggest cause: <b>{CAUSE[causes[0][0]].toLowerCase().replace("intune", "Intune").replace("entra", "Entra")}</b> ({causes[0][1].locked} locked out).</p>}
        <dl>
          <div><dt>locked out of every way in</dt><dd data-testid="locked">{now.locked.length}</dd></div>
          <div><dt>lose one way in, keep another</dt><dd data-testid="partial">{now.partial.length}</dd></div>
          <div><dt>people whose sign-ins the policy covers</dt><dd>{now.covered}</dd></div>
        </dl>
        {offers.length > 0 && <button className="next" onClick={() => goTo("repairs")}>See what to repair</button>}
      </section>

      <section className="controls">
        {base.conditionalAccessPolicies.length > 1 && (
          <label>Policy to switch on
            <select value={policyId} onChange={(e) => setPolicyId(e.target.value)}>
              {base.conditionalAccessPolicies.map((p) => <option key={p.id} value={p.id}>{p.displayName}</option>)}
            </select>
          </label>
        )}
        <label>Go-live day
          <select value={day} onChange={(e) => change({ day: Number(e.target.value) })}>
            {Array.from({ length: 15 }, (_, d) => <option key={d} value={d}>{date(dayAfter(tenant.asOf, d))}{d === 0 ? " (today)" : ""}</option>)}
          </select>
        </label>
        <label>Locked-out people the help desk can take
          <input type="number" min={0} max={9999} value={String(capacity)} onFocus={(e) => e.target.select()} onChange={(e) => change({ capacity: Math.min(9999, Math.max(0, Math.round(Number(e.target.value) || 0))) }, false)} />
        </label>
      </section>

      <section>
        <h3>People locked out, if it were on that day</h3>
        <Days perDay={verdict.perDay} day={day} asOf={tenant.asOf} onPick={(d) => change({ day: d })} />
      </section>

      {done.length > 0 && (
        <section className="done">
          <h3>Repairs in this plan</h3>
          <ul>
            {done.map((f) => (
              <li key={f.id}><span>{f.title}</span><button className="quiet" onClick={() => change({ fixes: fixes.filter((x) => x !== f.id) })}>Undo</button></li>
            ))}
          </ul>
        </section>
      )}

      <section id="repairs">
        <h3>What locks them out, and what repairs it</h3>
        {emergency.length > 0 && (
          <article className="cause danger">
            <h4>An emergency account is inside the policy</h4>
            {emergency.map(offer)}
          </article>
        )}
        {causes.map(([cause, n]) => (
          <article className="cause" key={cause}>
            <div className="causehead">
              <h4>{CAUSE[cause]}</h4>
              <p><b>{n.locked}</b> locked out{n.partial > 0 && <>, <b>{n.partial}</b> lose one way in</>}</p>
              <button className="link" onClick={() => { setFilter(cause); setOpen(null); goTo("people"); }}>Show these people</button>
            </div>
            {ADVICE[cause] && <p className="advice">{ADVICE[cause]}</p>}
            {offers.filter((f) => f.kind !== "grace" && f.kind !== "emergency" && f.causes[0] === cause).map(offer)}
          </article>
        ))}
        {causes.length === 0 && <p>Nobody loses anything on this day.</p>}
        {grace.length > 0 && (
          <article className="cause">
            <h4>Buy time with grace</h4>
            <p className="advice">Grace repairs nothing. It moves the lockout to a later day, and the chart above shows which one.</p>
            {[...new Set(grace.map((f) => f.id.split(":")[1]))].map((id) => {
              const options = grace.filter((f) => f.id.split(":")[1] === id);
              return (
                <div className="offer" key={id}>
                  <div>
                    <p className="title">{base.deviceCompliancePolicies.find((p) => p.id === id)?.displayName}</p>
                    <p>{options[0].why}</p>
                    {options.map((f) => <p className="cost" key={f.id}>{f.id.split(":")[2]} days: {f.cost}</p>)}
                  </div>
                  <div className="stack">
                    {options.map((f) => <button key={f.id} onClick={() => apply(f.id)} aria-label={`Apply: ${f.title}`}>{f.id.split(":")[2]} days<small>{now.locked.length} to {f.lockedAfter} locked out</small></button>)}
                  </div>
                </div>
              );
            })}
          </article>
        )}
      </section>

      <section id="people">
        <h3>Who to call</h3>
        <label className="inline">Show
          <select value={filter} onChange={(e) => { setFilter(e.target.value as Cause | "all"); setOpen(null); }}>
            <option value="all">Everyone affected</option>
            {causes.map(([c]) => <option key={c} value={c}>{CAUSE[c]}</option>)}
          </select>
        </label>
        <div className="scroll">
          <table className="people">
            <thead><tr><th>Person</th><th>On the day</th><th>First reason</th><th /></tr></thead>
            <tbody>
              {people.slice(0, limit).map((p) => (
                <PersonRow key={p.user.id} person={p} locked={p.locked} open={open === p.user.id} tenant={tenant}
                  onToggle={() => setOpen(open === p.user.id ? null : p.user.id)} onExclude={() => apply(`exclude:${p.user.id}`)} />
              ))}
            </tbody>
          </table>
        </div>
        {people.length === 0 && <p>Nobody here.</p>}
        {people.length > limit && <button className="quiet" onClick={() => setLimit(limit + 100)}>Show more of the {people.length}</button>}
      </section>

      <Changes key={`changes${resets}`} before={base} after={tenant} policyId={policyId} />
      <Own key={`own${resets}`} tenant={base} own={own} onUse={use} />

      <section className="notes">
        <h3>What this forecast assumes</h3>
        <ul>
          <li>A person counts as locked out when every sign-in the policy covers would be refused. Someone who did not sign in during the export is not counted.</li>
          <li>A profile change reaches PCs that synced in the {ACTIVE_DAYS} days before the export. Their disks report as encrypted {ENCRYPT_DAYS} days later.</li>
          <li>Grace is counted from the day the compliance policy was created, or from enrolment when that is later. A device that began to fail later has more time than shown.</li>
          <li>Each day is judged as it ends, in UTC.</li>
          <li>Old operating systems stay old, and silent devices stay silent.</li>
          <li>Office365 in a policy is read as Exchange, SharePoint and Teams. Sign-ins to its other apps are not counted.</li>
          <li>An emergency account is recognised by its name: "emergency" or "break glass". Check the ones with other names yourself.</li>
          <li>A device without a compliance policy counts as {tenant.settings.secureByDefault ? "not compliant" : "compliant"}, and a device fails after {tenant.settings.deviceComplianceCheckinThresholdDays} silent days. Both are tenant settings{base.settings === SAMPLE.settings ? ", here those of the sample" : ""}.</li>
          <li>Only the chosen policy is judged. Other Conditional Access policies may block someone as well.</li>
          {now.notJudged.map((n) => <li key={n}><b>Not judged:</b> {n}</li>)}
        </ul>
      </section>

      {done.length > 0 && (
        <div className="plan">
          <span><b>{now.locked.length}</b> locked out on {date(dayAfter(tenant.asOf, day))} with {done.length === 1 ? "1 repair" : `${done.length} repairs`}</span>
          <button className="quiet" onClick={() => goTo("answer")}>Back to the answer</button>
        </div>
      )}
    </main>
  );
}

const sameGrace = (a: string, b: string) => a.startsWith("grace:") && b.startsWith("grace:") && a.split(":")[1] === b.split(":")[1];

function Offer({ fix, before, onApply }: { fix: Fix; before: number; onApply: () => void }) {
  return (
    <div className="offer">
      <div>
        <p className="title">{fix.title}</p>
        <p>{fix.why}</p>
        <p className="cost">Price: {fix.cost}</p>
      </div>
      <button onClick={onApply} aria-label={`Apply: ${fix.title}`}>Apply<small>{before} to {fix.lockedAfter} locked out</small></button>
    </div>
  );
}

function Days({ perDay, day, asOf, onPick }: { perDay: number[]; day: number; asOf: string; onPick: (d: number) => void }) {
  const top = Math.max(1, ...perDay);
  return (
    <div className="scroll">
      <div className="days" style={{ gridTemplateColumns: `repeat(${HORIZON + 1}, minmax(34px, 1fr))` }}>
        {perDay.map((n, d) => (
          <button key={d} disabled={d > 14} className={d === day ? "day on" : "day"} onClick={() => onPick(d)} aria-pressed={d === day} aria-label={`${date(dayAfter(asOf, d))}: ${n} locked out`}>
            <span className="count">{n}</span>
            <span className="bar" style={{ height: `${Math.round((n / top) * 72)}px` }} />
            <span className="when">{date(dayAfter(asOf, d)).replace(",", "").split(" ").map((x, i) => <i key={i}>{x}</i>)}</span>
          </button>
        ))}
      </div>
    </div>
  );
}

function PersonRow({ person, locked, open, tenant, onToggle, onExclude }: { person: Person; locked: boolean; open: boolean; tenant: Tenant; onToggle: () => void; onExclude: () => void }) {
  const name = (id: string) => tenant.groups.find((g) => g.id === id)?.displayName ?? id;
  return (
    <>
      <tr>
        <td>{person.user.displayName}<small>{person.user.userPrincipalName}</small></td>
        <td>{locked ? <b className="out">Locked out</b> : "Loses one way in"}</td>
        <td>{CAUSE[person.cause]}</td>
        <td><button className="quiet" aria-expanded={open} onClick={onToggle}>{open ? "Close" : "Why?"}</button></td>
      </tr>
      {open && (
        <tr className="why">
          <td colSpan={4}>
            {person.paths.map((p, i) => (
              <div className="path" key={i}>
                <p><b className={p.blocked ? "out" : "in"}>{p.blocked ? "Refused" : "Works"}</b> {p.apps.join(", ")} on {p.device ? `${p.device.deviceName} (${p.device.operatingSystem} ${p.device.osVersion})` : p.signIn.deviceDetail.operatingSystem || "an unknown system"}</p>
                <ol>{chain(p, name).map((line) => <li key={line}>{line}</li>)}</ol>
              </div>
            ))}
            <button className="quiet" onClick={onExclude}>Leave this account out of the policy</button>
          </td>
        </tr>
      )}
    </>
  );
}

function Changes({ before, after, policyId }: { before: Tenant; after: Tenant; policyId: string }) {
  const [back, setBack] = useState(false);
  const [copied, setCopied] = useState("");
  const set = useMemo(() => changeSet(before, after, policyId), [before, after, policyId]);
  const requests = back ? set.back : set.forward;
  const text = asText(requests);
  useEffect(() => setCopied(""), [text]);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied("Copied.");
    } catch {
      setCopied("The browser refused. Select the text and copy it.");
    }
  };
  return (
    <section>
      <h3>The change, as Graph requests</h3>
      <p>{requests.length === 1 ? "1 request" : `${requests.length} requests, in the order to send them`}. This page sends none of them.</p>
      <div className="row">
        <button className={back ? "quiet" : ""} aria-pressed={!back} onClick={() => setBack(false)}>Make the change</button>
        <button className={back ? "" : "quiet"} aria-pressed={back} onClick={() => setBack(true)}>Take it back</button>
        <button className="quiet" onClick={copy}>Copy</button>
        <span role="status">{copied}</span>
      </div>
      <pre tabIndex={0}>{text}</pre>
    </section>
  );
}

function Own({ tenant, own, onUse }: { tenant: Tenant; own: boolean; onUse: (t: Tenant) => void }) {
  const [section, setSection] = useState<Section>("deviceCompliancePolicies");
  const [text, setText] = useState("");
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  const use = () => {
    try {
      const next = replaceSection(tenant, section, text);
      onUse(next);
      setMessage({ ok: true, text: `${section === "settings" ? "Loaded the tenant settings" : `Loaded ${next[section].length} ${next[section].length === 1 ? "row" : "rows"} into ${section}`}. The forecast above uses them.${/"@odata\.nextLink"/.test(text) ? " This answer was only the first page of several, so the counts are too low." : ""}` });
    } catch (e) {
      setMessage({ ok: false, text: (e as Error).message });
    }
  };
  const left = (Object.keys(SECTIONS) as Section[]).filter((s) => tenant[s] === SAMPLE[s]);
  return (
    <section>
      <h3>Use your own tenant</h3>
      <p>Edit one list, or paste what Graph returns for it. It stays in this tab: the page has no code that sends it, and the browser is told to refuse background requests. </p>
      {own && left.length > 0 && <p><b>Still from the sample: {left.join(", ")}.</b> The answer is about your tenant only when every list is yours.</p>}
      <label className="inline">List
        <select value={section} onChange={(e) => { setSection(e.target.value as Section); setMessage(null); }}>
          {Object.keys(SECTIONS).map((s) => <option key={s}>{s}</option>)}
        </select>
      </label>
      <p><code>{SECTIONS[section]}</code></p>
      {HINT[section] && <p>{HINT[section]}</p>}
      <textarea aria-label="JSON" rows={10} spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} placeholder={section === "settings" ? '{ "settings": { ... } }' : '[{ "id": "..." }] or { "value": [...] }'} />
      <div className="row">
        <button onClick={use} disabled={!text.trim()}>Use this list</button>
        <button className="quiet" onClick={() => { setText(JSON.stringify(tenant[section], null, 2)); setMessage(null); }}>Load the current list</button>
      </div>
      {message && <p role="status" className={message.ok ? "ok" : "error"}>{message.text}</p>}
    </section>
  );
}
