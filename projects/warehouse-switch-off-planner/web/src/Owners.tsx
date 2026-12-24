import { useEffect, useRef, useState } from "react";
import { call, Refused } from "./api";
import { Answers } from "./TablePanel";
import type { Answer, Desk, Plan, Question } from "./types";
import { join, many, size } from "./view";

type Props = { desk: Desk; plan: Plan; asked: string; onAsked: (t: string) => void; onAnswer: (t: string, a: Answer | null) => void };

export function CopyButton({ text, label = "Copy" }: { text: string; label?: string }) {
  const [said, setSaid] = useState("");
  useEffect(() => { if (!said) return; const t = setTimeout(() => setSaid(""), 2500); return () => clearTimeout(t); }, [said]);
  const copy = () => navigator.clipboard ? navigator.clipboard.writeText(text).then(() => setSaid("Copied"), () => setSaid("Select the text to copy it")) : setSaid("Select the text to copy it");
  return <button onClick={copy}>{said || label}</button>;
}

function Letter({ desk, table }: { desk: Desk; table: string }) {
  const [got, setGot] = useState<Question | null>(null);
  const [wrong, setWrong] = useState<string[]>([]);
  const box = useRef<HTMLElement>(null);
  useEffect(() => { box.current?.scrollIntoView({ block: "nearest" }); }, [table]);
  useEffect(() => {
    let live = true;
    setGot(null); setWrong([]);
    call<Question>("/api/question", { ...desk, table }).then((q) => { if (live) setGot(q); }, (e: Refused) => { if (live) setWrong(e.lines); });
    return () => { live = false; };
  }, [desk, table]);
  return (
    <aside className="panel letter" ref={box} aria-live="polite">
      <h3>To the owner of {table}</h3>
      {!got && !wrong.length && <p>Writing…</p>}
      {wrong.map((w) => <p className="alarm" key={w}>{w}</p>)}
      {got && <>
        <pre className="mail">{got.text}</pre>
        <CopyButton text={got.text} label="Copy the question" />
        <p className="note">{got.source === "model" ? "The AI model wrote what the table holds, from its SQL. Code checked that sentence and wrote the rest from the plan."
          : got.source === "rejected" ? `The AI model's sentence was not used: ${join(got.wrong)}. A fixed rule described the table from its SQL instead.`
          : got.asked ? "The AI model did not answer. A fixed rule described the table from its SQL." : "Written without an AI model: a fixed rule described the table from its SQL."}</p>
      </>}
    </aside>
  );
}

export function Owners({ desk, plan, asked, onAsked, onAnswer }: Props) {
  const owners = desk.terms.owners;
  const rows = plan.tables.filter((t) => t.fate.state === "waiting" || t.fate.state === "agreed" || owners[t.name]);
  const with_ = (name: string) => plan.tables.filter((t) => t.fate.follows.length === 1 && t.fate.follows[0] === name).map((t) => t.name);
  const open = plan.tables.find((t) => t.name === asked && !t.fate.move && !t.fate.follows.length);
  return (
    <section>
      <h2>{plan.waiting.length ? `${many(plan.waiting.length, "table")} still ${plan.waiting.length === 1 ? "needs" : "need"} an answer` : "Every owner has answered"}</h2>
      <p>A log shows who read a table, not who will ask for it later. So nothing is left behind without a yes from its owner. A “keep it” brings the table back with all that fills it, and the date moves.</p>
      <div className="estate">
        <div className="scroll"><table className="cards">
          <thead><tr><th>Table</th><th>Size</th><th>Stays behind with it</th><th>Owner says</th><th>Question</th></tr></thead>
          <tbody>{rows.map((t) => (
            <tr key={t.name}><th scope="row">{t.name}</th><td data-label="Size">{size(t.size_gb)}</td>
              <td data-label="Stays behind with it">{with_(t.name).join(", ") || (t.fate.move ? "it moves" : "nothing")}</td>
              <td><Answers table={t.name} answer={owners[t.name]} onAnswer={onAnswer} /></td>
              <td>{t.fate.move ? "" : <button aria-pressed={asked === t.name} onClick={() => onAsked(t.name)}>Draft</button>}</td></tr>))}
            {!rows.length && <tr><td colSpan={5}>Every table has a reader, so there is nobody to ask.</td></tr>}
          </tbody>
        </table></div>
        {open ? <Letter desk={desk} table={open.name} /> : <aside className="panel"><p>Press Draft in a row to write the question to that owner.</p></aside>}
      </div>
    </section>
  );
}
