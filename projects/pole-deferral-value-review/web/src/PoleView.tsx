import { useState } from "react";
import type { Shared } from "./App";
import { MeasureForm } from "./Lists";
import type { Pole } from "./types";
import { useLoad } from "./useLoad";
import { atWind, count, DECISION, factorAt, money, status } from "./view";

const FROM = { measured: "measured", drawing: "from drawing", assumed: "assumed" } as Record<string, string>;
const INPUT: Record<string, string> = { circ: "Circumference at the ground line", shell: "Sound shell at the ground line", span: "Average of both spans", angle: "Line angle", tension: "Conductor tension", cable: "Diameter of cables of others" };
const GROUND = 330;

const one = (n: number) => count(+n.toFixed(1));

function Drawing({ pole, mph }: { pole: Pole; mph: number }) {
  const loads = atWind(pole.loads!, pole.rule.wind_mph, mph);
  const top = Math.max(pole.height_ft, ...loads.map((l) => l.height_ft));
  const y = (ft: number) => GROUND - (ft / top) * 290;
  const strongest = Math.max(...atWind(pole.loads!, pole.rule.wind_mph, 150).map((l) => l.wind_lb));
  const labels = [...loads].sort((a, b) => b.height_ft - a.height_ft).map((l) => ({ ...l, at: y(l.height_ft) }));
  labels.forEach((l, i) => { if (i) l.at = Math.max(l.at, labels[i - 1].at + 40); });
  const width = pole.ground_diameter_in, hollow = Math.max(0, width / 2 - pole.shell_in);
  return (
    <svg className="drawing" viewBox="0 0 440 400" role="img" aria-label={`Side view of pole ${pole.pole_id} with its loads`}>
      <line x1="10" x2="430" y1={GROUND} y2={GROUND} className="ground" />
      <polygon points={`${190 - width / 2},${GROUND + 40} ${190 + width / 2},${GROUND + 40} 194,${y(pole.height_ft)} 186,${y(pole.height_ft)}`} className="pole" />
      {labels.map((l) => {
        const h = y(l.height_ft), length = 8 + (l.wind_lb / strongest) * 125;
        return (
          <g key={l.name}>
            <line x1={178 - length} x2="172" y1={h} y2={h} className="wind" />
            <polygon points={`181,${h} 171,${h - 5} 171,${h + 5}`} className="wind-head" />
            {l.name !== "Pole" && <line x1="180" x2="200" y1={h} y2={h} className="arm" />}
            <polyline points={`203,${h} 214,${h} 224,${l.at}`} className="leader" />
            <text x="228" y={l.at}><tspan className="strong">{l.name}</tspan> at {l.height_ft.toFixed(0)} ft</text>
            <text x="228" y={l.at + 16} className="soft">wind {count(Math.round(l.wind_lb))} lb, {count(Math.round(l.moment))} ft-lb</text>
          </g>
        );
      })}
      <text x="10" y={GROUND + 18} className="soft">Ground line</text>
      <g transform={`translate(272 ${GROUND + 36})`}>
        <circle r="20" className="pole" /><circle r={(20 * hollow) / (width / 2)} className="hole" />
        <text x="28" y="-2" className="soft">{width.toFixed(1)} in across</text>
        <text x="28" y="13" className="soft">{hollow > 0.05 ? `${pole.shell_in.toFixed(1)} in sound shell` : "solid"}</text>
      </g>
    </svg>
  );
}

