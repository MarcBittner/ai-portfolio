import { useEffect, useState } from "react";
import { getConsequences } from "./api";
import type { Edit } from "./App";
import { Badge, NumberField, Proof } from "./parts";
import type { Answer, Consequence, Group, Product, Review, SetupRow, Traffic } from "./types";
import { count, emptyResult, sameTests, saveResult, usd } from "./view";

type Props = { review: Review; answer: Answer; product: Product; edit: Edit };

export function ProductView({ review, answer, product: p, edit }: Props) {
  const rows = answer.setups[p.id];
  const [picked, setPicked] = useState(() => (rows.find((r) => r.status === "worse") ?? rows.find((r) => r.status === "unclear" || r.status === "untested") ?? rows[0]).index);
  const [effects, setEffects] = useState<Consequence[] | null>(null);
  const [failed, setFailed] = useState("");
  const chosen = rows[picked] ?? rows[0];
  const now = answer.advice.find((a) => a.id === p.id);

  useEffect(() => {
    const stop = new AbortController();
    setEffects(null); setFailed("");
    getConsequences(review, p.id, stop.signal).then(setEffects, (e: Error) => e.name !== "AbortError" && setFailed(e.message));
    return () => stop.abort();
  }, [review, p.id]);

  const put: Put = (title, change) => edit(title, (r) => ({ ...r, products: r.products.map((q) => (q.id === p.id ? change(q) : q)) }));
  const traffic = (key: keyof Traffic, label: string) => (n: number) => put(`${p.name}, ${label.toLowerCase()} ${count(p.traffic[key])} → ${count(n)}`, (q) => ({ ...q, traffic: { ...q.traffic, [key]: n } }));
  const own = (key: "first_word_ms" | "gap_ms" | "value_per_week", label: string) => (n: number) => put(`${p.name}, ${label.toLowerCase()} ${count(p[key])} → ${count(n)}`, (q) => ({ ...q, [key]: n }));
  const remove = async () => {
    if (await edit(`${p.name} removed`, (r) => ({ ...r, products: r.products.filter((q) => q.id !== p.id) }))) location.hash = "";
  };

  return (
    <>
      <a href="#/">← All products</a>
      <section className="lead">
        <h1>{p.name}</h1>
        <p>{p.owner}. {p.stage === "live" ? "Live" : "Launch"}, risk tier {p.tier}, {p.data} data. Asked for {p.asked.count} {p.asked.gpu}.
          {now && <> The plan says: <b>{now.action.toLowerCase()}</b>{now.place !== "wait" && <>, {now.choice}</>}.</>}</p>
      </section>

      <section>
        <h2>Choices, and what each does to everyone else</h2>
        {failed && <p className="note bad">{failed}</p>}
        <div className="scroll">
          <table className="cards">
            <thead><tr><th>Choice</th><th className="num">GPUs</th><th>Proof</th><th className="num">Extra a week</th><th>Who else moves</th><th /></tr></thead>
            <tbody>
              {rows.map((r) => <SetupRows key={r.index} row={r} on={r.index === chosen.index} show={() => setPicked(r.index)} p={p} put={put}
                effects={effects?.filter((e) => e.setup === r.index)} current={now?.option} />)}
              {p.stage === "launch" && <EffectRow label="Wait" p={p} put={put} e={effects?.find((e) => e.place === "wait")} current={now?.option} />}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h2>Proof for {chosen.label}</h2>
        <p><Badge status={chosen.status} /> {chosen.reason}.</p>
        {chosen.checks.length > 0 && <Proof checks={chosen.checks} />}
        <ResultForm key={`${chosen.index}`} p={p} row={chosen} put={put} />
        {chosen.status === "sign-off" && (
          <p><button onClick={() => put(`${p.name}: ${chosen.label} signed off`, (q) => ({ ...q, setups: q.setups.map((s, i) => (i === chosen.index ? { ...s, signed_on: review.as_of } : s)) }))}>
            Record sign-off</button> <span className="why">Use this when the {chosen.hours} h review is done.</span></p>
        )}
      </section>

      <section>
        <h2>How the GPU count is made</h2>
        {chosen.size ? <ol className="steps">{chosen.size.steps.map((s) => <li key={s}>{s}</li>)}{chosen.size.problem && <li><b>Stops here:</b> {chosen.size.problem}.</li>}</ol>
          : <p>{chosen.hosted_cost ? `No GPUs of yours. The outside model costs ${usd(chosen.hosted_cost)} a week at this traffic.` : chosen.reason + "."}</p>}
        <div className="fields">
          <NumberField label="Requests a second at peak" step={0.1} value={p.traffic.peak_rps} onSave={traffic("peak_rps", "Requests a second at peak")} />
          <NumberField label="Typical prompt, tokens" step={100} value={p.traffic.prompt} onSave={traffic("prompt", "Typical prompt")} />
          <NumberField label="Long prompt (95th percentile), tokens" step={100} value={p.traffic.prompt_p95} onSave={traffic("prompt_p95", "Long prompt")} />
          <NumberField label="Shared start of every prompt, tokens" step={100} value={p.traffic.prefix} onSave={traffic("prefix", "Shared start")} />
          <NumberField label="Answer, tokens" step={10} value={p.traffic.output} onSave={traffic("output", "Answer")} />
          <NumberField label="First word within, ms" step={100} value={p.first_word_ms} onSave={own("first_word_ms", "First word")} />
          <NumberField label="Gap between words, ms" value={p.gap_ms} onSave={own("gap_ms", "Gap between words")} />
          {p.stage === "launch" && <NumberField label="Value of one week, $" step={1000} value={p.value_per_week} onSave={own("value_per_week", "Value of one week")} />}
        </div>
      </section>
      {review.products.length > 1 && <p><button onClick={remove}>Remove this product</button></p>}
    </>
  );
}

