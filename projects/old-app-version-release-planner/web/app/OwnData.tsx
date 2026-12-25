import { useEffect, useState } from "react";
import type { Change, Plan, Team } from "./types";
import { TEAMS } from "./types";
import { blankChange } from "./view";

type Send = (p: Plan) => Promise<string>;

export function OwnData({ plan, onPlan, onUsage }: { plan: Plan; onPlan: Send; onUsage: (text: string) => Promise<string> }) {
  const [tab, setTab] = useState<"change" | "users" | "json">("change");
  return (
    <section>
      <h2>Use your own data</h2>
      <div className="buttons" role="group" aria-label="What to edit">
        <button aria-pressed={tab === "change"} onClick={() => setTab("change")}>A change</button>
        <button aria-pressed={tab === "users"} onClick={() => setTab("users")}>Users per version</button>
        <button aria-pressed={tab === "json"} onClick={() => setTab("json")}>The whole plan</button>
      </div>
      {tab === "change" && <ChangeForm plan={plan} onPlan={onPlan} />}
      {tab === "users" && (
        <Text key="users" label="One line per app version, weekly users with the oldest week first" button="Use these counts" rows={9}
          start={plan.builds.map((b) => [b.name, ...b.users].join(", ")).join("\n")} send={onUsage} />
      )}
      {tab === "json" && (
        <Text key="json" label="App versions, what each one reads, all changes and costs, as JSON" button="Use this plan" rows={22}
          start={JSON.stringify(plan, null, 2)} send={async (t) => {
            let p: Plan;
            try { p = JSON.parse(t); } catch (e) { return `This is not valid JSON: ${(e as Error).message}`; }
            return onPlan(p);
          }} />
      )}
    </section>
  );
}

function Text({ label, button, rows, start, send }: { label: string; button: string; rows: number; start: string; send: (t: string) => Promise<string> }) {
  const [text, setText] = useState(start);
  const [says, setSays] = useState<{ bad: boolean; text: string } | null>(null);
  useEffect(() => setText(start), [start]);
  return (
    <div className="form">
      <label>{label}<textarea rows={rows} spellCheck={false} value={text} onChange={(e) => { setText(e.target.value); setSays(null); }} /></label>
      <button className="main" onClick={async () => {
        const bad = await send(text);
        setSays(bad ? { bad: true, text: bad } : { bad: false, text: "Done. The plan above uses it." });
      }}>{button}</button>
      {says && <p role="status" className={says.bad ? "alert" : "fine"}>{says.text}</p>}
    </div>
  );
}

type Draft = { title: string; endpoint: string; before: string; after: string; value: string; loss: string; loses: string; carry: string; patch: string } & Record<`work_${Team}` | `keep_${Team}`, string>;

const draftOf = (c: Change): Draft => ({
  title: c.title, endpoint: c.endpoint, before: JSON.stringify(c.before, null, 1), after: JSON.stringify(c.after, null, 1),
  value: String(c.value_per_week), loss: String(c.loss_per_user_week), loses: c.loses, carry: String(c.carry_days), patch: String(c.patch_days),
  ...Object.fromEntries(TEAMS.flatMap((t) => [[`work_${t}`, String(c.work[t] ?? 0)], [`keep_${t}`, String(c.keep_old[t] ?? 0)]])),
} as Draft);