export function PoleView({ id, version, act, go, summary }: Shared & { id: string }) {
  const [pole, error] = useLoad<Pole>(`/api/poles/${encodeURIComponent(id)}`, version);
  const [wind, setWind] = useState<number>();
  if (!pole) return error ? <p role="alert">{error}</p> : <p className="quiet">Loading…</p>;
  const { check, ledger, loads } = pole;
  const head = (
    <>
      <h2>Pole {pole.pole_id} <span className={`mark ${check.decision}`}>{DECISION[check.decision]}</span></h2>
      <p>{[pole.facts.district, pole.facts.circuit && `circuit ${pole.facts.circuit}`, pole.facts.species, pole.facts.length_ft && `${pole.facts.length_ft} ft`,
        pole.facts.pole_class && `class ${pole.facts.pole_class}`, `grade ${pole.facts.construction_grade}`, pole.facts.year_set && `set in ${pole.facts.year_set}`].filter(Boolean).join(", ")}.
        {ledger && <> Planned for {ledger.planned_year} at {money(ledger.cost)}, because: {ledger.reason || "no reason given"}. {ledger.order_id && <>Work order {ledger.order_id}. </>}<b>{status(ledger)}.</b></>}
      </p>
    </>
  );
  const given = check.source !== "screening check";
  if (!loads) return <>{head}<p>Safety factor <b>{check.low.toFixed(2)}</b> {check.source}, limit {check.at_least.toFixed(2)}. The file has no loads for this pole, so there is nothing to draw.</p></>;

  const rule = pole.rule, link = pole.links[rule.name], mph = wind ?? rule.wind_mph;
  const factor = factorAt(loads, pole.strength, rule.wind_mph, mph);
  const moment = pole.strength / factor, most = pole.strength / check.at_least, scale = Math.max(moment, most) * 1.08;
  const fails = factor < check.at_least;
  return (
    <>
      {head}
      <div className="pole-view">
        <Drawing pole={pole} mph={mph} />
        <div>
          <label className="slider"><b>Wind</b> {mph.toFixed(0)} mph
            <input type="range" min="20" max="150" step="1" value={mph} onChange={(e) => setWind(Number(e.target.value))} />
          </label>
          <p className="quiet small">The rule's value is {rule.round_psf} lb per sq ft on round surfaces and {rule.flat_psf} on flat ones{rule.ice_in > 0 && `, with ${rule.ice_in} in of ice on the wires`}: about {rule.wind_mph.toFixed(0)} mph. <a href={link.url} target="_blank" rel="noreferrer">{link.name}</a>. {wind !== undefined && <button className="link" onClick={() => setWind(undefined)}>Back to the rule's wind</button>}</p>
          <p className="finding">{pole.wind_at_limit === null
            ? "The steady loads alone already bring this pole below the replacement limit."
            : <>This pole falls below the replacement limit at <b>{pole.wind_at_limit.toFixed(0)} mph</b>{pole.wind_at_limit < rule.wind_mph && ", which is less than the rule's wind"}.</>}</p>
          <dl>
            <dt>Bending moment at the ground</dt><dd>{count(Math.round(moment))} ft-lb</dd>
            <dt>Strength left there</dt><dd>{count(Math.round(pole.strength))} ft-lb</dd>
            <dt>Safety factor</dt><dd className={fails ? "bad" : "good"}>{factor.toFixed(2)} {fails ? "below the limit" : "above the limit"}</dd>
            <dt>Replacement limit, grade {pole.facts.construction_grade}</dt><dd>{check.at_least.toFixed(2)} <a href={pole.links.limit.url} target="_blank" rel="noreferrer">{pole.links.limit.name}</a></dd>
          </dl>
          <div className="gauge" role="img" aria-label={`Moment ${count(Math.round(moment))} of ${count(Math.round(most))} foot-pounds allowed`}>
            <i className={fails ? "over" : ""} style={{ width: `${(moment / scale) * 100}%` }} /><s style={{ left: `${(most / scale) * 100}%` }} />
          </div>
          <p className="quiet small">The bar is the moment. The line is the most this pole may carry before it must be replaced or reinforced.
            {given && <> The decision uses the factor {check.low.toFixed(2)} {check.source}, not this drawing.</>}
            {!given && check.high - check.low > 0.005 && <> Some values are not measured. The drawing uses the least favourable ones. At the most favourable the factor is {check.high.toFixed(2)}.</>}</p>
        </div>
      </div>
      <h3>What went in</h3>
      <div className="scroll"><table>
        <thead><tr><th>Input</th><th className="n">Used for the check</th><th>Source</th><th>Date</th></tr></thead>
        <tbody>{pole.inputs.map((i) => (
          <tr key={i.input}><td>{INPUT[i.input]}</td>
            <td className="n">{Math.abs(i.high - i.low) < 0.005 ? one(i.low) : `${one(i.low)} to ${one(i.high)}`} {i.unit}</td>
            <td>{FROM[i.source]}</td><td>{i.date ?? ""}</td></tr>))}</tbody>
      </table></div>
      {pole.visit && <><h3>What settles it</h3><p>{pole.visit.text[0].toUpperCase() + pole.visit.text.slice(1)}</p><MeasureForm id={id} input={pole.visit.input} unit={pole.visit.unit} act={act} /></>}
      {ledger?.still_open && summary.still_open.poles > 1 && <p><button className="second" onClick={() => go("still_open")}>See all proven poles with an open order</button></p>}
      <p className="quiet small">Screening check, not a design. It leaves out guy wires, soil, the lean of the pole under load and bending at the pole top. Wind speed comes from pressure = 0.00256 x mph², an approximation.</p>
    </>
  );
}
