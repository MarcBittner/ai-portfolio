import { useState } from "react";
import { judge } from "./engine";
import type { Decision } from "./engine";
import { endOf, num, pct, stageOf, stages } from "./io";
import type { Experiment, Release as Check } from "./sample";

export default function Release({ x, d, signed, set, sign }: { x: Experiment; d: Decision; signed: boolean; set: (r: Check) => void; sign: () => void }) {
  const r = x.release;
  const [missing, setMissing] = useState<string[]>([]);
  const [seen, setSeen] = useState(""), [calls, setCalls] = useState("");
  // Providers that are kept out get no rollout, so their homes and their calls do not count here.
  const kept = d.keepOut.length ? judge(x.log, { ...x.plan, leaveOut: [...(x.plan.leaveOut ?? []), ...d.keepOut.map((value) => ({ field: "provider" as const, value }))] }, endOf(x.log)) : d.judged;
  const { rate, stages: list } = stages({ ...d, judged: kept }, kept.perDay);
  const open = [!r.switchTested && "The switch-off has not been tried.", !r.oldReads && "The old version cannot read what the new one saves.", !r.notes && "The notes for support are not updated.", !r.watcher.trim() && "Nobody is named to watch the first two days."].filter(Boolean) as string[];
  const n = Number(seen), k = Number(calls), whole = /^\d{1,6}$/;
  const ready = whole.test(seen) && whole.test(calls) && n > 0 && k <= n;
  const line = ready ? stageOf(n, rate, 1).line : 0;
  const tick = (key: "switchTested" | "oldReads" | "notes", text: string) => <label className="check"><input type="checkbox" checked={r[key]} onChange={(e) => { setMissing([]); set({ ...r, [key]: e.target.checked }); }} /><span>{text}</span></label>;
  return (
    <section className="open">
      <h2>Release check: {x.name}</h2>
      <p>A test that wins can still be unsafe to ship. Sign only when it can go back.</p>
      {tick("switchTested", "We switched it off on a test phone, and the old steps came back without an app update.")}
      {tick("oldReads", "The old version can read everything the new one saves.")}
      {tick("notes", "Release notes and the notes for support agents are updated.")}
      <label className="narrow">Who watches the first two days<input maxLength={60} value={r.watcher} onChange={(e) => { setMissing([]); set({ ...r, watcher: e.target.value }); }} /></label>
      <div className="btns"><button className="main" disabled={signed} onClick={() => (open.length ? setMissing(open) : sign())}>{signed ? "Signed off" : "Sign off the release"}</button></div>
      {!signed && missing.length > 0 && <div className="verdict v-stop" role="alert"><b>Not signed.</b> {missing.join(" ")}</div>}
      {signed && <>
        <p className="verdict v-ship"><b>Safe to ship and safe to take back.</b> {r.watcher.trim()} watches{d.keepOut.length ? `. The switch stays off at ${d.keepOut.join(", ")}` : ""}.</p>
        <h3>Rollout: when to go back</h3>
        <p>First-time fixes need {x.plan.window} days to show. Calls within a day show at once. In the test, {pct(rate)} of homes with the new version asked for help again within a day.</p>
        <div className="scroll"><table className="wide"><thead><tr><th>Stage, two days each</th><th>Homes expected</th><th>Roll back at this many calls</th><th>Catches, 9 times in 10</th></tr></thead>
          <tbody>{list.map((s) => <tr key={s.share}><td>{pct(s.share).replace(".0", "")} of homes</td><td>{num(s.homes)}</td><td>{s.line > s.homes ? "too few homes for an alarm" : num(s.line)}</td><td>{s.line > s.homes ? "nothing yet" : `a rise to ${pct(s.catches)}`}</td></tr>)}</tbody></table></div>
        <p className="small">Homes expected come from the traffic in the log. A healthy release reaches the line in at most 1 stage of 100.</p>
        <h3>What does the rollout show?</h3>
        <div className="fields"><label>Homes so far<input inputMode="numeric" value={seen} onChange={(e) => setSeen(e.target.value.trim())} /></label><label>Calls within a day<input inputMode="numeric" value={calls} onChange={(e) => setCalls(e.target.value.trim())} /></label></div>
        <div className="btns"><button onClick={() => { setSeen(String(list[0].homes)); setCalls(String(Math.min(list[0].homes, Math.ceil(list[0].line * 1.1)))); }}>Fill in a bad first stage</button></div>
        <div role="status">{ready ? k >= line
          ? <p className="verdict v-stop"><b>Roll back now.</b> {num(k)} calls from {num(n)} homes. The line is {num(line)}. Switch it off, then look for the cause with the old version running.</p>
          : <p className="verdict v-ship"><b>Carry on.</b> {num(k)} calls from {num(n)} homes. The line is {line > n ? "out of reach with so few homes" : num(line)}.</p>
          : (seen || calls) && <p className="error">Enter whole numbers, with no more calls than homes.</p>}</div>
      </>}
    </section>
  );
}
