import { useState } from "react";
import type { State } from "../../src/app.js";
import { label, weekday } from "../../src/family.js";
import type { Check } from "../../src/plan.js";
import { api } from "./api.js";

const SAMPLE =
  "You were late on Tuesday the 5th again. Anyway can you have her Friday the 8th? I have a work trip. I can take the 13th instead.";

interface Draft {
  reading: { give: string | null; take: string | null; reason: string };
  prototype: { give: string | null; take: string | null };
  source: string;
  checked: string;
  note: string;
  checks: Check[];
  removed: string[];
}

interface Form {
  give: string;
  take: string;
  note: string;
  edited: boolean;
  checks: Check[];
}

const day = (d: string | null) => (d ? label(d) : "none");

export function Desk({ state, onState }: { state: State; onState: (s: State) => void }) {
  const [message, setMessage] = useState(SAMPLE);
  const [drafted, setDrafted] = useState<Draft>();
  const [form, setForm] = useState<Form>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function guard(work: () => Promise<void>) {
    setError("");
    setBusy(true);
    try {
      await work();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const draft = () =>
    guard(async () => {
      const d = await api<Draft>("/api/draft", { message });
      setDrafted(d);
      setForm({ give: d.reading.give ?? "", take: d.reading.take ?? "", note: d.note, edited: false, checks: d.checks });
    });

  const recheck = (give: string, take: string, note?: string) =>
    guard(async () => {
      const r = await api<{ note: string; checks: Check[] }>("/api/check", { give, take, note, reason: drafted?.reading.reason });
      setForm({ give, take, note: r.note, checks: r.checks, edited: true });
    });

  const send = () =>
    guard(async () => {
      onState(await api<State>("/api/send", { message, ...form }));
      setDrafted(undefined);
      setForm(undefined);
    });

  const answer = (id: number, accept: boolean) => guard(async () => onState(await api<State>("/api/answer", { id, accept })));

  const dates = Object.keys(state.calendar);
  const select = (value: string, change: (v: string) => void, owner: string, empty: string) => (
    <select value={value} onChange={(e) => change(e.target.value)}>
      <option value="">{empty}</option>
      {dates.filter((d) => state.calendar[d] === owner || d === value).map((d) => (
        <option key={d} value={d}>{label(d)}</option>
      ))}
    </select>
  );
  const blocked = form?.checks.some((c) => c.level === "block");

  return (
    <div className="cols">
      <div>
        <section>
          <h2>1. The message Dana wants to send</h2>
          <textarea aria-label="Message to Sam" rows={4} maxLength={600} value={message} onChange={(e) => setMessage(e.target.value)} />
          <div className="row">
            <button className="primary" disabled={busy} onClick={draft}>Draft swap request</button>
          </div>
          {error && <p className="error" role="alert">{error}</p>}
        </section>

        {drafted && form && (
          <section>
            <h2>2. Review before Sam sees it</h2>
            <p className="muted">Read by: {drafted.source}. {drafted.checked}.</p>
            {drafted.removed.length > 0 && <p>Left out of the note: <em>{drafted.removed.join(", ")}</em></p>}
            {(drafted.prototype.give !== drafted.reading.give || drafted.prototype.take !== drafted.reading.take) && (
              <p className="muted">The first prototype would have asked for {day(drafted.prototype.give)} and offered {day(drafted.prototype.take)}.</p>
            )}
            <div className="fields">
              <div>
                <label>Night Dana needs covered</label>
                {select(form.give, (v) => recheck(v, form.take), "dana", "Pick a night")}
              </div>
              <div>
                <label>Night Dana takes instead</label>
                {select(form.take, (v) => recheck(form.give, v), "sam", "None offered")}
              </div>
            </div>
            <label>Note to Sam</label>
            <textarea aria-label="Note to Sam" rows={4} maxLength={500} value={form.note}
              onChange={(e) => setForm({ ...form, note: e.target.value, edited: true })}
              onBlur={(e) => recheck(form.give, form.take, e.target.value)} />
            <ul className="checks">
              {form.checks.map((c, i) => (
                <li key={i} className={c.level}><b>{c.level === "ok" ? "OK" : c.level === "warn" ? "Check" : "Blocked"}</b> · {c.rule}: {c.text}</li>
              ))}
            </ul>
            <button className="primary" disabled={busy || blocked} onClick={send}>Send to Sam</button>
          </section>
        )}

        <section>
          <h2>3. Sam's inbox</h2>
          {state.requests.length === 0 && <p className="muted">Nothing yet. Sent requests wait here for Sam.</p>}
          {[...state.requests].reverse().map((r) => (
            <div className="card" key={r.id}>
              <p>{r.note}</p>
              <p className="muted">Request {r.id}: {r.status}{r.edited ? ", edited by Dana before sending" : ""}</p>
              {r.status === "waiting" && (
                <div className="row">
                  <button className="primary" disabled={busy} onClick={() => answer(r.id, true)}>Accept</button>
                  <button disabled={busy} onClick={() => answer(r.id, false)}>Decline</button>
                </div>
              )}
            </div>
          ))}
        </section>
      </div>

      <div>
        <section>
          <h2>Shared calendar, next four weeks</h2>
          <p className="row"><span className="key dana">Dana's night</span><span className="key sam">Sam's night</span></p>
          <div className="cal">
            {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((d) => <b key={d}>{d}</b>)}
            {dates.map((d) => (
              <div key={d} data-date={d} className={`day ${state.calendar[d]}${d === form?.give || d === form?.take ? " picked" : ""}`}
                style={d === dates[0] ? { gridColumnStart: ((weekday(d) + 6) % 7) + 1 } : undefined}
                title={state.events[d] ?? state.protected[d] ?? ""}>
                <strong>{Number(d.slice(8))}</strong> {state.calendar[d] === "dana" ? "D" : "S"}
                {(state.events[d] || state.protected[d]) && <div aria-hidden>★</div>}
              </div>
            ))}
          </div>
          <p className="muted">★ {Object.entries({ ...state.events, ...state.protected }).map(([d, t]) => `${label(d)}: ${t}`).join(" · ")}</p>
        </section>
        <section>
          <h2>Record</h2>
          {state.log.length === 0 && <p className="muted">Every send and answer is listed here.</p>}
          {state.log.map((l, i) => <p key={i}>{l}</p>)}
        </section>
      </div>
    </div>
  );
}