function ChangeForm({ plan, onPlan }: { plan: Plan; onPlan: Send }) {
  const [id, setId] = useState(plan.changes[0]?.id ?? "");
  const current = plan.changes.find((c) => c.id === id) ?? plan.changes[0];
  const [draft, setDraft] = useState<Draft | null>(current ? draftOf(current) : null);
  const [says, setSays] = useState<{ bad: boolean; text: string } | null>(null);
  const known = current ? JSON.stringify({ ...current, locked: null, patched_pct: null }) : "";
  useEffect(() => setDraft(known ? draftOf(JSON.parse(known)) : null), [known]);

  const send = async (p: Plan, done: string) => {
    const bad = await onPlan(p);
    setSays({ bad: !!bad, text: bad || done });
    return !bad;
  };
  const add = async () => {
    const c = blankChange(plan);
    if (await send({ ...plan, changes: [...plan.changes, c] }, "Added. Now change its response below.")) setId(c.id);
  };
  const save = () => {
    if (!draft || !current) return;
    const parsed: Partial<Record<"before" | "after", unknown>> = {};
    for (const k of ["before", "after"] as const) {
      try { parsed[k] = JSON.parse(draft[k]); } catch (e) {
        setSays({ bad: true, text: `The response ${k === "before" ? "today" : "after the change"} is not valid JSON: ${(e as Error).message}` });
        return;
      }
    }
    const numbers = { value: draft.value, loss: draft.loss, carry: draft.carry, patch: draft.patch, ...Object.fromEntries(TEAMS.flatMap((t) => [[`${t} work`, draft[`work_${t}`]], [`${t} days to keep the old response`, draft[`keep_${t}`]]])) };
    const wrong = Object.entries(numbers).find(([, v]) => String(v).trim() === "" || !(Number(v) >= 0));
    if (wrong) { setSays({ bad: true, text: `"${wrong[1]}" is not a number of 0 or more (${wrong[0]}).` }); return; }
    const days = (p: "work" | "keep") => Object.fromEntries(TEAMS.map((t) => [t, Number(draft[`${p}_${t}`])]).filter(([, n]) => n));
    const next: Change = {
      ...current, title: draft.title, endpoint: draft.endpoint, before: parsed.before, after: parsed.after, value_per_week: Number(draft.value),
      loss_per_user_week: Number(draft.loss), loses: draft.loses, carry_days: Number(draft.carry), patch_days: Number(draft.patch), work: days("work"), keep_old: days("keep"),
    };
    void send({ ...plan, changes: plan.changes.map((c) => (c.id === current.id ? next : c)) }, "Done. The plan above uses it.");
  };
  const field = (k: keyof Draft, label: string) => (
    <label key={k}>{label}<input value={draft?.[k] ?? ""} onChange={(e) => { setDraft((d) => d && { ...d, [k]: e.target.value }); setSays(null); }} /></label>
  );
  const area = (k: "before" | "after", label: string) => (
    <label>{label}<textarea rows={8} spellCheck={false} value={draft?.[k] ?? ""} onChange={(e) => { setDraft((d) => d && { ...d, [k]: e.target.value }); setSays(null); }} /></label>
  );

  return (
    <div className="form">
      <div className="buttons">
        {current && <label>Change <select value={current.id} onChange={(e) => { setId(e.target.value); setSays(null); }}>{plan.changes.map((c) => <option key={c.id} value={c.id}>{c.title}</option>)}</select></label>}
        <button disabled={plan.changes.length >= 8} onClick={() => void add()}>Add a change</button>
        {current && <button onClick={() => void send({ ...plan, changes: plan.changes.filter((c) => c.id !== current.id) }, "Removed.")}>Remove this change</button>}
      </div>
      {draft && (
        <>
          <p className="hint">Paste the response as it is today and as it will be. Each app version is checked for the fields it reads.</p>
          <div className="pair">{area("before", "Response today, JSON")}{area("after", "Response after the change, JSON")}</div>
          <div className="fields">
            {field("title", "Title")}{field("endpoint", "Endpoint, as the versions name it")}{field("loses", "What the user loses")}
            {field("value", "Worth a week, $")}{field("loss", "Loss a week for each user hit, $")}
          </div>
          <details>
            <summary>Days of work</summary>
            <div className="fields">
              {TEAMS.map((t) => field(`work_${t}`, `To finish it: ${t}`))}
              {TEAMS.map((t) => field(`keep_${t}`, `To keep the old response: ${t}`))}
              {field("carry", "Upkeep of the old response, days a week")}{field("patch", "Mobile days for a patch, per app version")}
            </div>
          </details>
          <button className="main" onClick={save}>Use this change</button>
        </>
      )}
      {says && <p role="status" className={says.bad ? "alert" : "fine"}>{says.text}</p>}
    </div>
  );
}
