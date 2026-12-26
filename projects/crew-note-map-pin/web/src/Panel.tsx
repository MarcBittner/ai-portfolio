import type { Look } from "./App";
import type { Decision, Note, Reading, Work } from "./types";
import { factText, marked, slip } from "./view";

const TITLES = { ask: "No pin yet: ask the crew", conflict: "No pin: the facts do not agree", none: "No pin" };

type Props = {
  note: Note; reading?: Reading; decision?: Decision; work: Work; setWork: (w: Work) => void;
  only: number | null; setOnly: (k: number | null) => void; look: Look | null; onBack: () => void;
  next?: () => void; add?: () => void; added: boolean;
};

export function Panel({ note, reading, decision: d, work, setWork, only, setOnly, look, onBack, next, add, added }: Props) {
  const touched = work.answers.length > 0 || work.dropped.length > 0;
  const across = d?.nearest && d.asset && d.nearest.id !== d.asset;
  const phone = d?.relax.some((r) => r.clauses.length === 1 && d.clauses[r.clauses[0]].kind === "phone");
  return (
    <><section className="panel first" aria-live="polite">
      {look && <div className="look"><b>Test note {look.test.id}</b> under “{look.plan}”. The crew meant <b>{look.test.meant}</b>.
        <button onClick={onBack}>Back to release check</button></div>}
      <blockquote>{marked(note.text, reading?.clauses ?? []).map((p, i) => (p.used ? <mark key={i}>{p.text}</mark> : p.text))}</blockquote>
      {!d ? <p>Reading the note.</p> :
        <div className={`verdict ${look && d.asset && d.asset !== look.test.meant ? "wrong" : d.state}`}>
          <h2>{d.state === "placed" ? (look && d.asset !== look.test.meant ? `Wrong pin: ${d.asset}` : `Pin set: ${d.asset}`)
            : d.state === "conflict" && phone ? "No pin: the phone and the words disagree" : TITLES[d.state]}</h2>
          <p>{d.reason}</p>
          {d.state === "conflict" && !look && <>
            <p className="ask"><b>Ask the crew:</b> {d.relax[0].ask}</p>
            <div className="choices">{d.relax.slice(0, 4).map((r) => (
              <button key={r.clauses.join()} className="primary" onClick={() => setWork({ ...work, dropped: [...work.dropped, ...r.clauses] })}>
                {slip(d, r)}</button>))}</div>
          </>}
          {d.question && !look && <>
            <p className="ask"><b>Ask the crew:</b> {d.question.text}</p>
            <div className="choices">
              {d.question.options.map((o) => (
                <button key={o.value} className="primary" onClick={() => setWork({ ...work, answers: [...work.answers, { key: d.question!.key, value: o.value }] })}>
                  {o.label}</button>))}
              <button onClick={() => setWork({ ...work, answers: [...work.answers, { key: d.question!.key, value: null }] })}>Crew cannot say</button>
            </div>
          </>}
          {across && !look && <p>The pin nearest to the phone is {d.nearest!.id}. A map that only uses the phone would have pinned that one.</p>}
          {!d.asset && d.nearest && <p>The pin nearest to the phone is {d.nearest.id}, {d.nearest.metres.toLocaleString("en-US")} m from it. This tool does not guess it.</p>}
          {!look && (touched || next) && <div className="choices">
            {d.asset && next && <button onClick={next}>Next open note</button>}
            {add && <button onClick={add}>Add to test notes</button>}
            {touched && <button onClick={() => setWork({ answers: [], dropped: [] })}>Undo my answers</button>}
          </div>}
          {added && <p role="status">This note is in the test notes now. See Release check.</p>}
        </div>}
    </section>
    {d && <section className="panel second">
        <h3>Facts, and how many assets fit each one</h3>
        <ul className="facts">{d.clauses.map((c) => {
          const area = Boolean(d.areas?.masks[c.number]) && !c.useless;
          return <li key={c.number} className={c.dropped || c.useless ? "off" : c.kind === "phone" ? "is-phone" : ""}>
            <div><b>{factText(c)}</b>
              <small>{c.kind === "phone" ? c.quote : `“${c.quote}”`}
                {c.dropped ? (look ? ". Set aside by this change" : ". Set aside by you") : c.useless ? (c.kind === "phone" && d.clauses.some((x) => x.anchor?.phone && x.kind === "distance")
                  ? ". Not used, the note says how far off it is" : ". Not used, the phone's position is missing or too old") : ""}</small></div>
            <span className="num">{c.useless ? "" : c.fits.length}</span>
            {area ? <button aria-pressed={only === c.number} onClick={() => setOnly(only === c.number ? null : c.number)}>
              {only === c.number ? "Show all" : "Show area"}</button> : <span />}
          </li>;
        })}</ul>
        {d.rivals.length > 1 && !d.question && d.asset && d.rivals[1].worst !== null &&
          <p className="small">Next closest: {d.rivals.find((r) => r.id !== d.asset)?.id}, out by {Math.abs(d.rivals.find((r) => r.id !== d.asset)?.worst ?? 0)} m.</p>}
        {reading && <p className="small">Read by: <b>{reading.reader === "model" ? `${reading.label}, checked against the note` : "Fixed rules"}</b>. {reading.why}</p>}
        {reading && reading.ignored.length > 0 && <details open={reading.reader === "model"}><summary>Not used ({reading.ignored.length})</summary>
          <ul className="small">{reading.ignored.map((t, i) => <li key={i}>{t}</li>)}</ul></details>}
    </section>}</>
  );
}
