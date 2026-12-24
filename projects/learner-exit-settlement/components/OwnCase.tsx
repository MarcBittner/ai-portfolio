"use client";
import { useState, type FormEvent } from "react";
import type { Detail } from "@/lib/workspace";
import { call, Refused } from "./api";

const START = {
  rule: "by_day", term_start: "2026-09-01", term_end: "2026-12-18", count_day: "2026-10-01", released: "1200.00", left_on: "2026-10-14", notice_on: "2026-10-30",
  activity: "2026-09-05, order, Chemistry set, 310.00, paid\n2026-10-09, claim, Chess lessons, 80.00, review\n2026-10-20, claim, Camera, 240.00, paid\n2026-10-31, claim, Headphones, 59.90, paid\n2026-09-15, renewal, Reading app, 12.00, active",
};

export default function OwnCase({ lost }: { lost: (m: string) => Promise<void> }) {
  const [f, setF] = useState(START);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const send = async (e: FormEvent) => {
    e.preventDefault(); setBusy(true); setError("");
    try { window.location.hash = (await call<Detail>("/api/cases", f)).case.id; }
    catch (x) { if ((x as Refused).status === 404) await lost((x as Refused).message); else setError((x as Error).message); setBusy(false); }
  };
  const field = (k: keyof typeof START, label: string, type = "date") =>
    <label>{label}<input type={type} value={f[k]} inputMode={type === "text" ? "decimal" : undefined} onChange={(e) => setF({ ...f, [k]: e.target.value })} /></label>;
  return <>
    <p><a className="button" href="#">All cases</a></p>
    <section>
      <h2>Your own case</h2>
      <p className="soft">Leave names out. The case is kept for this visit only and is gone after a reset.</p>
      <form onSubmit={send}>
        <div className="fields">
          <label>The program earns the money<select value={f.rule} onChange={(e) => setF({ ...f, rule: e.target.value })}>
            <option value="by_day">by day enrolled</option><option value="count_day">if enrolled on the count day</option><option value="by_month">by month started</option></select></label>
          {f.rule === "count_day" && field("count_day", "Count day")}
          {field("released", "Money released, in dollars", "text")}{field("term_start", "Term starts")}{field("term_end", "Term ends")}
          {field("left_on", "First day no longer enrolled")}{field("notice_on", "Notice came on")}
        </div>
        <label className="text">Activity, one line each: date, kind, what, amount, state
          <textarea rows={7} spellCheck={false} value={f.activity} onChange={(e) => setF({ ...f, activity: e.target.value })} /></label>
        <p className="soft">An <b>order</b> is paid, ordered or shipped. A <b>claim</b> is paid, sent, review or approved. A <b>renewal</b> is active.</p>
        {error && <p className="error" role="alert">{error}</p>}
        <button className="main" disabled={busy}>Work out this case</button>
      </form>
    </section>
  </>;
}
