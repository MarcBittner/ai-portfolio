import Link from "@/components/Link";
import { backtest, needs, realTeams, type RBacktest, type RNeed } from "@/lib/real";
import { WINDOWS } from "@/lib/law";
import { teamHref, type SportKey } from "@/lib/ui";
import { Badge, Card, Empty, Seg } from "../kit/ui";
import { cap, posWord, reasonsFor } from "./words";

const ORDER: Record<SportKey, string[]> = { football: ["QB", "RB", "WR", "TE", "OL", "DL", "LB", "CB", "S"], basketball: ["G", "F", "C"] };
const per100 = (hits: number, named: number) => (named ? Math.round((100 * hits) / named) : 0);
const n = (x: number) => x.toLocaleString("en-US");
/** The notes of the test are written for the table; here they are said the way a coach would. */
const miss = (why: string) => {
  const m = /took (\d+) at \w+; (\d+) or more was the mark/.exec(why);
  if (m) return `We named it. It took ${m[1]}, and ${m[2]} or more would have counted.`;
  return why.replace(/^Not named, but took (\d+) transfers at \w+\.$/, "We did not name it. It took $1.").replace(/^Named, but/, "We named it. It").replace(/^Ranked in the bottom half, then/, "We ranked it in the bottom half. It");
};

/** Teams most likely to look for a position next window, and how the method did on a window it had not seen. */
export async function Needs({ sport, pos, base }: { sport: SportKey; pos?: string; base: string }) {
  const at = pos && ORDER[sport].includes(pos) ? pos : sport === "football" ? "OL" : "G";
  const [list, tests, teams] = await Promise.all([needs(sport, { pos: at, limit: 25 }), backtest(sport), realTeams(sport)]);
  const team = new Map(teams.map((t) => [t.id, t]));
  const test = tests.find((t) => t.pos === at), all = tests.find((t) => t.pos === "all");
  const words = posWord(at, true);
  const row = (x: RNeed) => {
    const t = team.get(x.team_id);
    return (
      <li key={x.team_id} className="rowline grid grid-cols-[30px_minmax(0,1fr)] gap-x-2 py-3 md:grid-cols-[38px_minmax(0,260px)_minmax(0,1fr)] md:gap-x-4">
        <span className="num font-display text-[21px] font-extrabold leading-tight text-calc">{x.rank}</span>
        <div className="min-w-0">
          <Link href={teamHref(x.team_id)} className="font-display text-[18px] font-bold leading-tight">{t?.name ?? "Team"}</Link>
          <div className="muted">{[t?.conference, t?.level].filter(Boolean).join(", ")}{x.band === "likely" ? null : <span className="ml-2"><Badge kind="calc">Possible</Badge></span>}</div>
        </div>
        <ul className="col-start-2 mt-1 text-[14.5px] md:col-start-3 md:mt-0.5">{reasonsFor(x.reasons).slice(0, 2).map((r) => <li key={r}>{r}</li>)}</ul>
      </li>
    );
  };
  return (
    <div className="stack">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <div className="max-w-full"><Seg label="Position" items={ORDER[sport].map((p) => ({ href: `${base}?pos=${p}`, label: sport === "basketball" ? cap(posWord(p, true)) : p, on: p === at }))} /></div>
        {all ? <p className="text-[14.5px]">Tested on last year: {per100(all.hits, all.teams_named)} of 100 named teams were right. <a href="#proof">See the test</a></p> : null}
      </div>
      {list.length ? (
        <div className="guess md:!p-5">
          <h2 className="!text-calc">Teams likely to look for {words}</h2>
          <p className="muted mt-1 !max-w-none">Worked out by us from public rosters and last window&apos;s transfers, for {WINDOWS[sport].text}. It says what a team may want, nothing about any player.</p>
          <ol data-tour="needs" className="mt-1.5">{list.slice(0, 8).map(row)}</ol>
          {list.length > 8 ? <details><summary className="btn2 btn-sm mt-2 inline-flex cursor-pointer list-none">Show {list.length - 8} more teams</summary><ol>{list.slice(8).map(row)}</ol></details> : null}
        </div>
      ) : <Empty title={`No list for ${words} yet`}>Pick another position above.</Empty>}
      {test ? <Proof sport={sport} test={test} all={all ?? test} tests={tests} words={words} /> : null}
    </div>
  );
}

