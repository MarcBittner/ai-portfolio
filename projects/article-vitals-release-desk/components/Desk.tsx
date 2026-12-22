"use client";

import { useMemo, useState } from "react";
import { format, impacts, signed, vitals } from "@/lib/attribution";
import { Deploy, ENGINEERS, TEAMS, scorecard } from "@/lib/delivery";
import { PROPOSED, approvable, fixed, review } from "@/lib/review";
import { BUDGET, METRICS, Metric, NOW_MINUTE, PAGE_TYPES, RELEASES, samples } from "@/lib/traffic";

const NAMES: Record<Metric, string> = { lcp: "Largest paint (LCP)", inp: "Tap response (INP)", cls: "Layout shift (CLS)" };
const WATCH = 60;

const clock = (m: number) => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;

export default function Desk() {
  const [measured, setMeasured] = useState(false);
  const [rolled, setRolled] = useState<Record<string, number>>({});
  const [owner, setOwner] = useState<string | null>(null);
  const [change, setChange] = useState(PROPOSED);
  const [approved, setApproved] = useState(false);

  const before = useMemo(() => samples(), []);
  const done = Object.keys(rolled).length > 0;
  const now = done ? NOW_MINUTE + WATCH : NOW_MINUTE;
  const traffic = useMemo(() => samples(rolled, now), [rolled, now]);
  const found = useMemo(() => impacts(before), [before]);
  const culprit = found.find((f) => f.cause.length)!;
  const restored = done && METRICS.every((m) => vitals(traffic, ["Article"], NOW_MINUTE, now)[m] <= BUDGET[m]);
  const incident: Deploy[] = done
    ? [{ team: "Revenue platforms", leadHours: 70, failed: true, restoreMinutes: NOW_MINUTE - culprit.release.minute }]
    : [];
  const checks = review(change);

  function reset() {
    setMeasured(false);
    setRolled({});
    setOwner(null);
    setChange(PROPOSED);
    setApproved(false);
  }

  return (
    <main>
      <header>
        <p className="kicker">Breaking news · traffic 4x normal · {clock(now)}</p>
        <h1>{restored ? "Article pages are back inside budget" : "Article pages got slow this morning. Which release did it?"}</h1>
        <p>
          Four releases went out to the Next.js front end, WordPress VIP, the Python content API and the ad stack. Measure
          each one, undo the right one, review the fix and see which team needs help.
        </p>
        <button className="ghost" onClick={reset}>Reset the morning</button>
      </header>

      <section>
        <h2>1. Core Web Vitals, 75th percentile {done ? "after the rollback" : "since 10:40"}</h2>
        <div className="scroll">
          <table>
            <thead>
              <tr><th>Page type</th>{METRICS.map((m) => <th key={m}>{NAMES[m]}</th>)}</tr>
            </thead>
            <tbody>
              {PAGE_TYPES.map((p) => {
                const v = vitals(traffic, [p], done ? NOW_MINUTE : RELEASES[3].minute, now);
                return (
                  <tr key={p}>
                    <th>{p}</th>
                    {METRICS.map((m) => (
                      <td key={m} className={v[m] > BUDGET[m] ? "bad" : "good"}>
                        {format(m, v[m])} {v[m] > BUDGET[m] ? "over" : "ok"}
                      </td>
                    ))}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <p className="note">Budgets: LCP 2.50 s, INP 200 ms, CLS 0.100.</p>
      </section>

      <section>
        <h2>2. Releases today</h2>
        <button onClick={() => setMeasured(true)}>Measure each release</button>
        <div className="scroll">
          <table>
            <thead>
              <tr><th>Time</th><th>System</th><th>Release</th><th>Pages</th>{measured && <><th>LCP change</th><th>CLS change</th><th>Verdict</th></>}<th>Action</th></tr>
            </thead>
            <tbody>
              {found.map(({ release: r, change: c, cause }) => (
                <tr key={r.id} className={measured && cause.length ? "culprit" : ""}>
                  <td>{r.time}</td>
                  <td>{r.system}</td>
                  <td className="wrap">{r.title}</td>
                  <td className="wrap">{r.pages.join(", ")}</td>
                  {measured && (
                    <>
                      <td>{signed("lcp", c.lcp)}</td>
                      <td>{signed("cls", c.cls)}</td>
                      <td>{cause.length ? "Cause" : "Not the cause"}</td>
                    </>
                  )}
                  <td>
                    {rolled[r.id] !== undefined ? (
                      <span>{r.flag ? "Switched off" : "Rolled back"} {clock(rolled[r.id])}</span>
                    ) : (
                      <button disabled={!measured} onClick={() => setRolled({ ...rolled, [r.id]: NOW_MINUTE })}>
                        {r.flag ? "Switch off flag" : "Roll back"} {r.id}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="note">
          Each change is measured on the pages the release touched, minus the change on pages it did not touch, so a
          traffic swing is not blamed on a release.
        </p>
        {done && (
          <p className={restored ? "banner good" : "banner bad"} role="status">
            {restored
              ? `Restored. Time to restore: ${NOW_MINUTE - culprit.release.minute} minutes from the ${culprit.release.time} release.`
              : "Article pages are still over budget an hour later. That release was not the cause."}
          </p>
        )}
      </section>

      <section>
        <h2>3. Review the fix before it ships again</h2>
        <p>
          Pull request: <b>Header bidding, second attempt</b>. Written with an AI coding assistant. Approval needs every
          check to pass.
        </p>
        <ul className="checks">
          {checks.map((c) => (
            <li key={c.rule} className={c.pass ? "good" : "bad"}>
              <b>{c.pass ? "Pass" : "Fail"}</b> {c.area}: {c.rule}
            </li>
          ))}
        </ul>
        <div className="row">
          <button onClick={() => { setChange(fixed(change)); setApproved(false); }}>Apply requested changes</button>
          <label>
            Human reviewer{" "}
            <select value={change.humanReviewer} onChange={(e) => { setChange({ ...change, humanReviewer: e.target.value }); setApproved(false); }}>
              <option value="">Nobody yet</option>
              {ENGINEERS.map((n) => <option key={n}>{n}</option>)}
            </select>
          </label>
          <button disabled={!approvable(change)} onClick={() => setApproved(true)}>Approve design</button>
        </div>
        {approved && <p className="banner good" role="status">Approved. Ships behind a flag to 5% of article readers first.</p>}
      </section>

      <section>
        <h2>4. Delivery and ownership by team, last four weeks</h2>
        <div className="scroll">
          <table>
            <thead>
              <tr><th>Team</th><th>Owns</th><th>Deploys a week</th><th>Lead time</th><th>Change failure rate</th><th>Time to restore</th><th>On call</th></tr>
            </thead>
            <tbody>
              {scorecard(incident).map((s) => {
                const team = TEAMS.find((t) => t.name === s.team)!;
                const onCall = team.onCall ?? owner;
                return (
                  <tr key={s.team}>
                    <th>{s.team}</th>
                    <td>{team.systems}</td>
                    <td>{s.perWeek.toFixed(1)}</td>
                    <td>{Math.round(s.leadHours)} h</td>
                    <td className={s.failureRate > 0.15 ? "bad" : ""}>{Math.round(s.failureRate * 100)}%</td>
                    <td className={s.restoreMinutes > 60 ? "bad" : ""}>{Math.round(s.restoreMinutes)} min</td>
                    <td className={onCall ? "" : "bad"}>
                      {onCall ?? (
                        <select aria-label={`Assign on call for ${s.team}`} value="" onChange={(e) => setOwner(e.target.value)}>
                          <option value="">No owner. Assign</option>
                          {ENGINEERS.map((n) => <option key={n}>{n}</option>)}
                        </select>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
      <footer>Every reader sample, release, team and name here is invented. Your changes stay in this browser tab.</footer>
    </main>
  );
}
