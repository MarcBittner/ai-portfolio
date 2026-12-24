import { useState } from "react";
import { LIMIT, newPerson } from "./importers";
import { type Change, EVIDENCE, EVIDENCE_LABEL, hours, type Plan, type Risk } from "./model";
import { dayOr } from "./note";
import { effort, type Result } from "./simulate";
import { Chip, DAY_OPTIONS, Num, Pick, Text } from "./ui";

type Edit = (f: (p: Plan) => void) => void;
const RISK: [string, string][] = [["low", "low"], ["medium", "medium"], ["high", "high"]];
const nextId = (ids: string[], prefix = ""): string => {
  let n = ids.reduce((m, i) => Math.max(m, Number(i.replace(prefix, "")) || 0), 0) + 1;
  while (ids.includes(prefix + n)) n++;
  return prefix + n;
};

export function Changes({ plan, result, edit }: { plan: Plan; result: Result; edit: Edit }) {
  const set = (id: string, over: Partial<Change>) => edit((p) => { Object.assign(p.changes.find((c) => c.id === id)!, over); });
  const people = plan.people.map((p): [string, string] => [p.id, p.name]);
  const promises: [string, string][] = [["", "not promised"], ...plan.promises.map((p): [string, string] => [p.id, p.name])];
  const canAdd = plan.people.length > 0 && plan.areas.length > 0 && plan.changes.length < LIMIT.changes;
  return (
    <>
      <div className="scroll">
        <table>
          <thead><tr><th>Change</th><th>Title</th><th>Lands</th><th>Careful read</th><th>Missing evidence</th><th>Promise</th><th>Author</th><th>Area</th><th>Risk</th><th>Lines</th><th>Days waiting</th><th>Ready</th><th /></tr></thead>
          <tbody>
            {plan.changes.map((c) => {
              const r = result.changes.get(c.id)!, n = `#${c.id}`;
              return (
                <tr key={c.id}>
                  <td className="nowrap"><Chip plan={plan} promise={c.promise} />{n}</td>
                  <td><Text label={`${n} title`} value={c.title} onChange={(title) => set(c.id, { title })} /></td>
                  <td className="nowrap">{r.held ? "stopped" : r.blocked ? "no approver" : dayOr(r.lands)}</td>
                  <td>{hours(effort(c, plan.bar))}</td>
                  <td className="nowrap">{EVIDENCE.map((e) => (
                    <label key={e} title={`Missing ${EVIDENCE_LABEL[e]}`}><input type="checkbox" checked={c.missing.includes(e)} aria-label={`${n} is missing ${EVIDENCE_LABEL[e]}`}
                      onChange={(ev) => set(c.id, { missing: EVIDENCE.filter((x) => (x === e ? ev.target.checked : c.missing.includes(x))) })} />{e}</label>))}</td>
                  <td><Pick label={`${n} promise`} value={c.promise ?? ""} options={promises} onChange={(v) => set(c.id, { promise: v || null })} /></td>
                  <td><Pick label={`${n} author`} value={c.author} options={people} onChange={(author) => set(c.id, { author })} /></td>
                  <td><Pick label={`${n} area`} value={c.area} options={plan.areas.map((a) => [a, a])} onChange={(area) => set(c.id, { area })} /></td>
                  <td><Pick label={`${n} risk`} value={c.risk} options={RISK} onChange={(v) => set(c.id, { risk: v as Risk })} /></td>
                  <td><Num label={`${n} lines`} value={c.lines} min={1} max={100000} onChange={(lines) => set(c.id, { lines })} /></td>
                  <td><Num label={`${n} days waiting`} value={c.waited} min={0} max={365} onChange={(waited) => set(c.id, { waited })} /></td>
                  <td><Pick label={`${n} ready for review`} value={String(c.ready)} options={DAY_OPTIONS} onChange={(v) => set(c.id, { ready: Number(v) })} /></td>
                  <td><button className="small" aria-label={`Remove ${n}`} onClick={() => edit((p) => { p.changes = p.changes.filter((x) => x.id !== c.id); })}>Remove</button></td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <button disabled={!canAdd} onClick={() => edit((p) => {
        p.changes.push({ id: nextId(p.changes.map((c) => c.id)), title: "New change", author: p.people[0].id, area: p.areas[0], risk: "medium", lines: 200, promise: null, ready: 0, waited: 0, missing: [] });
      })}>Add change</button>
    </>
  );
}

export function Team({ plan, edit }: { plan: Plan; edit: Edit }) {
  const [area, setArea] = useState(""), [person, setPerson] = useState(""), [promise, setPromise] = useState("");
  const areaTaken = plan.areas.some((a) => a.toLowerCase() === area.trim().toLowerCase());
  const busy = (id: string) => plan.changes.some((c) => c.author === id) || plan.repairs.some((r) => r.holder === id);
  return (
    <>
      <h3>Who may approve what</h3>
      <div className="scroll">
        <table>
          <thead><tr><th>Person</th><th>Review minutes a day</th>{plan.areas.map((a) => <th key={a}>{a}{" "}
            {!plan.changes.some((c) => c.area === a) && !plan.repairs.some((r) => r.area === a)
              && <button className="small" aria-label={`Remove area ${a}`} onClick={() => edit((p) => { p.areas = p.areas.filter((x) => x !== a); p.people.forEach((x) => { x.owns = x.owns.filter((o) => o !== a); }); })}>×</button>}</th>)}<th /></tr></thead>
          <tbody>{plan.people.map((p) => (
            <tr key={p.id}>
              <td>{p.name}</td>
              <td><Num label={`${p.name}: review minutes a day`} value={p.minutes} min={0} max={LIMIT.minutes} onChange={(m) => edit((x) => { x.people.find((y) => y.id === p.id)!.minutes = m; })} /></td>
              {plan.areas.map((a) => <td key={a}><input type="checkbox" aria-label={`${p.name} may approve ${a}`} checked={p.owns.includes(a)} onChange={(e) => edit((x) => {
                const y = x.people.find((z) => z.id === p.id)!;
                y.owns = e.target.checked ? [...y.owns, a] : y.owns.filter((o) => o !== a);
              })} /></td>)}
              <td>{busy(p.id) ? <small className="quiet">has open work</small>
                : <button className="small" aria-label={`Remove ${p.name}`} onClick={() => edit((x) => { x.people = x.people.filter((y) => y.id !== p.id); x.reviews = x.reviews.filter((r) => r.reviewer !== p.id); })}>Remove</button>}</td>
            </tr>))}</tbody>
        </table>
      </div>
      <form className="row" onSubmit={(e) => { e.preventDefault(); if (!person.trim() || plan.people.length >= LIMIT.people) return; edit((p) => { p.people.push(newPerson(person.trim(), p.people)); }); setPerson(""); }}>
        <input aria-label="New person's name" placeholder="Name" maxLength={40} value={person} onChange={(e) => setPerson(e.target.value)} />
        <button disabled={!person.trim() || plan.people.length >= LIMIT.people}>Add person</button>
      </form>
      <form className="row" onSubmit={(e) => { e.preventDefault(); if (!area.trim() || areaTaken || plan.areas.length >= LIMIT.areas) return; edit((p) => { p.areas.push(area.trim()); }); setArea(""); }}>
        <input aria-label="New area" placeholder="Area" maxLength={60} value={area} onChange={(e) => setArea(e.target.value)} />
        <button disabled={!area.trim() || areaTaken || plan.areas.length >= LIMIT.areas}>Add area</button>
        {area.trim() && areaTaken && <small className="bad">This area exists</small>}
      </form>

      <h3>Promises</h3>
      <div className="scroll">
        <table>
          <thead><tr><th>Promise</th><th>Kind</th><th /></tr></thead>
          <tbody>{plan.promises.map((p) => (
            <tr key={p.id}>
              <td><Text label={`Name of ${p.name}`} value={p.name} onChange={(name) => edit((x) => { x.promises.find((y) => y.id === p.id)!.name = name; })} /></td>
              <td><Pick label={`${p.name}: kind`} value={p.kind} options={[["roadmap", "roadmap"], ["health", "technical health"]]} onChange={(v) => edit((x) => { x.promises.find((y) => y.id === p.id)!.kind = v as "roadmap" | "health"; })} /></td>
              <td><button className="small" aria-label={`Remove ${p.name}`} onClick={() => edit((x) => {
                x.promises = x.promises.filter((y) => y.id !== p.id);
                x.changes.forEach((c) => { if (c.promise === p.id) c.promise = null; });
              })}>Remove</button></td>
            </tr>))}</tbody>
        </table>
      </div>
      <form className="row" onSubmit={(e) => { e.preventDefault(); if (!promise.trim() || plan.promises.length >= LIMIT.promises) return; edit((p) => { p.promises.push({ id: nextId(p.promises.map((x) => x.id), "promise-"), name: promise.trim(), due: 4, must: false, kind: "roadmap" }); }); setPromise(""); }}>
        <input aria-label="New promise" placeholder="What was promised" maxLength={120} value={promise} onChange={(e) => setPromise(e.target.value)} />
        <button disabled={!promise.trim() || plan.promises.length >= LIMIT.promises}>Add promise</button>
      </form>

      <h3>Flaky tests</h3>
      <p className="quiet">A flaky test is treated as a failing test: nothing merges in its area until it is fixed.</p>
      <div className="scroll">
        <table>
          <thead><tr><th>Test</th><th>Area</th><th>Who fixes it</th><th>Minutes to fix</th><th /></tr></thead>
          <tbody>{plan.repairs.map((r) => {
            const set = (over: Partial<typeof r>) => edit((p) => { Object.assign(p.repairs.find((x) => x.id === r.id)!, over); });
            return (
              <tr key={r.id}>
                <td><Text label="Flaky test name" value={r.test} onChange={(test) => set({ test })} /></td>
                <td><Pick label={`${r.test}: area`} value={r.area} options={plan.areas.map((a) => [a, a])} onChange={(v) => set({ area: v })} /></td>
                <td><Pick label={`${r.test}: who fixes it`} value={r.holder} options={plan.people.map((p) => [p.id, p.name])} onChange={(holder) => set({ holder })} /></td>
                <td><Num label={`${r.test}: minutes to fix`} value={r.minutes} min={1} max={2400} onChange={(minutes) => set({ minutes })} /></td>
                <td><button className="small" onClick={() => edit((p) => { p.repairs = p.repairs.filter((x) => x.id !== r.id); })}>Mark fixed</button></td>
              </tr>);
          })}</tbody>
        </table>
      </div>
      <button disabled={!plan.people.length || !plan.areas.length || plan.repairs.length >= LIMIT.areas} onClick={() => edit((p) => {
        p.repairs.push({ id: nextId(p.repairs.map((r) => r.id), "flaky-"), test: "New flaky test", area: p.areas[0], holder: p.people[0].id, minutes: 120 });
      })}>Add flaky test</button>

      <h3>The bar: how fast is a careful read</h3>
      <div className="row">{(["low", "medium", "high"] as const).map((r) => (
        <label key={r}>{r} risk <Num label={`Lines an hour, ${r} risk`} value={plan.bar[r]} min={50} max={2000} onChange={(n) => edit((p) => { p.bar[r] = n; })} /> lines an hour</label>))}</div>
    </>
  );
}
