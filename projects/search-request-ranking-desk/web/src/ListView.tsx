import { useMemo, useState } from "react";
import type { Update } from "./App";
import { mondayNote } from "./engine/handover";
import { KINDS, num, usd } from "./engine/forecast";
import { costsOfYes, MAX_DAYS, MAX_REQUESTS, TEAMS, type Entry, type Plan, type Status } from "./engine/plan";
import type { Team, WorkRequest } from "./engine/types";
import { why } from "./engine/view";
import { RequestDetail } from "./RequestDetail";
import { RequestForm } from "./RequestForm";
import type { State } from "./store";
import { Copy, NumberBox } from "./ui";

const HEADS: Record<Status, [string, string]> = {
  now: ["This month", "The set worth most within your teams' days, best return on the days first"],
  wait: ["Waiting", "Worth doing, but it would push out something worth more"],
  held: ["Held by the claims check", "Not written until the wording is safe"],
  none: ["No case for it", "The search data does not support it"],
};
const TEAM_LABEL: Record<Team, string> = { dev: "Developer days", content: "Content days", seo: "SEO days" };

export function ListView({ state, plan, update }: { state: State; plan: Plan; update: Update }) {
  const { desk, loud } = state, s = desk.settings;
  const [open, setOpen] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  const [note, setNote] = useState(false);
  const costs = useMemo(() => costsOfYes(desk), [desk]);
  const reason = (e: Entry) => why(e, plan, costs[e.id], desk);
  const now = plan.entries.filter((e) => e.status === "now").length;
  const add = (r: WorkRequest) => { update(`Added "${r.title}"`, (x) => ({ ...x, desk: { ...x.desk, requests: [...x.desk.requests, r] } })); setAdding(false); setOpen(r.id); };
  const rankLoud = () => { update(`Ranked "${loud!.title}"`, (x) => ({ ...x, loud: null, desk: { ...x.desk, requests: [...x.desk.requests, loud!] } })); setOpen("loud"); };
  const setDays = (t: Team, n: number) => update(`${TEAM_LABEL[t]} set to ${n}`, (x) => ({ ...x, desk: { ...x.desk, settings: { ...x.desk.settings, capacity: { ...x.desk.settings.capacity, [t]: n } } } }));

  return (
    <>
      <section className="lead">
        <h1>{now ? <>{now === 1 ? "Do this one" : `Do these ${now}`} first: <span>{num(plan.visits)} more non-branded visits a month</span>, {usd(plan.value)} by week 26</> : "Nothing fits this month"}</h1>
        {plan.heldValue > 0 && <p>{usd(plan.heldValue)} more is waiting on wording the claims check will not pass.</p>}
        {plan.pinsDropped.length > 0 && <p className="error" role="alert">Some of your "do it anyway" picks do not fit the days you have: {plan.pinsDropped.map((id) => `"${plan.entries.find((e) => e.id === id)?.title}"`).join(", ")}</p>}
        <div className="days">
          {TEAMS.map((t) => (
            <div key={t}>
              <NumberBox label={TEAM_LABEL[t]} value={s.capacity[t]} max={MAX_DAYS} step={0.5} onChange={(n) => setDays(t, n)} />
              <small className="muted">{plan.used[t]} used. {plan.nextDay[t] >= 1 ? `One more day adds ${usd(plan.nextDay[t])}` : "One more day adds nothing"}</small>
            </div>
          ))}
        </div>
      </section>

      {loud && (
        <section className="loud">
          <div><small>New request from the {loud.from}, marked urgent</small><strong>{loud.title}</strong><span className="muted">"The home page gets {num(desk.rows.filter((r) => loud.pages.includes(r.page)).reduce((a, r) => a + r.impressions, 0))} search impressions a month!" Asks for {loud.days.dev} developer, {loud.days.content} content and {loud.days.seo} SEO days.</span></div>
          <button className="primary" onClick={rankLoud}>Rank this request</button>
        </section>
      )}

      <div className="tools">
        <button onClick={() => setAdding(!adding)} aria-expanded={adding} disabled={desk.requests.length >= MAX_REQUESTS}>Add a request</button>
        <button onClick={() => setNote(!note)} aria-expanded={note}>Monday note</button>
      </div>
      {adding && <section className="panel"><RequestForm label="Rank it" onSave={add} onCancel={() => setAdding(false)} /></section>}
      {note && <section className="panel"><Copy text={mondayNote(plan, reason)} label="Copy note" /><pre>{mondayNote(plan, reason)}</pre></section>}

      <div className="list" role="list">
        {(Object.keys(HEADS) as Status[]).map((status) => {
          const rows = plan.entries.filter((e) => e.status === status);
          if (!rows.length) return null;
          return (
            <div key={status} className={`group ${status}`}>
              <div className="grouphead"><h2>{HEADS[status][0]}</h2><span className="muted">{HEADS[status][1]}</span></div>
              {rows.map((e) => {
                const isOpen = e.members.some((m) => m.request.id === open), [m] = e.members;
                return (
                  <div key={e.id} role="listitem" className={`entry${isOpen ? " open" : ""}`}>
                    <button className="row" aria-expanded={isOpen} onClick={() => setOpen(isOpen ? null : m.request.id)}>
                      <span className="rank">{e.rank}</span>
                      <span className="what"><strong>{e.title}</strong>
                        <small className="muted">{KINDS[m.request.kind].name} · {m.forecast.shop ? "Shop" : "Health site"}{e.members.length === 1 && m.request.from ? ` · asked by ${m.request.from}` : ""}{e.pinned ? " · do it anyway" : ""}</small>
                        <span className="why">{reason(e)}</span></span>
                      <span className="fig"><b>{usd(e.value)}</b><small>by week 26</small></span>
                      <span className="fig"><b>+{num(e.visits)}</b><small>visits a month</small></span>
                      <span className="fig teams"><b>{TEAMS.map((t) => e.days[t]).join(" / ")}</b><small>dev / content / SEO days</small></span>
                    </button>
                    {isOpen && <RequestDetail entry={e} state={state} update={update} cost={costs[e.id]} />}
                  </div>
                );
              })}
            </div>
          );
        })}
        {!plan.entries.length && <p>No requests yet. Press "Add a request" or load a list under "Data and rules".</p>}
      </div>
    </>
  );
}