function Proof({ sport, test, all, tests, words }: { sport: SportKey; test: RBacktest; all: RBacktest; tests: RBacktest[]; words: string }) {
  const football = sport === "football";
  const table = ORDER[sport].map((p) => tests.find((t) => t.pos === p)).filter((t): t is RBacktest => !!t);
  const target = Number(/(\d+) or more/.exec(`${test.tested_on} ${test.note}`)?.[1] ?? 1);
  const same = Number(/was right (\d+) times/.exec(all.note)?.[1] ?? 0);
  const bars: [string, number, string, string][] = [
    ["Our list", per100(all.hits, all.teams_named), `${n(all.hits)} of ${n(all.teams_named)} named`, "bg-calc"],
    ["Simple rule", per100(all.rule_hits, all.rule_named), `${n(all.rule_hits)} of ${n(all.rule_named)} named`, "bg-[#9aa59f]"],
    ["Any team", Math.round(100 * Number(all.base_rate)), "picked at random", "bg-[#c6cec9]"],
  ];
  return (
    <Card title="How often was it right?" tour="proof" id="proof" aside={football ? "Window after the 2025 season, all positions" : "Spring 2026 window, all positions"}>
      <ul className="flex flex-col gap-2.5">
        {bars.map(([label, v, note, tone]) => (
          <li key={label} className="grid grid-cols-[88px_minmax(0,1fr)_auto] items-center gap-x-3 md:grid-cols-[120px_minmax(0,1fr)_250px]">
            <span className="text-[15px] font-semibold">{label}</span>
            <span className="h-[22px] rounded-r-[4px] bg-soft"><span className={`block h-full rounded-r-[4px] ${tone}`} style={{ width: `${v}%` }} /></span>
            <span className="whitespace-nowrap"><b className="num font-display text-[20px] font-extrabold leading-none">{v}</b> <span className="muted">of 100<span className="hidden md:inline">, {note}</span></span></span>
          </li>
        ))}
      </ul>
      <p className="muted mt-3 !max-w-none">The simple rule names a team where {football ? "a senior started 6 or more games at the position" : "a regular starter runs out of years"}.{!football && same ? ` It names more teams than we do. With as many names, we were right ${n(same)} times and the rule ${n(all.rule_hits)}: no clear win.` : ""}</p>
      <div className="mt-5 grid gap-x-10 gap-y-5 border-t border-line pt-4 lg:grid-cols-2">
        <div>
          <h3 className="mb-1">By position, right out of 100</h3>
          <table className="w-full">
            <thead><tr><th className="text-left">Position</th><th className="text-right">Our list</th><th className="!pr-0 text-right">Simple rule</th></tr></thead>
            <tbody>
              {table.map((t) => (
                <tr key={t.pos} className={t.pos === test.pos ? "bg-[#eff4fb] font-bold" : ""}>
                  <td className="!py-1.5">{cap(posWord(t.pos, true))}</td>
                  <td className="num !py-1.5 text-right">{per100(t.hits, t.teams_named)}</td>
                  <td className="num !py-1.5 !pr-0 text-right">{per100(t.rule_hits, t.rule_named)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="muted mt-1.5">For {words}, right means the team took {target} or more from other schools.</p>
        </div>
        <div>
          <h3 className="mb-1">Where we were wrong on {words}</h3>
          <ul>{[...test.misses.slice(0, 2), ...test.misses.slice(3, 5)].slice(0, 4).map((m) => <li key={m.team + m.why} className="rowline py-2 text-[14.5px]"><b>{m.team}.</b> {miss(m.why)}</li>)}</ul>
          <h3 className="mb-1 mt-4">How it works</h3>
          <p className="text-[14.5px]">We look at who is on each roster, how much they started and what the team took in the last window{football ? ", and whether the head coach changed" : ""}. We learn from earlier years what came before a team took transfers. Then we test on a year it had not seen.</p>
        </div>
      </div>
    </Card>
  );
}
