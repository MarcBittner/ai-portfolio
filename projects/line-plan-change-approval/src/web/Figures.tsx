import type { View } from "../server/view";
import { pct, yards } from "./format";

export function Figures({ season, title, smallest }: { season: View["season"]; title: string; smallest: number }) {
  return (
    <div className="figures" role="group" aria-label={title}>
      <p className="figtitle">{title}</p>
      <div>
        <strong>{pct(season.markup)}</strong>
        <span><b>Markup</b>: share of sales that is not cost</span>
      </div>
      <div>
        <strong>{season.underCheap}</strong>
        <span><b>Items under $50</b>{season.groupsWithoutCheap.length ? <em>: none in {season.groupsWithoutCheap.join(", ")}</em> : ""}</span>
      </div>
      <div className={season.short.length ? "bad" : ""}>
        <strong>{season.short.length}</strong>
        <span>
          <b>Fabrics short</b> of the mill's {yards(smallest)} yard minimum
          {season.short.map((s) => <em key={s.fabric}>: {s.fabric} at {yards(s.yards)}</em>)}
        </span>
      </div>
    </div>
  );
}
