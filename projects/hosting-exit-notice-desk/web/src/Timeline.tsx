import { chance, dateText, monthTicks, toDay } from "./plan";
import type { Plan, Result } from "./types";

export function Timeline({ plan, result, open, onOpen }: { plan: Plan; result: Result; open?: string; onOpen: (name: string) => void }) {
  const from = toDay(plan.as_of);
  const term = toDay(plan.hosting.term_end);
  const chosen = result.options.find((o) => o.key === result.choice) ?? result.options[0];
  const dark = toDay(chosen.goes_dark);
  const latest = Math.max(term, ...result.clients.map((c) => (c.off_p90 ? toDay(c.off_p90) : term)));
  const to = Math.max(latest, Math.min(dark, latest + 120)) + 21;
  const x = (day: number) => `${(Math.min(Math.max((day - from) / (to - from), 0), 1) * 100).toFixed(2)}%`;
  const span = (a: number, b: number) => ({ left: x(a), width: `calc(${x(b)} - ${x(a)})` });
  const end = (iso: string | null) => (iso ? toDay(iso) : to);

  return (
    <>
      <ul className="legend">
        <li><i className="bar build" />Build and rehearse, to the likely cutover</li>
        <li><i className="bar late" />Cutover slips to here in the worst 1 of 10</li>
        <li><i className="bar bake" />Old copy still kept</li>
        <li><i className="freeze" />Client’s change freeze</li>
      </ul>
      <div className="scroll">
        <div className="chart">
          <div className="lane axis">
            <span />
            <div className="track">
              {monthTicks(from, to).map((t) => <span key={t.day} className="tick" style={{ left: x(t.day) }}>{t.label}</span>)}
            </div>
            <span className="cell">Off by term end</span>
          </div>
          {result.clients.map((c, i) => {
            const env = plan.environments[i];
            const [p50, p90] = [end(c.cut_p50), end(c.cut_p90)];
            const tip = `${c.name}: starts ${dateText(c.start)}, likely cutover ${dateText(c.cut_p50)}, in a bad case ${dateText(c.cut_p90)}. `
              + `Old copy off ${dateText(c.off_p50)}, in a bad case ${dateText(c.off_p90)}.`;
            return (
              <button key={c.name} className="lane" aria-expanded={open === c.name} aria-label={tip} title={tip} onClick={() => onOpen(c.name)}>
                <span className="who">{c.name}<small>{c.cut_p50 ? "" : "Never gets across. "}{env.weeks} weeks{env.us_only ? ", US staff only" : ""}{c.frozen >= 0.05 ? `, stuck in freeze in ${chance(c.frozen)}` : ""}</small></span>
                <span className="track">
                  {env.freezes.filter((f) => toDay(f.end) > from && toDay(f.start) < to).map((f) => (
                    <i key={f.start} className={`freeze ${env.freeze_lifted ? "lifted" : ""}`} style={span(toDay(f.start), toDay(f.end) + 1)} />
                  ))}
                  <i className="bar build" style={span(end(c.start), p50)} />
                  <i className="bar late" style={span(p50, p90)} />
                  <i className="bar bake" style={span(p90, end(c.off_p90))} />
                  <i className="mark" style={{ left: x(term) }} />
                  <i className="mark dark" style={{ left: x(dark) }} />
                </span>
                <span className="cell">{chance(c.in_time)}</span>
              </button>
            );
          })}
          <div className="lane foot">
            <span />
            <div className="track">
              <span className="flag before" style={{ left: x(term) }}>Term ends {dateText(plan.hosting.term_end)}</span>
              <span className="flag" style={{ left: x(dark) }}>Supplier may switch off{dark > to ? " later" : ""}: {dateText(chosen.goes_dark)}</span>
            </div>
            <span />
          </div>
        </div>
      </div>
    </>
  );
}
