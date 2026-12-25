import { useState } from "react";
import type { Do } from "./App";
import type { State } from "./api";
import { day, money } from "./view";

const EVENTS: Record<string, object> = {
  "slack.message": { id: "msg-88", channel: "commission-help", order: "A-7195", text: "Paid 10%, my contract says 16%." },
  "linear.issue": { id: "issue-31", label: "underpaid", order: "A-7201", text: "Got 12%, agreed 15%." },
  http: { id: "call-7", order: "A-7195", text: "Paid 10%, agreed 14%." },
};

export function Events({ state, busy, doIt }: { state: State; busy: boolean; doIt: Do }) {
  const [source, setSource] = useState("slack.message");
  const [text, setText] = useState(JSON.stringify(EVENTS["slack.message"], null, 2));
  const [problem, setProblem] = useState("");
  const send = async () => {
    let event: unknown;
    try {
      event = JSON.parse(text);
    } catch {
      return setProblem("This is not valid JSON.");
    }
    setProblem("");
    const e = await doIt(`events/${source}`, event, (s) => (s.known ? `This event already started run ${s.run}. It was not started twice.` : `Run ${s.run} started on version ${s.live}.`));
    if (e?.status === 422) setProblem(e.message);
  };
  return (
    <section>
      <h2>Send an event</h2>
      <p>A trigger of version {state.live} decides whether it starts a run. A-7195 and A-7201 are orders of the sample that have no run yet.</p>
      <label>
        From{" "}
        <select value={source} onChange={(e) => { setSource(e.target.value); setText(JSON.stringify(EVENTS[e.target.value], null, 2)); setProblem(""); }}>
          <option value="slack.message">Slack</option>
          <option value="linear.issue">Linear</option>
          <option value="http">HTTP</option>
        </select>
      </label>
      <textarea className="event" aria-label="Event as JSON" spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} />
      {problem && <p className="stop" role="alert">{problem}</p>}
      <div className="actions">
        <button disabled={busy} onClick={send}>Send event</button>
      </div>
    </section>
  );
}

export function Outside({ state, pick }: { state: State; pick: (run: number) => void }) {
  return (
    <section>
      <h2>What went out</h2>
      <p>Each action carries a key made of the run, the tool and its values. A second call with the same key is counted and does nothing.</p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Run</th>
              <th>Action</th>
              <th>With</th>
              <th>Day</th>
              <th className="n">Sent</th>
              <th className="n">Done</th>
            </tr>
          </thead>
          <tbody>
            {state.outside.map((o) => (
              <tr key={o.key} className={o.calls > 1 ? "twice" : ""}>
                <td><button className="link" onClick={() => pick(o.run)}>{o.run}</button></td>
                <td>{o.tool}</td>
                <td>{Object.entries(o.input).filter(([k]) => k !== "creator" && k !== "channel").map(([k, v]) => (k === "amount" ? money(v) : String(v))).join(", ")}</td>
                <td>{day(o.at).replace(/ \d{4}$/, "")}</td>
                <td className="n">{o.calls}</td>
                <td className="n">1</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
