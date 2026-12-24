import { Fragment, useRef, useState } from "react";
import { Detail } from "./Detail";
import { RequestForm } from "./RequestForm";
import type { Apply, Item, Plan, Status, Workspace } from "./types";
import { csv, KIND_NAMES, money, nextId, num, TEAM_NAMES, TEAMS } from "./view";

interface Props {
  ws: Workspace; plan: Plan; apply: Apply; selected: string; select: (id: string) => void; openResults: () => void;
}

const ORDER: Status[] = ["do", "next", "held", "blocked", "drop"];
const LEADS: Record<Status, string> = {
  do: "", next: "The month is full here. Below this line, something above would have to leave.",
  held: "On hold: waits for other work", blocked: "Stopped: cannot start as asked", drop: "Not worth doing on these numbers",
};

function Hours({ item }: { item: Item }) {
  return <>{TEAMS.filter((t) => item.hours[t]).map((t) => <span key={t} className="hours">{item.hours[t]} {t}</span>)}</>;
}

export function ListTab({ ws, plan, apply, selected, select, openResults }: Props) {
  const [adding, setAdding] = useState(false);
  const side = useRef<HTMLDivElement>(null);
  const { totals } = plan;
  const month = plan.items.filter((i) => i.status === "do").length;

  function open(id: string) {
    select(id);
    setAdding(false);
    if (window.innerWidth < 1100) requestAnimationFrame(() => side.current?.scrollIntoView({ behavior: "smooth", block: "start" }));
  }
  function download() {
    const url = URL.createObjectURL(new Blob([csv(plan)], { type: "text/csv" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: "search-work-list.csv" });
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  const has = (id: string, title: string) => ws.requests.some((r) => r.id === id && r.title === title);
  const sample = has("R-01", "Rewrite the titles on the insulin guides") && has("R-08", "New title for the berberine product page")
    && has("R-02", "Home page rebuild around the video series");

  return (
    <>
      <section className="top">
        <p className="lead">
          {ws.requests.length} requests promise <b>{num(totals.asked)}</b> clicks a month.
          {" "}The {month} {month === 1 ? "job" : "jobs"} that fit bring <b>{num(totals.month_clicks)}</b>, plus{" "}
          <b>{num(totals.month_views)}</b> views of AI answers that cite us. After paying for the hours that is{" "}
          <b>{money(totals.month_value)}</b> a month.
        </p>
        <div className="teams">
          {TEAMS.map((t) => {
            const team = plan.teams[t];
            return (
              <div key={t}>
                <label htmlFor={`have-${t}`}>{TEAM_NAMES[t]} hours</label>
                <HoursInput key={team.have} id={`have-${t}`} value={team.have}
                  save={(v) => apply((w) => ({ ...w, settings: { ...w.settings, [t]: v } }))} />
                <meter min={0} max={Math.max(team.have, 0.01)} value={team.used} aria-label={`${TEAM_NAMES[t]} hours used`} />
                <small>{team.used} used, {team.asked} asked for{team.price > 1.05 && `, so one counts as ${team.price.toFixed(1)}`}</small>
              </div>
            );
          })}
        </div>
      </section>
      {sample && (
        <p className="path">
          <b>Start here:</b>
          <button className="link" onClick={() => open("R-01")}>1. Why 9,000 clicks is not 9,000</button>
          <button className="link" onClick={() => open("R-08")}>2. Get a stopped title through</button>
          <button className="link" onClick={() => open("R-02")}>3. Price a forced home page rebuild</button>
          <button className="link" onClick={openResults}>4. See if last month’s work paid</button>
        </p>
      )}
      {plan.pin_note && <p className="error">{plan.pin_note}</p>}
      <div className="split">
        <section>
          <div className="row between">
            <h2>Ranked for this month</h2>
            <span className="row">
              <button className="plain" onClick={download}>Download list</button>
              <button onClick={() => { setAdding(true); if (window.innerWidth < 1100) requestAnimationFrame(() => side.current?.scrollIntoView()); }}
                disabled={ws.requests.length >= 40}>Add a request</button>
            </span>
          </div>
          <div className="scroll">
            <table className="list">
              <thead>
                <tr><th>#</th><th>Request</th><th className="n">Asked</th><th className="n">Counted</th><th className="n">Worth a month</th><th>Hours</th></tr>
              </thead>
              <tbody>
                {ORDER.map((status) => {
                  const items = plan.items.filter((i) => i.status === status);
                  return items.length > 0 && (
                    <Fragment key={status}>
                      {LEADS[status] && <tr className={`cut ${status}`}><td colSpan={6}>{LEADS[status]}</td></tr>}
                      {items.map((i) => {
                        const request = ws.requests.find((r) => r.id === i.members[0]);
                        const on = !adding && (i.id === selected || i.members.includes(selected));
                        return (
                          <tr key={i.id} className={on ? "on" : ""} onClick={() => open(i.id)}>
                            <td className="rank">{i.rank ?? "–"}</td>
                            <td>
                              <button className="link title" aria-pressed={on} onClick={(e) => { e.stopPropagation(); open(i.id); }}>{i.title}</button>
                              <small>
                                {i.id} · {i.members.length > 1 ? i.members.join(", ") : request && `${KIND_NAMES[request.kind]}${request.asked_by ? ` · ${request.asked_by}` : ""}`}
                                {i.pinned && <b className="forced"> Forced</b>}
                              </small>
                            </td>
                            <td className="n">{i.asked ? num(i.asked) : "–"}</td>
                            <td className="n"><b>{status === "blocked" ? "–" : num(i.clicks)}</b>
                              {i.views > 0 && status !== "blocked" && <small>{num(i.views)} AI views</small>}</td>
                            <td className="n">{status === "blocked" ? "–" : money(i.value)}</td>
                            <td><Hours item={i} /></td>
                          </tr>
                        );
                      })}
                    </Fragment>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
        <div className="side" ref={side}>
          {adding ? (
            <section className="card">
              <h2>Add a request</h2>
              <p>It is ranked against everything already on the list.</p>
              <RequestForm ws={ws} start={{ id: nextId(ws), title: "", kind: "refresh", places: 2 }} action="Rank it"
                cancel={() => setAdding(false)}
                save={async (r) => {
                  const ok = await apply((w) => ({ ...w, requests: [...w.requests, r] }));
                  if (ok) open(r.id);
                  return ok;
                }} />
            </section>
          ) : <Detail key={selected + (ws.requests.find((r) => r.id === selected)?.wording ?? "")} ws={ws} plan={plan} apply={apply} selected={selected} select={open} />}
        </div>
      </div>
    </>
  );
}

function HoursInput({ id, value, save }: { id: string; value: number; save: (v: number) => Promise<boolean> }) {
  const [text, setText] = useState(String(value));
  async function done() {
    const v = Number(text);
    if (text.trim() === "" || !Number.isFinite(v) || v < 0 || v > 2000) setText(String(value));
    else if (v !== value && !(await save(v))) setText(String(value));
  }
  return <input id={id} type="number" min={0} max={2000} value={text} onChange={(e) => setText(e.target.value)} onBlur={() => void done()}
    onKeyDown={(e) => { if (e.key === "Enter") void done(); }} />;
}
