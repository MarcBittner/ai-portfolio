import type { Breakdown } from "./plan";
import type { Ready } from "./setup";
import { layoutName, ms, rateText, seconds, why } from "./words";
import type { Full } from "./worker";

const top = (b: Breakdown["prefillBound"]) => {
  const [name, share] = (Object.entries(b) as [string, number][]).sort((x, y) => y[1] - x[1])[0];
  return `${Math.round(100 * share)}% ${{ compute: "compute", memory: "memory bandwidth", between: "traffic between GPUs" }[name]}`;
};

export function Why({ full, ready }: { full: Full; ready: Ready }) {
  const { together, split, rate, verdict } = full, limits = ready.fleet.limits;
  const splitAhead = verdict.best.split.rate > verdict.best.together.rate;
  const loser = splitAhead ? together : split;
  const rows: [string, (b: Breakdown) => string, ((b: Breakdown) => boolean)?][] = [
    ["Requests on time", (b) => `${Math.floor(100 * b.onTime)}%`, (b) => b.onTime < 0.9],
    [`First token (TTFT), 90% within (limit ${seconds(limits.ttft)})`, (b) => seconds(b.ttft), (b) => b.ttft > limits.ttft],
    ["– waiting in the queue, on average", (b) => seconds(b.queued)],
    ["– computing the prompt", (b) => seconds(b.prefilled)],
    ["– moving the KV cache", (b) => (b.layout.kind === "split" ? seconds(b.moved) : "stays put")],
    [`Per later token (TPOT), 90% within (limit ${ms(limits.tpot * 1000)})`, (b) => ms(b.tpot * 1000), (b) => b.tpot > limits.tpot],
    ["– the decode step alone, on average", (b) => ms(b.step)],
    ["– waiting for prompts in the same step", (b) => ms(b.waited)],
    ["Prompt time goes to", (b) => top(b.prefillBound)],
    ["Decode time goes to", (b) => top(b.decodeBound)],
  ];
  return (
    <section>
      <h2>Why: both layouts at {rateText(rate)} requests a second</h2>
      {why(loser, limits, ready.fleet.server).map((s) => <p key={s}>{s}</p>)}
      <div className="scroll"><table>
        <thead><tr><th /><th>Together<div className="quiet">{layoutName(together.layout)}</div></th><th>Split<div className="quiet">{layoutName(split.layout)}</div></th></tr></thead>
        <tbody>{rows.map(([name, show, bad]) => (
          <tr key={name} className={name.startsWith("–") ? "part" : ""}><th>{name}</th>
            {[together, split].map((b, i) => <td key={i} className={bad?.(b) ? "bad" : ""}>{show(b)}</td>)}</tr>
        ))}</tbody>
      </table></div>
    </section>
  );
}
