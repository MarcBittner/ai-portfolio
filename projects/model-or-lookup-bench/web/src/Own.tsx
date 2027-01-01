import { useEffect, useState } from "react";
import { call } from "./api";
import { Num, StepPrices, Verdict } from "./Parts";
import type { Priced, State } from "./types";

const START = { orders: 200, rule_answered: 130, rule_wrong: 0, rest_answered: 60, rest_wrong: 2, model_answered: 195, model_wrong: 3 };
const FIELDS: [keyof typeof START, string][] = [
  ["orders", "Past cases tried"], ["rule_answered", "Lookup or rule answered"], ["rule_wrong", "Lookup or rule wrong"],
  ["rest_answered", "Model answered what the rule left"], ["rest_wrong", "Model wrong on those"],
  ["model_answered", "Model alone answered"], ["model_wrong", "Model alone wrong"],
];

export default function Own({ state }: { state: State }) {
  const [counts, setCounts] = useState(START);
  const [money, setMoney] = useState(state.money);
  const [step, setStep] = useState({ minutes: 1.5, confirm: 15, mistake: 30, rule_keep: 50, model_keep: 150 });
  const [result, setResult] = useState<(Priced) | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let live = true;
    const wait = setTimeout(() => call<Priced>("own", { ...counts, money, step })
      .then((r) => { if (live) { setResult(r); setError(""); } }, (e) => live && setError(e.message)), 200);
    return () => { live = false; clearTimeout(wait); };
  }, [counts, money, step]);
  return (
    <main className="two wide">
      <section>
        <h2>Your own numbers</h2>
        <p>For one step of your own project. Count past cases where you know the right answer. The numbers here are only an example.</p>
        <div className="prices pairs">
          {FIELDS.map(([k, label]) => (
            <Num key={k} label={label} value={counts[k]} min={k === "orders" ? 1 : 0} max={5000} onChange={(n) => setCounts({ ...counts, [k]: Math.round(n) })} />
          ))}
        </div>
        <h4>Prices</h4>
        <StepPrices value={step} onChange={setStep} />
        <div className="prices">
          <Num label="Cases a month" value={money.volume} min={1} max={1_000_000} onChange={(volume) => setMoney({ ...money, volume })} />
          <Num label="Clerk, an hour" unit="€" value={money.hourly} min={1} max={1000} onChange={(hourly) => setMoney({ ...money, hourly })} />
          <Num label="Mistakes a confirming clerk misses" unit="%" value={Math.round(money.slip * 1000) / 10} min={0} max={100} onChange={(v) => setMoney({ ...money, slip: v / 100 })} />
          <Num label="Model reads one case" unit="€" value={money.model_price} min={0} max={100} onChange={(model_price) => setMoney({ ...money, model_price })} />
        </div>
      </section>
      <section aria-live="polite">
        <h2>{error ? "These counts do not fit" : result?.says ?? "Working it out"}</h2>
        {error ? <p className="error" role="alert">{error}</p> : result && <Verdict p={result} one="case" chosen="Cheapest" />}
      </section>
    </main>
  );
}
