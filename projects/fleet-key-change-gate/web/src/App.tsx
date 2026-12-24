import { useEffect, useState } from "react";
import { useFleet } from "./api";
import { Check } from "./Check";
import { Live } from "./Live";
import { canAct, duration, spotOf } from "./logic";
import { StandIns, TakeAway } from "./TakeAway";
import { placeOf, Tour } from "./Tour";

const show = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });

export function App() {
  const { state, away, error, busy, act, clearError } = useFleet();
  const [sample, setSample] = useState("rename-ingest-users");
  const [open, setOpen] = useState<string | null>(null);
  const [step, setStep] = useState(0);
  const fleet = state?.fleet ?? null;
  const you = state?.you ?? "";

  const go = (n: number) => {
    clearError();
    setStep(n);
    if (n === 1) {
      setSample("rename-ingest-users");
      setOpen('aws_iam_access_key.sensor["harbor-07"]');
    }
  };
  useEffect(() => {
    if (step === 0) return;
    // On a narrow screen the panel with the reason stands far below the verdict.
    const panel = step === 1 && matchMedia("(max-width: 860px)").matches && document.getElementById("chain");
    show(panel ? "chain" : placeOf(step));
  }, [step]);

  // When a step has its result, bring that result into view.
  const spot = spotOf(step, fleet);
  useEffect(() => {
    if (spot) show(spot);
  }, [spot]);

  const s = fleet?.strip;
  return (
    <>
      <div className="strip">
        {away && <span className="bad-line">The server does not answer. Trying again.</span>}
        {s ? <>
          <span id="sending"><span className={s.sending === s.total ? "good" : "bad"} aria-hidden>●</span> <b>{s.sending} of {s.total}</b> sensors sending</span>
          <span id="delay">Evidence delay (p95) <b>{duration(s.delay_ms)}</b></span>
          <span id="gaps">Gaps open <b>{s.gaps_open}</b></span>
          <span className="muted" id="lock">{fleet!.lock ? `${fleet!.lock.holder === you ? `${you} (you)` : fleet!.lock.holder} has the fleet, free after ${duration(fleet!.lock.left_ms)} without a click` : fleet!.phase === "starting" || fleet!.phase === "resetting" ? "The fleet is getting ready." : `The fleet is free. You are ${you}.`}</span>
        </> : !away && <span className="muted">Asking the fleet…</span>}
        <span className="push">
          <button onClick={() => go(1)}>3-minute tour</button>
          <button disabled={busy || !canAct(fleet, you)} onClick={() => void act("reset")}>Reset the fleet</button>
        </span>
      </div>
      <main className={step > 0 ? "touring" : ""}>
        <header>
          <h1>Will this change cut off sensors in the field?</h1>
          <p>For the engineer who approves a Terraform apply. It names each sensor that would lose its login, why, and the safe order.</p>
          <p className="muted">Below: a sample plan and an invented fleet of 60 sensors. Press <b>Show me on the live fleet</b> to break it and repair it.</p>
        </header>
        <Check open={open} setOpen={setOpen} sample={sample} setSample={setSample} onShow={() => show("live")} />
        {fleet ? <Live fleet={fleet} you={you} busy={busy} act={act} /> : <section id="live"><h2>The live fleet</h2><p className="muted">The fleet is starting. This takes about ten seconds.</p></section>}
        <TakeAway fleet={fleet} />
        <StandIns fleet={fleet} />
      </main>
      {error && error !== fleet?.refusal?.sentence && <div className="toast" role="alert">{error} <button onClick={clearError}>Close</button></div>}
      {step > 0 && <Tour step={step} go={go} fleet={fleet} you={you} busy={busy} act={act} />}
    </>
  );
}
