import Link from "@/components/Link";
import { Bars, Card, Empty, Head, Seg } from "@/components/kit/ui";
import { posWord } from "@/components/study/words";
import { day } from "@/components/kit/fact";
import { REAL_AS_OF } from "@/lib/facts";
import { LEVELS, moveups } from "@/lib/real";
import { ctx } from "@/lib/ui";

export const metadata = { title: "Moving up a level" };

const MAIN: Record<string, string> = { QB: "Passing yards", RB: "Rushing yards", WR: "Receiving yards", TE: "Receiving yards", DL: "Tackles", LB: "Tackles", CB: "Tackles", S: "Tackles", K: "Field goals" };
type Line = { games?: number; starts?: number; ppg?: number; main?: number | null };
type Out = Record<"played_more" | "same" | "played_less" | "left_again", number> & { before: Line; after: Line };
const read = (o: Record<string, unknown>): Out => ({ ...((o.counts ?? o) as Out), before: o.before as Line, after: o.after as Line });

export default async function Page({ searchParams }: { searchParams: Promise<{ pos?: string; from?: string; to?: string }> }) {
  const [c, sp] = await Promise.all([ctx(), searchParams]);
  const rows = await moveups(c.sport);
  const football = c.sport === "football";
  const levels = [...LEVELS[c.sport]].sort((a, b) => (football ? ["FCS", "Group of Six", "Power Four"] : ["Low major", "Mid major", "High major"]).indexOf(a) - (football ? ["FCS", "Group of Six", "Power Four"] : ["Low major", "Mid major", "High major"]).indexOf(b));
  const positions = (football ? ["all", "QB", "RB", "WR", "TE", "OL", "DL", "LB", "CB", "S", "K"] : ["G", "F", "C"]).filter((p) => rows.some((r) => r.pos === p));
  const pos = sp.pos && positions.includes(sp.pos) ? sp.pos : positions[0];
  const from = sp.from && levels.includes(sp.from) ? sp.from : levels[1];
  const to = sp.to && levels.includes(sp.to) ? sp.to : levels[2];
  const href = (p: Partial<{ pos: string; from: string; to: string }>) => `/coach/moving-up?${new URLSearchParams({ pos, from, to, ...p })}`;
  const row = rows.find((r) => r.pos === pos && r.from_level === from && r.to_level === to);
  const o = row && row.n >= 10 ? read(row.outcomes) : null;
  const of100 = (v: number) => Math.round((100 * v) / (row?.n || 1));
  const who = pos === "all" ? "players" : posWord(pos, true);
  const measures: [string, number | null | undefined, number | null | undefined][] = o
    ? [["Games", o.before.games, o.after.games], ["Starts", o.before.starts, o.after.starts], football ? [MAIN[pos] ?? "", o.before.main, o.after.main] : ["Points a game", o.before.ppg, o.after.ppg]]
    : [];
  const num = (v: number | null | undefined) => (v == null ? "Unknown" : v.toLocaleString("en-US", { maximumFractionDigits: 1 }));
  const pairs = levels.flatMap((f) => levels.map((t) => ({ f, t, r: rows.find((r) => r.pos === pos && r.from_level === f && r.to_level === t) })));
  return (
    <div className="stack">
      <Head title="Moving up a level" lead="When players change level, do they play more or less the next season?" />
      <div className="flex flex-col gap-2.5">
        <div><span className="label mb-1 block">Position</span><Seg label="Position" items={positions.map((p) => ({ href: href({ pos: p }), label: p === "all" ? "All" : p, on: p === pos }))} /></div>
        <div className="flex flex-wrap gap-x-6 gap-y-2.5">
          <div className="max-w-full"><span className="label mb-1 block">From</span><Seg label="From level" items={levels.map((l) => ({ href: href({ from: l }), label: l, on: l === from }))} /></div>
          <div className="max-w-full"><span className="label mb-1 block">To</span><Seg label="To level" items={levels.map((l) => ({ href: href({ to: l }), label: l, on: l === to }))} /></div>
        </div>
      </div>
      {o && row ? (
        <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
          <Card>
            <p className="!max-w-none font-display text-[21px] font-extrabold leading-[1.2] text-deep md:text-[26px]">Of 100 {who} who went from {from} to {to}, {of100(o.played_more)} played more and {of100(o.played_less)} played less.</p>
            <p className="muted mb-4 mt-1.5 !max-w-none">{row.n.toLocaleString("en-US")} players in this group. It is about them, not about what any one player will do.</p>
            <Bars max={100} rows={[["Played more", o.played_more], ["Same", o.same], ["Played less", o.played_less], ["Left again", o.left_again]].map(([label, v]) => ({ label, value: of100(v as number), note: `${(v as number).toLocaleString("en-US")} players` }))} />
            <p className="muted mt-3 !max-w-none">{football ? "Played more: more starts than the season before, or as many starts and at least three more games." : "Played more: over two more minutes a game than the season before. Played less: over two fewer."} Left again: he changed school once more, whatever he played.</p>
            <p className="muted mt-1 !max-w-none">From public rosters and statistics, {row.years.replace(/^M/, "m")}. Read {day(REAL_AS_OF)}.</p>
          </Card>
          <Card title="The middle player, before and after">
            <table className="w-full">
              <thead><tr><th className="text-left">Median</th><th className="text-right">Season before</th><th className="text-right">Season after</th></tr></thead>
              <tbody>{measures.filter(([label, a, b]) => label && (a != null || b != null)).map(([label, a, b]) => <tr key={label}><td>{label}</td><td className="text-right">{num(a)}</td><td className="text-right font-bold">{num(b)}</td></tr>)}</tbody>
            </table>
            <p className="muted mt-2">Half of the group had more than this, half had less.</p>
          </Card>
        </div>
      ) : <Empty title="Not enough players to say.">Fewer than 10 {who} made this move in our rosters. Pick another position or level.</Empty>}
      <Card title={`Who played more, ${pos === "all" ? "all positions" : who}`}>
        <div>
          <table className="w-full table-fixed">
            <thead><tr><th className="!pr-1 text-left">From</th>{levels.map((t) => <th key={t} className="!whitespace-normal !pr-1 text-left md:pl-4">To {t}</th>)}</tr></thead>
            <tbody>
              {levels.map((f) => (
                <tr key={f}>
                  <td className="!align-middle !pr-1 text-[14px] font-semibold md:text-[15px]">{f}</td>
                  {levels.map((t) => {
                    const r = pairs.find((x) => x.f === f && x.t === t)?.r, on = f === from && t === to;
                    return (
                      <td key={t} className="!p-1">
                        {r && r.n >= 10 ? <Link href={href({ from: f, to: t })} scroll={false} aria-current={on ? "true" : undefined} className={`block rounded-md px-2 py-2 no-underline md:px-3 ${on ? "bg-deep text-white" : "bg-soft text-ink hover:bg-accentsoft"}`}><b className="num font-display text-[22px] font-extrabold leading-none">{Math.round((100 * read(r.outcomes).played_more) / r.n)}</b><span className={`block text-[13px] ${on ? "text-white/75" : "text-muted"}`}>of 100<span className="hidden md:inline">, {r.n.toLocaleString("en-US")} players</span></span></Link>
                          : <span className="block px-3 py-2 text-[13px] text-muted">Not enough players to say</span>}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
