import { useState } from "react";
import type { Answer, Door, Files, Key, Need } from "./types.ts";
import { num, pieces, place, plural, share } from "./words.ts";

const left = (p: number) => `${(p / 65536) * 100}%`;

/** The port range a program picks from, with the closed part in red. Everything outside the range is empty. */
function Strip({ need }: { need: Need }) {
  const closed = need.stops.flatMap((s) => pieces(s.ports));
  return (
    <div className="strip" role="img" aria-label={`Ports ${need.ports}: ${share(need)}`}>
      {pieces(need.ports).map((p) => <i key={p.lo} className="ok" style={{ left: left(p.lo), width: left(p.hi - p.lo + 1) }} />)}
      {closed.map((p, k) => <i key={k} className="no" style={{ left: left(p.lo), width: left(p.hi - p.lo + 1) }} />)}
    </div>
  );
}

function RuleFile({ text, path, stop, name }: { text: string; path: number[]; stop: number; name: string }) {
  const lines = text.replace(/\r\n?/g, "\n").replace(/\n$/, "").split("\n");
  return (
    <figure className="file">
      <figcaption>{name}</figcaption>
      <pre tabIndex={0}>{lines.map((l, i) => (
        <span key={i} className={i + 1 === stop ? "hit" : path.includes(i + 1) ? "met" : ""}><b>{i + 1}</b>{l || " "}{"\n"}</span>
      ))}</pre>
    </figure>
  );
}

function Broken({ need, files, names }: { need: Need; files: Files; names: Record<Key, string> }) {
  const [shown, show] = useState(false);
  const main = need.stops[0];
  const from = main.sources.length > 60 ? place(need.from) : main.sources;
  const policy = /policy\s+drop/.test(main.text);
  return (
    <li>
      <div className="row">
        <p className="way"><b>{place(need.from)}</b> to <b>{need.only ?? place(need.to)}</b><small>{need.proto} {need.ports}</small></p>
        <p>{need.why}.<small className="bad">If it is stopped: {need.breaks}.</small></p>
        <div>{need.total > 1 && <Strip need={need} />}<p className="bad count">{share(need)}</p></div>
        <button aria-expanded={shown} onClick={() => show(!shown)}>{shown ? "Hide the rule" : "Show the rule"}</button>
      </div>
      {shown && (
        <div className="why">
          <p>Port source: {need.asks}. {need.picks && need.total > 1 && "The program picks a port itself, so each port of the range has to be open."}</p>
          <p>{policy ? `No rule accepts ${main.ports} from ${from}, so the policy on line ${main.line} drops it.` : `Line ${main.line} stops ${main.ports} from ${from}.`}
            {need.stops.length > 1 && ` ${plural(need.stops.length - 1, "other line")} stops more of it.`}</p>
          <RuleFile name={names[need.to]} text={files[need.to]} path={main.path} stop={main.line} />
        </div>
      )}
    </li>
  );
}

const who = (d: Door) => d.anywhere ? "anybody who can reach the host" : d.strangers ? `${plural(d.strangers, "address", "addresses")} that ${d.strangers === 1 ? "is" : "are"} no host of this cluster` : `${plural(d.own, "host")} of this cluster with no need for it`;

export function Draft({ a, files, names }: { a: Answer; files: Files; names: Record<Key, string> }) {
  const shut = a.needs.filter((n) => n.state !== "open"), fine = a.needs.filter((n) => n.state === "open");
  return (
    <>
      <section>
        <h2>{shut.length ? "What the draft stops" : "The draft stops nothing the cluster needs"}</h2>
        {shut.some((n) => n.total > 1) && <p className="key">Each strip runs from port 0 to 65535. <span><b className="no" />needed but closed</span> <span><b className="ok" />needed and open</span></p>}
        {shut.length > 0 && <ul className="needs">{shut.map((n) => <Broken key={n.id} need={n} files={files} names={names} />)}</ul>}
        <details>
          <summary>{plural(fine.length, "connection")} that {fine.length === 1 ? "gets" : "get"} through</summary>
          <div className="scroll"><table>
            <thead><tr><th>From</th><th>To</th><th>Ports</th><th>For</th><th>Let in by</th></tr></thead>
            <tbody>{fine.map((n) => <tr key={n.id}><td>{place(n.from)}</td><td>{n.only ?? place(n.to)}</td><td>{n.proto} {n.ports}</td><td>{n.why}</td><td>{names[n.to]}, line {n.line}</td></tr>)}</tbody>
          </table></div>
        </details>
      </section>
      <section>
        <h2>{a.doors.length ? "What it leaves open for no reason" : "It leaves nothing open without a reason"}</h2>
        {a.doors.length > 0 && <div className="scroll"><table>
          <thead><tr><th>Rule</th><th>Lets in, beyond what is needed</th></tr></thead>
          <tbody>{a.doors.map((d) => (
            <tr key={d.role + d.line} className={d.anywhere ? "wide" : ""}>
              <td><code>{d.text}</code><small>{names[d.role]}, line {d.line}</small></td>
              <td>{who(d)}<small>{d.protos} {d.ports}</small></td>
            </tr>))}</tbody>
        </table></div>}
        {a.notes.map((n) => <p key={n} className="note">{n}</p>)}
      </section>
    </>
  );
}

export const counts = (a: Answer) => ({
  shut: a.needs.filter((n) => n.state !== "open").length, wide: a.doors.filter((d) => d.anywhere).length, all: num(a.needs.length),
});
