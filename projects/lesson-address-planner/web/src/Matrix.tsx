import { useState } from "react";
import type { Cell, Reply, Setup } from "./api";
import { alternates, language, number, role, short } from "./words";

export function Matrix({ reply, setup, onLesson, onMain }: { reply: Reply; setup: Setup; onLesson: (key: string) => void; onMain: (url: string, old: string) => void }) {
  const [picked, setPicked] = useState("");
  const lesson = reply.lessons.find((l) => l.key === reply.open);
  // The first look opens a cell that shows the problem.
  const cell = reply.cells.find((c) => c.url === picked)
    ?? reply.cells.find((c) => c.look === "bad" && c.say.startsWith("points to")) ?? reply.cells.find((c) => c.look === "bad") ?? reply.cells[0];
  return (
    <section>
      <h2>One lesson at {lesson?.addresses ?? reply.cells.length} {(lesson?.addresses ?? reply.cells.length) === 1 ? "address" : "addresses"}</h2>
      <label className="field"><span>Lesson</span>
        <select value={reply.open} onChange={(e) => onLesson(e.target.value)}>
          {!lesson && <option value={reply.open}>{short(reply.open)}</option>}
          {reply.lessons.map((l) => <option key={l.key} value={l.key}>{l.title} ({l.risk ? `${number(l.risk)} searches at risk` : l.untidy ? "loose ends" : "fine"})</option>)}
        </select></label>
      {reply.more > 0 && <p className="quiet">The {reply.lessons.length} lessons with the most searches are listed. {number(reply.more)} more count in the totals and in the downloads.</p>}
      <div className="scroll"><table className="matrix">
        <thead><tr><th>Address</th>{reply.langs.map((l) => <th key={l}>{language(l)}</th>)}</tr></thead>
        <tbody>{reply.rows.map((row) => <tr key={row}><th>{row}</th>{reply.langs.map((l) => {
          const c = reply.cells.find((x) => x.row === row && x.lang === l);
          return <td key={l} data-label={language(l)} className={c ? "" : "none"}>{c && <button className={c.look} aria-pressed={c.url === cell?.url} onClick={() => setPicked(c.url)}>
            <span>{c.say}</span><small>{{ main: "★ main", own: "★ own text", copy: "copy", untranslated: "not translated" }[c.role]}</small></button>}</td>;
        })}</tr>)}</tbody>
      </table></div>
      <p className="legend quiet"><i className="good" /> found <i className="loose" /> found, but hreflang or sitemap is wrong <i className="bad" /> does harm <i className="rest" /> stands aside</p>
      {cell && <Detail cell={cell} shipped={setup.shipped.length > 0} onMain={() => { onMain(cell.url, cell.main); setPicked(cell.url); }} />}
    </section>
  );
}

function Detail({ cell: c, shipped, onMain }: { cell: Cell; shipped: boolean; onMain: () => void }) {
  const robots = c.now.blocked ? "blocked by robots.txt" : c.now.noindex ? "noindex" : "open";
  const rows: [string, string[], string[]][] = [
    ["Canonical", [short(c.now.canonical)], [short(c.to.canonical)]],
    ["Hreflang", alternates(c.now), alternates(c.to)],
    ["Crawlers", [robots], ["open"]],
    ["In the sitemap", [c.now.sitemap ? "yes" : "no"], [c.to.sitemap ? "yes" : "no"]],
    ["Words without JavaScript", [`${c.words[0]} of ${c.words[1]}`], [c.role === "main" || c.role === "own" ? `${c.words[1]} of ${c.words[1]}` : "no matter"]],
  ];
  return (
    <div className="detail">
      <h3>{short(c.url)}</h3>
      <p>{role(c)}</p>
      {c.notes && <p><b>What is wrong with this version of the lesson:</b></p>}
      {c.notes && <ul>{c.notes.map((n) => <li key={n}>{n[0].toUpperCase() + n.slice(1)}.</li>)}</ul>}
      <div className="scroll"><table className="tags">
        <thead><tr><th /><th>{shipped ? "Now" : "Today"}</th><th>Planned</th></tr></thead>
        <tbody>{rows.map(([name, now, to]) => {
          const differs = to[0] !== "no matter" && now.join() !== to.join() && !(name === "Canonical" && now[0] === "none" && to[0] === short(c.url));
          return <tr key={name}><th>{name}</th><td>{now.map((x) => <div key={x} className={differs && !to.includes(x) ? "off" : ""}>{x}</div>)}</td><td>{to.map((x) => <div key={x} className={differs && !now.includes(x) ? "new" : ""}>{x}</div>)}</td></tr>;
        })}</tbody>
      </table></div>
      {c.role === "copy" && <button className="plain" onClick={onMain}>Make this the main address</button>}
      {c.head && <details><summary>HTML head as the crawler got it</summary><pre>{c.head}</pre></details>}
    </div>
  );
}
