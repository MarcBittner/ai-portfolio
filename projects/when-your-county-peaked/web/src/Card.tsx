/** The chosen county: its sentence, its 13 counts as one line, and its outline enlarged. */
import { scaleLinear } from "d3-scale";
import { type County, type Model, YEARS } from "./atlas";
import { borderSentence, countySentence, n, placeSentence } from "./text";

function Line({ county }: { county: County }) {
  const x = scaleLinear().domain([1900, 2020]).range([4, 216]);
  const y = scaleLinear().domain([0, county.most]).range([42, 5]);
  let path = "", pen = "M";
  county.counts.forEach((people, k) => {
    if (people === null) { pen = "M"; return; }
    path += `${pen}${x(YEARS[k]).toFixed(1)},${y(people).toFixed(1)}`;
    pen = "L";
  });
  const first = county.counts.findIndex((c) => c !== null);
  const words = YEARS.map((year, k) => (county.counts[k] === null ? "" : `${year}: ${n(county.counts[k]!)}`))
    .filter(Boolean).join("; ");
  return (
    <svg className="line" viewBox="0 0 220 60" role="img" aria-label={`Counts by census. ${words}.`}>
      <path d={path} />
      {county.counts.map((people, k) => people === null ? null : (
        <circle key={k} cx={x(YEARS[k])} cy={y(people)} r={YEARS[k] === county.top ? 3.2 : 1.3} />
      ))}
      <text x="4" y="58">{YEARS[first] === 2020 ? "" : YEARS[first]}</text>
      <text x="216" y="58" textAnchor="end">2020</text>
    </svg>
  );
}

function Outline({ county }: { county: County }) {
  const all = county.rings.flatMap((r) => Array.from(r));
  const xs = all.filter((_, i) => i % 2 === 0), ys = all.filter((_, i) => i % 2 === 1);
  const [left, top] = [Math.min(...xs), Math.min(...ys)];
  const size = Math.max(Math.max(...xs) - left, Math.max(...ys) - top);
  const pad = size * 0.06;
  const d = county.rings.map((ring) => {
    let path = `M${ring[0]},${ring[1]}`;
    for (let i = 2; i < ring.length; i += 2) path += `L${ring[i]},${ring[i + 1]}`;
    return `${path}Z`;
  }).join("");
  return (
    <svg className={`outline shade${county.shade}`} role="img" aria-label={`Outline of ${county.name}, enlarged`}
         viewBox={`${left - pad} ${top - pad} ${size + 2 * pad} ${size + 2 * pad}`}>
      <path d={d} />
    </svg>
  );
}

export function Card({ model, county }: { model: Model; county: County }) {
  const borders = borderSentence(county);
  return (
    <section className="card" aria-label="Your county">
      <p className="sentence" aria-live="polite">{countySentence(county)}</p>
      <div className="drawings">
        <Outline county={county} />
        <Line county={county} />
      </div>
      <p className="small">{placeSentence(model, county)}</p>
      {borders && <p className="small">{borders}</p>}
    </section>
  );
}
