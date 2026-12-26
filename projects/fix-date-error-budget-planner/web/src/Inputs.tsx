import { useEffect, useState, type ReactNode } from "react";
import { call } from "./api";
import type { Change, Client, Engineer, Incident, Plan, Rank, Week } from "./types";
import { newId, RANKS, restart, toCsv, withoutClient } from "./view";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const TABS = ["Changes", "Clients", "Engineers", "Outages", "Rules", "Paste a list"] as const;
interface Props { week: Week; plan: Plan; busy: boolean; change: (w: Week, what: string) => Promise<boolean> }

export function Inputs({ week, plan, busy, change }: Props) {
  const [tab, setTab] = useState<(typeof TABS)[number]>("Changes");
  const [draft, setDraft] = useState(week);
  useEffect(() => setDraft(week), [week]);
  const dirty = draft !== week;
  const set = <K extends keyof Week>(key: K, rows: Week[K]) => setDraft({ ...draft, [key]: rows });
  const edit = <T,>(rows: T[], i: number, part: Partial<T>) => rows.map((r, k) => (k === i ? { ...r, ...part } : r));
  const changes = (i: number, p: Partial<Change>) => set("changes", edit(draft.changes, i, p));
  const clients = (i: number, p: Partial<Client>) => set("clients", edit(draft.clients, i, p));
  const people = (i: number, p: Partial<Engineer>) => set("engineers", edit(draft.engineers, i, p));
  const outages = (i: number, p: Partial<Incident>) => set("incidents", edit(draft.incidents, i, p));
  const drop = <T,>(rows: T[], i: number) => rows.filter((_, k) => k !== i);
  const flip = <T,>(rows: T[], x: T) => (rows.includes(x) ? rows.filter((r) => r !== x) : [...rows, x]);
  const pickClient = (value: string, to: (v: string) => void) => (
    <select aria-label="Client" value={value} onChange={(e) => to(e.target.value)}>
      {draft.clients.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select>);

  return (
    <section>
      <h2>Your own week</h2>
      <p className="soft">Change any value and press <b>Plan again</b>. Your week is kept in this browser and sent to the
        server only to be planned. The server does not store it.</p>
      <div className="row">{TABS.map((t) => <button key={t} className={t === tab ? "tab on" : "tab"} aria-pressed={t === tab}
        onClick={() => setTab(t)}>{t}</button>)}</div>
      {tab === "Changes" && <Table heads={["Change", "Client", "Kind", "Found or promised", "Downtime, min", "Work, h", "Can share a restart", "Prevents, min in 28 days", ""]}>
        {draft.changes.map((c, i) => <tr key={c.id}>
          <td><input aria-label="Change" className="wide" maxLength={90} value={c.title} onChange={(e) => changes(i, { title: e.target.value })} /></td>
          <td>{pickClient(c.client, (v) => changes(i, { client: v }))}</td>
          <td><select aria-label="Kind" value={c.rank} onChange={(e) => changes(i, { rank: e.target.value as Rank })}>
            {Object.entries(RANKS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></td>
          <td>{c.rank === "reliability" ? "no date" : <input aria-label="Found or promised" type="date" value={c.date ?? ""} onChange={(e) => changes(i, { date: e.target.value || null })} />}
            {c.rank !== "reliability" && <small>due {plan.changes.find((x) => x.id === c.id)?.due_label ?? "after planning"}</small>}</td>
          <td><Num name="Downtime" value={c.downtime} to={(v) => changes(i, { downtime: v })} /></td>
          <td><Num name="Work" value={c.hours} to={(v) => changes(i, { hours: v })} /></td>
          <td><input aria-label="Can share a restart" type="checkbox" checked={c.shares_restart} onChange={(e) => changes(i, { shares_restart: e.target.checked })} /></td>
          <td>{c.rank === "reliability" ? <Num name="Prevents" value={c.prevents} to={(v) => changes(i, { prevents: v })} /> : ""}</td>
          <td><button onClick={() => set("changes", drop(draft.changes, i))}>Remove</button></td></tr>)}
      </Table>}
      {tab === "Changes" && <button disabled={draft.changes.length >= 40} onClick={() => set("changes", [...draft.changes, {
        id: newId(draft.changes.map((c) => c.id), "K"), client: draft.clients[0].id, title: "New fix", rank: "high",
        date: draft.start, downtime: 5, hours: 4, shares_restart: false, prevents: 0 }])}>Add a change</button>}

      {tab === "Clients" && <Table heads={["Client", "Availability target, %", "Reserve, %", "Planned downtime counts", "Change windows", "Notice, days", "Freeze, first and last day", ""]}>
        {draft.clients.map((c, i) => <tr key={c.id}>
          <td><input aria-label="Client name" maxLength={60} value={c.name} onChange={(e) => clients(i, { name: e.target.value })} /></td>
          <td><Num name="Availability target" value={c.slo} to={(v) => clients(i, { slo: v })} /></td>
          <td><Num name="Reserve" value={c.reserve_pct} to={(v) => clients(i, { reserve_pct: v })} /></td>
          <td><input aria-label="Planned downtime counts" type="checkbox" checked={c.planned_counts} onChange={(e) => clients(i, { planned_counts: e.target.checked })} /></td>
          <td className="days">{DAYS.map((d, k) => <label key={d}><input type="checkbox" checked={c.window_days.includes(k)}
            onChange={() => clients(i, { window_days: flip(c.window_days, k) })} />{d}</label>)}
            {c.extra_days.length > 0 && <button className="link" onClick={() => clients(i, { extra_days: [] })}>
              Close extra windows ({c.extra_days.map((d) => plan.days[d]).join(", ")})</button>}</td>
          <td><Num name="Notice" value={c.notice_days} to={(v) => clients(i, { notice_days: v })} /></td>
          <td className="freeze"><input aria-label="Freeze from" type="date" value={c.freeze_from ?? ""} onChange={(e) => clients(i, { freeze_from: e.target.value || null })} />
            <input aria-label="Freeze to" type="date" value={c.freeze_to ?? ""} onChange={(e) => clients(i, { freeze_to: e.target.value || null })} /></td>
          <td><button disabled={draft.clients.length < 2} onClick={() => setDraft(withoutClient(draft, c.id))}>Remove</button></td></tr>)}
      </Table>}
      {tab === "Clients" && <button disabled={draft.clients.length >= 10} onClick={() => set("clients", [...draft.clients, {
        id: newId(draft.clients.map((c) => c.id), "client"), name: "New client", slo: 99.9, reserve_pct: 20, planned_counts: true,
        window_days: [1, 3], extra_days: [], notice_days: 1, freeze_from: null, freeze_to: null }])}>Add a client</button>}

      {tab === "Engineers" && <Table heads={["Engineer", "Hours in week 1", "Hours in week 2", "Has access to", ""]}>
        {draft.engineers.map((p, i) => <tr key={p.id}>
          <td><input aria-label="Engineer" maxLength={60} value={p.name} onChange={(e) => people(i, { name: e.target.value })} /></td>
          {[0, 1].map((w) => <td key={w}><Num name={`Hours in week ${w + 1}`} value={p.hours[w]} to={(v) => people(i, { hours: p.hours.map((h, k) => (k === w ? v : h)) })} /></td>)}
          <td className="days">{draft.clients.map((c) => <label key={c.id}><input type="checkbox" checked={p.access.includes(c.id)}
            onChange={() => people(i, { access: flip(p.access, c.id) })} />{c.name}</label>)}</td>
          <td><button onClick={() => set("engineers", drop(draft.engineers, i))}>Remove</button></td></tr>)}
      </Table>}
      {tab === "Engineers" && <p className="soft">Enter the hours left for changes, after on-call and other work.</p>}
      {tab === "Engineers" && <button disabled={draft.engineers.length >= 12} onClick={() => set("engineers", [...draft.engineers, {
        id: newId(draft.engineers.map((c) => c.id), "e"), name: "New engineer", hours: [20, 20], access: [] }])}>Add an engineer</button>}

      {tab === "Outages" && <Table heads={["Client", "Day", "Minutes down", "What happened", ""]}>
        {draft.incidents.map((x, i) => <tr key={i}>
          <td>{pickClient(x.client, (v) => outages(i, { client: v }))}</td>
          <td><input aria-label="Day" type="date" max={draft.start} value={x.date} onChange={(e) => outages(i, { date: e.target.value })} /></td>
          <td><Num name="Minutes down" value={x.minutes} to={(v) => outages(i, { minutes: v })} /></td>
          <td><input aria-label="What happened" className="wide" maxLength={90} value={x.note} onChange={(e) => outages(i, { note: e.target.value })} /></td>
          <td><button onClick={() => set("incidents", drop(draft.incidents, i))}>Remove</button></td></tr>)}
      </Table>}

      {tab === "Outages" && <button disabled={draft.incidents.length >= 100} onClick={() => set("incidents", [...draft.incidents,
        { client: draft.clients[0].id, date: draft.start, minutes: 5, note: "" }])}>Add an outage</button>}

      {tab === "Rules" && <div className="card">
        <label>First day of the plan<input type="date" value={draft.start} onChange={(e) => set("start", e.target.value)} /></label>
        <Table heads={["Kind", "Days allowed after it is found", "Points lost when its date is missed"]}>
          {Object.entries(draft.points).map(([k, v]) => <tr key={k}><th>{RANKS[k]}</th>
            <td>{k in draft.days ? <Num name={`Days for ${RANKS[k]}`} value={draft.days[k]} to={(n) => set("days", { ...draft.days, [k]: n })} /> : "the promised day"}</td>
            <td><Num name={`Points for ${RANKS[k]}`} value={v} to={(n) => set("points", { ...draft.points, [k]: n })} /></td></tr>)}
        </Table>
        <p className="soft">The plan with the fewest points lost wins. A change left out of the plan costs half as much again as a
          late one, and each day late adds 2%. A reliability fix earns 1 point for each minute it prevents. Work due after the
          two weeks earns 1 point if it fits. One engineer works for one client a day.</p></div>}

      {tab === "Paste a list" && <PasteList week={week} busy={busy} change={change} />}
      {tab !== "Paste a list" && <div className="row"><button className="go" disabled={!dirty || busy} onClick={() => void change(restart(draft, week.start), "Your edits.")}>Plan again</button>
        {dirty && <><button onClick={() => setDraft(week)}>Drop my edits</button><span className="soft">Edited, not planned yet.</span></>}</div>}
    </section>
  );
}

function PasteList({ week, busy, change }: Omit<Props, "plan">) {
  const [text, setText] = useState(() => toCsv(week));
  const [error, setError] = useState("");
  const load = async () => {
    setError("");
    try { await change(await call<Week>("/api/changes", { week, text }), "Pasted list loaded."); }
    catch (e) { setError((e as Error).message); }
  };
  return (
    <div className="card">
      <p>One change on each line, separated by commas, semicolons or tabs. Kinds: {Object.keys(RANKS).join(", ")}. The date is the day a flaw
        was found, or the day promised.</p>
      <textarea aria-label="List of changes" rows={14} spellCheck={false} maxLength={50000} value={text} onChange={(e) => setText(e.target.value)} />
      {error && <p className="error" role="alert">{error}</p>}
      <div className="row"><button className="go" disabled={busy || !text.trim()} onClick={() => void load()}>Load this list</button>
        <button onClick={() => setText(toCsv(week))}>Show the current list</button></div>
    </div>
  );
}

function Table({ heads, children }: { heads: string[]; children: ReactNode }) {
  return <div className="scroll"><table><thead><tr>{heads.map((h, i) => <th key={i}>{h}</th>)}</tr></thead><tbody>{children}</tbody></table></div>;
}

function Num({ name, value, to }: { name: string; value: number; to: (v: number) => void }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText((t) => (Number(t) === value && t !== "" ? t : String(value))), [value]);
  return <input aria-label={name} type="number" min="0" step="any" value={text}
    onChange={(e) => { setText(e.target.value); if (e.target.value !== "") to(Number(e.target.value)); }}
    onBlur={() => { if (text === "") setText(String(value)); }} />;
}