type Put = (title: string, change: (now: Product) => Product) => Promise<boolean>;

function SetupRows({ row, on, show, p, put, effects, current }: {
  row: SetupRow; on: boolean; show: () => void; p: Product; put: Put; effects?: Consequence[]; current?: string;
}) {
  const label = <><button className={`link ${on ? "on" : ""}`} aria-pressed={on} onClick={show}>{row.label}</button>{row.reference && <small> reference</small>}</>;
  if (row.status !== "ready" && row.status !== "sign-off")
    return <tr className={on ? "on" : ""}><td>{label}</td><td className="num" data-label="GPUs">{row.size?.gpus || ""}</td><td><Badge status={row.status} /></td><td colSpan={3}>{row.reason}.</td></tr>;
  if (!effects) return <tr className={on ? "on" : ""}><td>{label}</td><td className="num" data-label="GPUs">{row.size?.gpus ?? ""}</td><td><Badge status={row.status} /></td><td colSpan={3}>Working it out…</td></tr>;
  return <>{effects.map((e, i) => <EffectRow key={e.option} on={on} label={i ? <span className="sub">Same setup</span> : label} row={row} p={p} put={put} e={e} current={current} />)}</>;
}

function EffectRow({ label, row, on, p, put, e, current }: {
  label: React.ReactNode; row?: SetupRow; on?: boolean; p: Product; put: Put; e?: Consequence; current?: string;
}) {
  if (!e) return <tr><td>{label}</td><td colSpan={5}>Working it out…</td></tr>;
  const held = p.hold === e.option;
  const place = { rented: `Rented for ${usd(e.spend)}`, outside: `Costs ${usd(e.spend)}`, reserved: "Your own GPUs", wait: "" }[e.place];
  return (
    <tr className={on ? "on" : ""}>
      <td>{label}{place && <div>{place}</div>}{e.option === current && <b>In the plan</b>}</td>
      <td className="num" data-label="GPUs">{row?.size?.gpus ?? 0}</td>
      <td>{row ? <Badge status={row.status} /> : <Badge status="wait" />}{e.hours > 0 && <small className="hours"> {e.hours} h</small>}</td>
      <td className="num" data-label="Extra a week">{e.fits ? (e.extra === null ? "" : e.extra === 0 ? "$0" : `+${usd(e.extra)}`) : "no plan fits"}</td>
      <td data-label="Who else moves">{e.others.length ? <ul>{e.others.map((o) => <li key={o}>{o}</li>)}</ul> : e.fits ? "Nobody" : ""}</td>
      <td>{(e.fits || held) && <button aria-label={`${held ? "Release" : "Hold"} ${e.choice}`}
        onClick={() => put(held ? `${p.name}: choice released` : `${p.name}: held at ${e.choice}`, (q) => ({ ...q, hold: held ? null : e.option }))}>{held ? "Release" : "Hold"}</button>}</td>
    </tr>
  );
}

function ResultForm({ p, row, put }: { p: Product; row: SetupRow; put: Put }) {
  const setup = p.setups[row.index];
  const saved = p.results.find((r) => sameTests(r, setup));
  const [draft, setDraft] = useState(saved ?? emptyResult(p));
  useEffect(() => { if (saved) setDraft(saved); }, [saved]);
  const all = [...draft.groups, draft.guardrail];
  const bad = all.find((g) => !Number.isInteger(g.passed) || !Number.isInteger(g.total) || g.total < 1 || g.passed < 0 || g.passed > g.total);
  const set = (i: number, key: "passed" | "total", text: string) => {
    const change = (g: Group) => ({ ...g, [key]: text === "" ? NaN : Number(text) });
    setDraft((d) => i < d.groups.length ? { ...d, groups: d.groups.map((g, j) => (j === i ? change(g) : g)) } : { ...d, guardrail: change(d.guardrail) });
  };
  const show = (n: number) => (Number.isNaN(n) ? "" : n);
  return (
    <details className="form" open={!saved}>
      <summary>{saved ? "Enter a newer test result" : "Enter the test result"}</summary>
      <div className="scroll">
        <table>
          <thead><tr><th>Test cases from</th><th>Passed</th><th>Cases</th></tr></thead>
          <tbody>{all.map((g, i) => (
            <tr key={g.name}><th scope="row">{g.name}</th>
              <td><input type="number" min={0} aria-label={`${g.name}, passed`} value={show(g.passed)} onChange={(e) => set(i, "passed", e.target.value)} /></td>
              <td><input type="number" min={1} aria-label={`${g.name}, cases`} value={show(g.total)} onChange={(e) => set(i, "total", e.target.value)} /></td></tr>
          ))}</tbody>
        </table>
      </div>
      <p><button className="primary" disabled={!!bad} onClick={() => put(`${p.name}: new test result for ${row.label}`, (q) => saveResult(q, setup, draft.groups, draft.guardrail))}>Save test result</button>{" "}
        {bad && <span className="why">{bad.name}: passed must be a whole number no larger than cases.</span>}</p>
    </details>
  );
}
