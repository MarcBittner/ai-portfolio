import { useMemo } from "react";
import { show } from "./dates";
import { canWait, compare, pin, shortage, solve } from "./engine";
import { NumberField } from "./fields";
import type { Plan, Way } from "./types";
import { num, plural } from "./view";

export function Ways({ plan, change }: { plan: Plan; change: (p: Plan, line?: string) => boolean }) {
  const rows = useMemo(() => {
    const s = solve(plan), short = s ? null : shortage(plan);
    const why = short ? `breaks on ${show(short.date)}` : "";
    return plan.pieces.map((piece) => {
      const pick = s?.picks.find((x) => x.piece.id === piece.id);
      return { piece, pick, ways: piece.ways.map((way) => ({ way, verdict: verdict(way) })) };

      function verdict(way: Way): { text: string; tone: string } {
        if (piece.done) return piece.done === way.id ? { text: "Built", tone: "ok" } : { text: "", tone: "" };
        if (!s) return piece.pinned === way.id ? { text: `Chosen by you. The plan ${why}. The "Plan" screen has answers.`, tone: "bad" } : { text: "Compared once the plan holds.", tone: "" };
        if (!pick) return { text: "Nobody needs it yet", tone: "" };
        if (pick.way.id === way.id) {
          const cost = pick.build + pick.hand + pick.payback;
          return { text: `Chosen${piece.pinned ? " by you" : ""}. ${plural(cost, "day")} until ${show(plan.until)}: ${num(pick.build)} to build, ${num(pick.hand)} by hand, ${num(pick.payback)} to replace.`, tone: "ok" };
        }
        if (way.oneWay && piece.pinned !== way.id) return { text: `Refused, one-way door. ${way.oneWay}`, tone: "bad" };
        const c = compare(plan, piece.id, way.id);
        if (!c) return { text: "", tone: "" };
        if ("breaks" in c) return { text: `Breaks on ${show(c.breaks)}. ${way.kind === "proper" ? "There is no time for it now." : "The plan stops holding there."}`, tone: "bad" };
        return { text: c.extra > 0 ? `Fits, but costs ${plural(c.extra, "day")} more by ${show(plan.until)}.` : c.extra < 0 ? `Fits and costs ${plural(-c.extra, "day")} less by ${show(plan.until)}.` : "Fits at the same cost.", tone: "" };
      }
    });
  }, [plan]);

  const set = (piece: string, way: string, field: "days" | "load" | "undo" | "undoPer") => (v: number) =>
    change({ ...plan, pieces: plan.pieces.map((p) => (p.id !== piece ? p : { ...p, ways: p.ways.map((w) => (w.id === way ? { ...w, [field]: v } : w)) })) });

  return (
    <section>
      <h2>Ways to build each piece, and why one is chosen</h2>
      <p className="soft">A shortcut is a loan. It saves days now, may cost hand work every week, and must be replaced by {show(plan.until)} or before a customer who accepts only the proper way. Change a number and the plan is worked out again.</p>
      {rows.map(({ piece, ways }) => (
        <article key={piece.id} className="piece">
          <div className="row spread">
            <h3>{piece.name}</h3>
            {piece.pinned && !piece.done && <button onClick={() => change(pin(plan, piece.id))}>Let the planner choose</button>}
          </div>
          {piece.after.length > 0 && <p className="soft">Rests on: {piece.after.map((a) => plan.pieces.find((p) => p.id === a)!.name).join(", ")}</p>}
          <div className="scroll">
            <table>
              <thead><tr><th>Way</th><th>Days to build</th><th>Hand work, days a week for each customer</th><th>Days to replace</th><th>More for each customer</th><th>What it does to the plan</th><th /></tr></thead>
              <tbody>
                {ways.map(({ way, verdict }) => (
                  <tr key={way.id} className={verdict.tone}>
                    <td data-label="Way"><i className={`bar ${way.kind}`} /> {way.label}</td>
                    <td data-label="Days to build"><NumberField hideLabel label={`${way.label}, days to build`} value={way.days} min={0} max={100} set={set(piece.id, way.id, "days")} /></td>
                    <td data-label="Hand work, days a week for each customer"><NumberField hideLabel label={`${way.label}, hand work`} value={way.load} min={0} max={5} set={set(piece.id, way.id, "load")} /></td>
                    {way.kind === "proper" ? <td data-label="Days to replace" colSpan={2} className="soft">stays</td> : way.oneWay ? <td data-label="Days to replace" colSpan={2} className="soft">cannot be repaired</td> : (
                      <>
                        <td data-label="Days to replace"><NumberField hideLabel label={`${way.label}, days to replace`} value={way.undo} min={0} max={100} set={set(piece.id, way.id, "undo")} />{canWait(way) && <span className="soft">good enough</span>}</td>
                        <td data-label="More for each customer"><NumberField hideLabel label={`${way.label}, days to replace for each customer`} value={way.undoPer} min={0} max={20} set={set(piece.id, way.id, "undoPer")} /></td>
                      </>
                    )}
                    <td data-label="What it does to the plan" className="why">{verdict.text}</td>
                    <td>{!piece.done && piece.pinned !== way.id && <button aria-label={`Use ${way.label}`} onClick={() => change(pin(plan, piece.id, way.id), `${piece.name}: you chose "${way.label}".`)}>Use this way</button>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </article>
      ))}
    </section>
  );
}
