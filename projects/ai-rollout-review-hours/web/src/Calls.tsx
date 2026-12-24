import type { Action, Decision, Team } from "./types";
import { actionFor, hours, scale, signed } from "./view";

const MARK: Record<Action, string> = { widen: "▲ Widen", hold: "■ Hold", narrow: "▼ Narrow" };
export const Badge = ({ action }: { action: Action }) => <span className={`badge ${action}`}>{MARK[action]}</span>;

const W = 220;
const H = 34;
const RAW_Y = 9;
const RANGE_Y = 23;

function Gap({ team, x, margin }: { team: Team; x: (v: number) => number; margin: number }) {
  const { raw_gap, gap, low, high } = team.compare;
  const judged = team.gates[0].ok;
  const label = gap === null ? "No comparable changes"
    : `${team.team}: raw ${signed(raw_gap)}, like for like ${signed(gap)}, between ${signed(low)} and ${signed(high)} points`;
  return (
    <svg className={judged ? "gap" : "gap weak"} viewBox={`-6 0 ${W + 12} ${H}`} role="img" aria-label={label}>
      <title>{label}</title>
      <line className="zero" x1={x(0)} x2={x(0)} y1="0" y2={H} />
      <line className="margin" x1={x(margin)} x2={x(margin)} y1="0" y2={H} />
      {low !== null && high !== null && gap !== null && <>
        <line className="range" x1={x(low)} x2={x(high)} y1={RANGE_Y} y2={RANGE_Y} />
        <circle className="point" cx={x(gap)} cy={RANGE_Y} r="5" />
      </>}
      {raw_gap !== null && <circle className="raw" cx={x(raw_gap)} cy={RAW_Y} r="4.5" />}
    </svg>
  );
}

interface Props {
  teams: Team[]; selected?: string; margin: number; decisions: Record<string, Decision>; onSelect: (team: string) => void;
}

export function Calls({ teams, selected, margin, decisions, onSelect }: Props) {
  const { x } = scale(teams, margin, W);
  return (
    <section aria-label="Advice for the next two weeks">
      <div className="key" aria-hidden="true">
        <span><i className="dot raw" /> raw gap in change failure rate</span>
        <span><i className="dot point" /> like for like, with its 90% range</span>
        <span><i className="tick" /> {margin} point margin</span>
        <span>left of the line: AI-assisted changes fail less; right: more</span>
      </div>
      <div className="scroll">
        <table className="calls">
          <thead><tr><th>Team</th><th>Advice</th><th>Deciding reason</th><th>AI minus hand-written, points</th><th>Raw</th>
            <th>Like for like</th><th>Review hours covered</th></tr></thead>
          <tbody>
            {teams.map((t) => {
              const chosen = actionFor(t, decisions[t.team]);
              const now = t.options.hold!;
              return (
                <tr key={t.team} className={t.team === selected ? "on" : ""} onClick={() => onSelect(t.team)}>
                  <td><button className="link" aria-pressed={t.team === selected} onClick={(e) => { e.stopPropagation(); onSelect(t.team); }}>{t.team}</button>
                    <small>now: {t.from.toLowerCase()}</small></td>
                  <td><Badge action={t.advice} />
                    {t.advice !== t.advice_before_loans && <small>was {t.advice_before_loans} before loans</small>}
                    {chosen !== t.advice && <small>your call: {chosen}</small>}</td>
                  <td className="why">{t.why}</td>
                  <td className="plot"><Gap team={t} x={x} margin={margin} /></td>
                  <td className="num" data-label="Raw">{signed(t.compare.raw_gap)}</td>
                  <td className="num" data-label="Like for like">{t.gates[0].ok ? signed(t.compare.gap) : "not judged"}</td>
                  <td className="num" data-label="Review hours covered">{hours(now.covered)} of {hours(now.need)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
