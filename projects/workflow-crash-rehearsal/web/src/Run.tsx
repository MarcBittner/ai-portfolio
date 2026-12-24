import type { Decision, Outcome } from "../../server/types";
import { isBad, VERDICTS } from "./words";

const WHO = { worker: "Worker", outside: "Outside", fault: "Failure" };

interface Props {
  title: string;
  outcome: Outcome;
  busy: boolean;
  decide: (d: Decision) => void;
}

export function Run({ title, outcome: o, busy, decide }: Props) {
  const { posts, proofs, emails, reviews, listing } = o.left;
  return (
    <div className="run">
      <h3>{title}</h3>
      <p className={isBad(o.verdict) ? "bad" : o.verdict === "asks" ? "ask" : "good"}><b>{VERDICTS[o.verdict]}.</b> {o.why}</p>
      <div className="scroll">
        <table>
          <tbody>
            {o.log.map((l, i) => (
              <tr key={i} className={l.who}><td>{l.at} ms</td><td>{WHO[l.who]}</td><td>{l.text}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="left">
        <b>Left behind:</b> posts {posts}, print proofs {proofs}, emails {emails}, approvals asked {reviews}. The record says: {Object.entries(listing).map(([k, v]) => `${k} "${v}"`).join(", ")}.
      </p>
      {o.verdict === "asks" && o.scenario?.step === "email" && (
        <div className="decide">
          <p><b>You are the person.</b> The mail service's own count above says emails {emails}. What does the worker do? Your answer repeats this run from the start, with the same failure.</p>
          <button disabled={busy} onClick={() => decide("sent")}>It went out, close the run</button>
          <button disabled={busy} onClick={() => decide("send")}>It did not go out, send it</button>
        </div>
      )}
    </div>
  );
}
