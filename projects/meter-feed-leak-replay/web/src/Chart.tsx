import type { Alarm, Blind, Bucket, Meter } from "./types";
import { path, when } from "./view";

const CAP = 110;

interface Props {
  meter: Meter;
  start: number;
  bucket: number;
  series: { production: Bucket[]; rebuilt: Bucket[] };
  rebuilt: boolean;
  closures: Alarm[];
  blind?: Blind;
}

export default function Chart({ meter, start, bucket, series, rebuilt, closures, blind }: Props) {
  const length = series.production.length || series.rebuilt.length;
  const x = (t: number) => ((t - start) / (length * bucket)) * 1000;
  const day = new Intl.DateTimeFormat("en-GB", { timeZone: meter.timezone, weekday: "short", day: "numeric" });
  const days = Math.min(Math.floor((length * bucket) / 86400), 14);
  const top = Math.max(0, ...series.production.map((b) => b?.[0] ?? 0));
  return (
    <figure className="chart">
      <figcaption>
        <strong>{meter.name}</strong>
        <span className="muted">
          litres per minute, scale to {CAP}, dashed line = night limit {meter.night_lpm}
          {!rebuilt && top > CAP ? `, off the scale up to ${Math.round(top).toLocaleString("en-US")}` : ""}
        </span>
      </figcaption>
      <svg viewBox="0 0 1000 100" preserveAspectRatio="none" role="img" aria-label={`Flow for ${meter.name}`}>
        {rebuilt && blind && <rect className="blind" x={x(blind.since)} y="0" width={1000 - x(blind.since)} height="100" />}
        <line className="limit" x1="0" x2="1000" y1={100 - (meter.night_lpm / CAP) * 96} y2={100 - (meter.night_lpm / CAP) * 96} />
        {closures.map((a) => <line key={`${a.kind}${a.at}`} className="closure" x1={x(a.at)} x2={x(a.at)} y1="0" y2="100" />)}
        <path className={rebuilt ? "was" : "now"} d={path(series.production, CAP)} />
        {rebuilt && <path className="now" d={path(series.rebuilt, CAP)} />}
        {rebuilt && <path className="estimated" d={path(series.rebuilt, CAP, true)} />}
      </svg>
      {days > 0 && (
        <div className="days" style={{ width: `${((days * 86400) / (length * bucket)) * 100}%` }}>
          {Array.from({ length: days }, (_, i) => <span key={i}>{day.format(new Date((start + i * 86400 + 43200) * 1000))}</span>)}
        </div>
      )}
      {closures.length > 0 && (
        <p className="muted small">Red: {closures.map((a) => when(a.at, meter.timezone)).join(" · ")}</p>
      )}
    </figure>
  );
}
