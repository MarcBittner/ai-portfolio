import { useState } from "react";
import * as api from "./api";
import { Email, StepValue } from "./parts";
import type { Case, Definition, Reading, Replay, Row, Runner, Sample, Step } from "./types";
import { money, STEP_NAMES, verdictOf } from "./view";

interface Props {
  sample: Sample; definition: Definition; test: Case; row: Row; before: Row; runner: Runner; live: number; next: number;
  remove?: () => void;
}
const WORD = { ok: "right", fault: "at fault", carried: "carried", lucky: "lucky", given: "right value put in" };

export default function Trace({ sample, definition, test, row, before, runner, live, next, remove }: Props) {
  const [again, setAgain] = useState<{ step: Step; got: Replay }>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const read = row.steps[0].got as Reading;

  const replay = async (step: Step) => {
    setBusy(true);
    setError("");
    try { setAgain({ step, got: await api.replay(definition, test, step, runner) }); }
    catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  };

  return (
    <section className="trace">
      <h2>{test.id} {test.title}</h2>
      <p className="lead">{verdictOf(row)}</p>
      <p className="routes">
        <span>Right answer <b>{sample.routes[test.expected.route]}</b></span>
        <span>Version {live} <b className={before.route_right ? "" : "bad"}>{sample.routes[before.route]}</b></span>
        <span>Draft {next} <b className={row.route_right ? "" : "bad"}>{sample.routes[row.route]}</b></span>
      </p>
      <p className="meta">From {test.request.unit}, received {test.request.received}. Marked: what draft {next} read.</p>
      <Email email={test.request.email} marks={read.marks} />
      {test.request.earlier.map((e, i) => <p key={i} className="meta">Earlier order by this unit: {e.on}, {e.vendor}, {money(e.amount)}</p>)}
      <ol className="steps">
        {row.steps.map((s, i) => {
          const after = again?.got.steps[i];
          return (
            <li key={s.step} className={s.status}>
              <h3>{STEP_NAMES[s.step]} <span className={`cell ${s.status}`}>{WORD[s.status]}</span></h3>
              <StepValue step={s.step} value={s.got} sample={sample} wrong={s.wrong} />
              {s.wrong.length > 0 && s.step !== "reply" && <div className="should">Should be: <StepValue step={s.step} value={s.right} sample={sample} wrong={[]} /></div>}
              {s.wrong.length > 0 && s.step === "reply" && <p className="should">The reply {s.wrong.join("; ")}.</p>}
              {after && <p className={after.wrong.length ? "after bad" : "after ok"}>After the replay: {after.status === "given" ? "the right value was put in" : after.wrong.length ? `still wrong (${after.wrong.join("; ")})` : "right"}</p>}
              {s.status === "fault" && <button disabled={busy} onClick={() => replay(s.step)}>Put in the right values here and replay</button>}
              {again?.step === s.step && <p className={again.got.repaired ? "result ok" : "result bad"} role="status">
                {again.got.repaired
                  ? i < 3 ? `With the right values from ${STEP_NAMES[s.step]}, everything after it comes out right. Fix this step and leave the later ones alone.`
                    : "This is the last step, so only this one needs a fix."
                  : `Fixing ${STEP_NAMES[s.step]} is not enough. ${again.got.remaining.map((r) => STEP_NAMES[r]).join(" and ") || "A later step"} still gives a wrong answer on right inputs.`}
              </p>}
            </li>
          );
        })}
      </ol>
      {error && <p className="error" role="alert">{error}</p>}
      {remove && <button className="plain" onClick={remove}>Remove this test</button>}
    </section>
  );
}
