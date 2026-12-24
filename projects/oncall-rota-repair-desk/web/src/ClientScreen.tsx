import { useEffect, useRef, useState } from "react";
import { ask } from "./api";
import type { DeskProps } from "./App";
import { WaysOut } from "./RotaScreen";
import type { NewClient } from "./types";
import { count, money, num, response } from "./view";

export function ClientScreen({ plan, use, fail }: DeskProps) {
  const [app, setApp] = useState({ name: "Clinic Scheduling", client: "Lakeshore Clinics", dayCalls: "1", nightCalls: "1", hoursPerCall: "2" });
  const [known, setKnown] = useState<string[]>(["Dana Whitlock", "Marcus Oyelaran", "Ananya Rao", "Meera Nair"].filter((n) => plan.team.some((e) => e.name === n)));
  const [answer, setAnswer] = useState<NewClient | null>(null);
  const [busy, setBusy] = useState(false);
  const turn = useRef(0);
  useEffect(() => { turn.current++; setAnswer(null); }, [plan, app, known]);

  const send = async () => {
    const mine = ++turn.current;
    setBusy(true);
    try {
      const r = await ask<NewClient>("new-client", {
        plan, knownBy: known,
        app: { name: app.name.trim(), client: app.client.trim(), stack: "", responseMinutes: 15, dayCalls: Number(app.dayCalls), nightCalls: Number(app.nightCalls), hoursPerCall: Number(app.hoursPerCall) },
      });
      if (mine === turn.current) setAnswer(r);
    } catch (e) { fail(e); } finally { setBusy(false); }
  };
  const field = (label: string, key: keyof typeof app, numeric = false) => (
    <label>{label}<input value={app[key]} type={numeric ? "number" : "text"} min={0} step="any" maxLength={60} onChange={(e) => setApp({ ...app, [key]: e.target.value })} /></label>
  );
  const taken = plan.apps.some((a) => a.name === app.name.trim());

  return (
    <>
      <section>
        <h2>Which service level can we promise this client?</h2>
        <p>Sales wants to sign a support agreement. Describe the application and see what each level does to the rota, the contracts and the budget.</p>
        <div className="fields across">
          {field("Application", "name")}{field("Client", "client")}{field("Day calls a week", "dayCalls", true)}{field("Night calls a week", "nightCalls", true)}{field("Hours per call", "hoursPerCall", true)}
        </div>
        <fieldset>
          <legend>Who can already fix it</legend>
          <div className="row">
            {plan.team.map((e) => (
              <label key={e.name} className="tick"><input type="checkbox" checked={known.includes(e.name)} onChange={() => setKnown(known.includes(e.name) ? known.filter((n) => n !== e.name) : [...known, e.name])} /> {e.name}</label>
            ))}
          </div>
        </fieldset>
        <button className="main" disabled={busy || !app.name.trim() || taken} onClick={send}>{busy ? "Trying each level…" : "Test the three levels"}</button>
        {taken && <p className="soft">{app.name} is in your agreements now. Change the name to test another one.</p>}
      </section>
      {answer && answer.holesToday > 0 && (
        <p className="errors">Your present terms already break {count(answer.holesToday, "promise")} whatever the rota. Fix that on the Rota screen first, or the answer below blames this client for old problems.</p>
      )}
      {answer && (
        <div className="terms">
          {answer.terms.map((t) => (
            <section key={t.responseMinutes} className={t.holes ? "no" : "yes"}>
              <h2>{response(t.responseMinutes)}</h2>
              <p className="answer">{t.holes === 0 ? "Yes, with today's team" : t.waysOut[0]?.holesLeft === 0 ? "Only if something changes first" : "No"}</p>
              <p>
                {t.holes ? `${count(t.holes, "promise")} broken in ${count(plan.weeks, "week")}.` : "Every promise kept."}{t.emptySeats > 0 && ` ${count(t.emptySeats, "seat")} left empty.`}{" "}
                On-call cost {money(t.cost)} of {money(plan.budget)}, {t.extraCost < 0 ? `${money(-t.extraCost)} less` : `${money(t.extraCost)} more`} than without this client{t.cost > plan.budget ? <b className="bad-text">, {money(t.cost - plan.budget)} over budget</b> : ""}.
              </p>
              {t.responseMinutes === 0 && <p className="soft">Not on this rota or in this cost: about {num(Number(app.dayCalls) * Number(app.hoursPerCall) * plan.weeks)} h of daytime calls over the plan. They come out of support hours.</p>}
              {t.broken.length > 0 && <ul className="small">{t.broken.map((b) => <li key={b}>{b}</li>)}</ul>}
              {t.waysOut.length > 0 && <>
                <h3>{t.waysOut[0].holesLeft === 0 ? "What would make it work" : "Nothing tried closes it. The nearest:"}</h3>
                <WaysOut ways={t.waysOut} budget={plan.budget} label="Add client and do this" apply={(w) => use(w.plan, `${app.name} is in the agreements at ${response(t.responseMinutes)}. ${w.label}. The rota itself has not moved yet.`)} />
              </>}
              {t.holes === 0 && <button onClick={() => use(t.plan, `${app.name} is in the agreements at ${response(t.responseMinutes)}. The rota itself has not moved yet.`)}>Add to the agreements</button>}
            </section>
          ))}
        </div>
      )}
    </>
  );
}
