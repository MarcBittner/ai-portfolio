import { useState } from "react";
import type { Fault, Program, State } from "./api";
import { headline, many, number, signed, WAY_OUT } from "./words";

export const STATE: Record<State, string> = { missed: "Gets through", warned: "Only warns", caught: "Stopped", harmless: "Harmless" };
const ORDER: State[] = ["missed", "warned", "caught", "harmless"];

export default function Mistakes({ p, tolerance }: { p: Program; tolerance: number }) {
  const [open, setOpen] = useState<string | null>(p.worst);
  const list = [...p.faults].sort((a, b) => ORDER.indexOf(a.state) - ORDER.indexOf(b.state) || b.seen - a.seen);
  return <section>
    <h2>{p.name}: what each mistake does to the report</h2>
    {p.red.length > 0 && <p className="hot">Red on today's good data, so these say nothing about mistakes: {p.red.join("; ")}.</p>}
    {p.noisy.length > 0 && <p className="hot">Went red on an earlier load that was fine: {p.noisy.join("; ")}. People stop reading such a test.</p>}
    <ul className="mistakes">{list.map((f) => {
      const top = headline(f), on = f.id === open;
      return <li key={f.id} className={f.state}>
        <button aria-expanded={on} onClick={() => setOpen(on ? null : f.id)}>
          <span className={"mark " + f.state}>{STATE[f.state]}</span>
          <span className="title">{f.title}</span>
          <span className="figure">{f.effect.off === 0 ? "report unchanged" : <>{top.label.replace(", $", "")}: {top.label.endsWith("$") ? "$" : ""}{number(top.right)} reads <b>{top.label.endsWith("$") ? "$" : ""}{number(top.wrong)}</b> ({signed(top.percent)}){f.effect.off > 3 * Math.abs(top.percent) && f.effect.counties[0] && <small>{f.effect.counties[0].county} off by {number(f.effect.counties[0].off)}%</small>}</>}</span>
          <span className="seen">{f.seen}x last year</span>
        </button>
        {on && <Detail f={f} p={p} tolerance={tolerance} />}
      </li>;
    })}</ul>
  </section>;
}

function Detail({ f, p, tolerance }: { f: Fault; p: Program; tolerance: number }) {
  const fix = p.all.tests.filter((t) => t.sees.includes(f.title));
  const running = p.tests - p.red.length;
  return <div className="detail">
    <p>{f.story}</p>
    {f.diff && <pre className="diff">{f.diff.file}{"\n"}{f.diff.old.split("\n").map((l) => <del key={l}>- {l}{"\n"}</del>)}{f.diff.new && f.diff.new.split("\n").map((l) => <ins key={l}>+ {l}{"\n"}</ins>)}</pre>}
    <p><b>{f.by.length === 0 ? `${many(running, "green test")} ran on this data. Not one went red.` : `${f.state === "warned" ? "Warned by" : "Stopped by"}: ${f.by.join("; ")}.`}</b>
      {f.state === "warned" && " A warning does not hold the report back."}</p>
    {f.state === "harmless" && <p>{f.effect.off === 0 ? "The report comes out the same, so it is not counted." : `No figure is off by more than ${tolerance}%, so it is not counted.`}</p>}
    {(f.state === "missed" || f.state === "warned") && <p>{f.silent ? WAY_OUT[f.diff ? "code" : "data"] : fix.length > 0 ? <>What would stop it: {fix.map((t, i) => <span key={t.label}>{i > 0 && "; "}<code>{t.label}</code></span>)}.</> : "A test in the file already sees it, but only warns. Raise its severity to error."}</p>}
    {f.effect.counties.length > 0 && <div className="scroll"><table className="counties"><thead><tr><th>County</th>{f.effect.totals.map((t) => <th key={t.label}>{t.label}: right</th>).flatMap((x, i) => [x, <th key={"w" + i}>in the report</th>])}<th>Off by</th></tr></thead>
      <tbody>{f.effect.counties.map((c) => <tr key={c.county}><td>{c.county}</td>{c.right.flatMap((a, i) => [<td key={"r" + i}>{number(a)}</td>, <td key={"w" + i}>{a === c.wrong[i] ? number(a) : <b className="hot">{number(c.wrong[i])}</b>}</td>])}<td>{number(c.off)}%</td></tr>)}</tbody></table>
      {f.effect.more > 0 && <p>And {many(f.effect.more, "more county", "more counties")}.</p>}</div>}
  </div>;
}
