import { useState } from "react";
import type { Judged, Mark, Wave } from "./engine";
import { dayName, h, plural, startBy } from "./io";

function Person({ x, day, mark }: { x: Judged; day: number | null; mark: (id: string, name: string, m?: Mark) => void }) {
  const p = x.person;
  return (
    <li><span><b>{p.name}</b> <span className="small">{p.region}{p.kind === "contractor" ? ", contractor" : ""}</span> {x.hard && <span className="tag bad">{p.kind === "service" ? "job" : p.kind === "emergency" ? "emergency account" : "on call"}</span>}
      <span className="line">{/^(mac|i)OS/.test(x.why) ? x.why : x.why.charAt(0).toUpperCase() + x.why.slice(1)}. <b>{x.fix!.text}.</b> <span className="small">{x.fix!.hours ? h(x.fix!.hours) : "No repair time"}{x.fix!.lead ? `, ready after ${plural(x.fix!.lead, "working day")}` : ""}{startBy(x, day) && `, ${startBy(x, day)}`}</span></span></span>
      <span className="btns">{!x.fix!.exception && <button onClick={() => mark(p.id, p.name, "done")}>Repaired</button>}<button onClick={() => mark(p.id, p.name, "exception")}>Give an exception</button></span></li>
  );
}

export default function Team({ wave, all, mark }: { wave: Wave; all: Judged[]; mark: (id: string, name: string, m?: Mark) => void }) {
  const [more, setMore] = useState(false);
  const partly = all.filter((x) => x.state === "partly"), away = all.filter((x) => x.state === "away"), many = 12;
  const block = (l: Judged[], day: number | null = null) => <><ul className="people">{(more ? l : l.slice(0, many)).map((x) => <Person key={x.person.id} x={x} day={day} mark={mark} />)}</ul>{l.length > many && !more && <button onClick={() => setMore(true)}>Show all {l.length}</button>}</>;
  return (
    <section className="open"><h2>{wave.team}: {wave.day === null ? "cannot switch by the last day" : `switches on ${dayName(wave.day)}`}</h2>
      {wave.first.length > 0 ? <><h3>Repair before the switch</h3>{block(wave.first, wave.day)}</> : <p>Nothing has to be repaired before the switch.</p>}
      {wave.left.length > 0 && <><h3>{wave.day === null ? "Also locked out without a repair" : "Locked out on the day, and served by the help desk"}</h3>{block(wave.left)}</>}
      {wave.line.length > 0 && <><h3>When to switch back</h3><p>Switch the team back as soon as more people are locked out than the desk can serve that day: {wave.line.map((l) => `${l.region} more than ${l.calls}`).join(", ")}.</p></>}
      {partly.length > 0 && <details><summary>{plural(partly.length, "person keeps", "people keep")} a laptop and lose a second device</summary><ul>{partly.map((x) => <li key={x.person.id}>{x.person.name}: {x.why}.</li>)}</ul></details>}
      {away.length > 0 && <details><summary>{plural(away.length, "person has", "people have")} not signed in for 30 days</summary><p className="small">They open no ticket on the day, but they cannot sign in when they come back. Tell their managers.</p><ul>{away.map((x) => <li key={x.person.id}>{x.person.name}: {x.why}.</li>)}</ul></details>}
    </section>
  );
}
