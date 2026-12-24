import { useEffect, useState } from "react";
import { call, type About, type PersonLine, type Run } from "./api";
import { ANSWER, show } from "./format";

const PAGE = 25;

export function People({ about, run, show: open }: { about: About; run: Run; show: (person: string) => void }) {
  const [people, setPeople] = useState<PersonLine[]>([]);
  const [filter, setFilter] = useState("changed");
  const [text, setText] = useState("");
  const [most, setMost] = useState(PAGE);
  useEffect(() => { call<PersonLine[]>(`/api/runs/${run.id}/people`).then(setPeople).catch(() => setPeople([])); }, [run.id]);
  const names = run.options.kind === "suppliers" ? ["current supplier", "new supplier"] : ["first version", "second version"];
  const fits = (p: PersonLine) => (text ? p.person.toLowerCase().includes(text.toLowerCase())
    : filter === "all" || (filter === "changed" ? p.changed === "answer" || p.changed === "reason" : p.causes.includes(filter)));
  const found = people.filter(fits);
  return (
    <section className="panel">
      <h2>People</h2>
      <div className="row">
        <label>Show <select value={filter} onChange={(e) => { setFilter(e.target.value); setMost(PAGE); }}>
          <option value="changed">Answer or reason changes</option>
          {run.summary?.causes.map((c) => <option key={c.id} value={c.id}>{c.text}</option>)}
          <option value="all">Everyone</option>
        </select></label>
        <label>Find a person <input value={text} onChange={(e) => setText(e.target.value)} placeholder="P-090" size={10} /></label>
        <span>{found.length} {found.length === 1 ? "person" : "people"}</span>
      </div>
      <div className="scroll">
        <table>
          <thead><tr><th>Person</th><th>Answer, {names[0]}</th><th>Answer, {names[1]}</th><th className="n">Income, {names[0]}</th><th className="n">Income, {names[1]}</th><th>Cause</th></tr></thead>
          <tbody>{found.slice(0, most).map((p) => (
            <tr key={p.person}>
              <td><button className="link" onClick={() => open(p.person)}>{p.person}</button></td><td>{ANSWER[p.answers[0]]}</td><td>{ANSWER[p.answers[1]]}{p.changed === "reason" ? ", another reason" : ""}</td>
              <td className="n">{show(p.income[0])}</td><td className="n">{show(p.income[1])}</td><td>{(p.answer_causes.length ? p.answer_causes : p.causes).map((c) => about.causes[c]?.text).join("; ")}</td>
            </tr>
          ))}</tbody>
        </table>
      </div>
      {found.length > most && <button className="quiet" onClick={() => setMost(most + 100)}>Show more</button>}
    </section>
  );
}
