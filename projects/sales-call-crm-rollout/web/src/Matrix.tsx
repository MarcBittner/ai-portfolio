import type { Plan } from "./types";
import { MODE, optionName, whyMode, whyNot } from "./words";

const ORDER = ["rules", "rules+small", "small", "small+large", "rules+small+large", "rules+large", "large", "rules+run", "run"];
type Props = {
  plan: Plan; names: Record<string, string>; limits: Record<string, string>; setLimit: (f: string, v: string) => void;
  open: { field: string; option: string } | null; show: (f: string, o: string) => void; pin: (f: string, o: string | null) => void;
};

export function Matrix({ plan, names, limits, setLimit, open, show, pin }: Props) {
  const columns = ORDER.filter((o) => Object.values(plan.fields)[0].options.some((x) => x.option === o));
  return (
    <section>
      <h2>Who reads which field</h2>
      <p>Each box shows how one way did on the same {plan.n} labelled calls. The plan's pick has a thick frame. Press a box to see its mistakes.
        {" "}<span className="key"><i className="r" />right <i className="w" />wrong <i className="m" />gap: the call says it, nothing was found</span></p>
      <p className="slide">Slide the table sideways for the models.</p>
      <div className="scroll"><table className="matrix">
        <thead><tr><th>CRM field and decision</th>{columns.map((c) => <th key={c}>{optionName(c)}</th>)}</tr></thead>
        <tbody>{Object.entries(plan.fields).map(([f, row]) => (
          <tr key={f}>
            <th scope="row">
              <span className="name">{names[f]}</span> <span className={"badge " + row.mode}>{MODE[row.mode]}</span>
              <div className="route">{optionName(row.chosen)}{row.pinned && <> (your choice) <button className="link" onClick={() => pin(f, null)}>Let the plan choose</button></>}</div>
              <p>{whyMode(row, plan.n)}</p>
              {whyNot(row, plan.budget) && <p className="held">{whyNot(row, plan.budget)}</p>}
              <label>Wrong values you accept in 100 calls
                <input type="number" min="0" max="100" step="any" value={limits[f]} onChange={(e) => setLimit(f, e.target.value)} /></label>
            </th>
            {columns.map((c) => {
              const o = row.options.find((x) => x.option === c)!;
              const isOpen = open?.field === f && open.option === c;
              const said = `${names[f]}, ${optionName(c)}: ${o.right + o.empty} right, ${o.wrong} wrong, ${o.missed} gaps`;
              return <td key={c}>
                <button className={"cell" + (c === row.chosen ? " pick" : "") + (isOpen ? " open" : "")} aria-label={said} aria-expanded={isOpen} onClick={() => show(f, c)}>
                  <span className="bar" aria-hidden="true">
                    <i className="r" style={{ flexGrow: o.right + o.empty }} /><i className="w" style={{ flexGrow: o.wrong }} /><i className="m" style={{ flexGrow: o.missed }} /></span>
                  <span className={o.wrong ? "wrong" : ""}>{o.wrong} wrong</span>
                  <span>{o.missed} {o.missed === 1 ? "gap" : "gaps"}</span>
                </button></td>;
            })}
          </tr>))}</tbody>
      </table></div>
    </section>
  );
}
