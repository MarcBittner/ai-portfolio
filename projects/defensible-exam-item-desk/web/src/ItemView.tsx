import { useEffect, useState } from "react";
import type { Draft, Item } from "./types";
import { SAY, value } from "./view";

function Options({ item, old }: { item: Item; old?: Item }) {
  return (
    <ol className="options">
      {item.options.map((o, k) => {
        const letter = "ABCD"[k];
        const note = item.notes[k] ?? "";
        const moved = old && (old.options[k] !== o || (old.key === letter) !== (item.key === letter));
        return (
          <li key={letter} className={`${note.startsWith("Right") ? "right" : ""} ${moved ? "moved" : ""}`}>
            <b>{letter}</b><span>{o}</span>{letter === item.key && <em>Key</em>}{note && <small>{note}</small>}
          </li>
        );
      })}
    </ol>
  );
}

export function ItemView({ item, out, needed, busy, draft, next, onRepair, onUse, onDrop, onConfirm, onOut, onNext }: {
  item: Item; out: boolean; needed: boolean; busy: boolean; draft: Draft | null; next: string;
  onRepair: () => void; onUse: (text: string) => void; onDrop: () => void; onConfirm: () => void; onOut: () => void; onNext: () => void;
}) {
  const [text, setText] = useState(item.text);
  const [said, setSaid] = useState("");
  useEffect(() => { setText(item.text); setSaid(""); }, [item.text]);
  const faulty = ["edit", "rekey", "rewrite"].includes(item.state);
  const copy = () => navigator.clipboard.writeText(item.brief).then(() => setSaid("Copied."), () => setSaid("Select the note to copy it."));
  return (
    <section id="item" aria-label={`Item ${item.id}`}>
      <div className="row between"><h2>{item.id}</h2><span className={`state ${item.state}`}>{out ? "Left out" : SAY[item.state]}</span></div>
      <p className="note">{item.domain}, {item.level} level{item.ref && `, syllabus ${item.ref}`}. {out ? "You left it out of this form." : needed ? "The shortest plan uses it." : "The shortest plan does not need it."}</p>
      {item.findings.map((f) => <p key={f.code + f.text} className={f.fix === "note" ? "tip" : "fault"}>{f.text}</p>)}
      {!item.findings.some((f) => f.fix !== "note") && <p className="good">{item.worked?.sure ? "The numbers in the stem lead to the key and to no other option." : item.state === "clean" ? "You confirmed the key of this text." : item.findings.some((f) => ["numbers", "missing", "unused"].includes(f.code)) ? "No writing fault found. The calculation is for you to check." : "No writing fault found. No calculation was recognized, so only a person can say that the key is right."}</p>}
      <p className="stem">{item.stem}</p>
      <Options item={item} />
      {item.worked && (
        <p className="note"><b>{item.worked.title}.</b> Read from the stem: {item.worked.values.map(([k, v]) => `${k.replace("_", " ")} ${value(v)}`).join("; ")}.
          {item.worked.right.length > 0 && <> {item.worked.sure ? "Worked out" : "The plain formula gives"}: {item.worked.right.map((r) => `${r.value} (${r.name})`).join("; ")}.</>}</p>
      )}
      <div className="row">
        {faulty && !draft && <button className="main" disabled={busy} onClick={onRepair}>Draft a repair</button>}
        {item.state === "confirm" && <button className="main" disabled={busy} onClick={onConfirm}>I checked the key: it is right</button>}
        <button disabled={busy} onClick={onOut}>{out ? "Take it back in" : "Leave it out"}</button>
        {next && <button onClick={onNext}>Next job: {next}</button>}
      </div>
      {draft && (
        <div className="draft" role="status">
          <h3>{draft.by === "model" ? `Draft by a language model (${draft.label})` : "Draft by the built-in rules, no model"}</h3>
          {draft.why && <p className="note">{draft.why}.</p>}
          {draft.changed ? <>
            <ul>{draft.did.map((d) => <li key={d}>{d}</li>)}</ul>
            <p className="stem">{draft.item.stem}</p>
            <Options item={draft.item} old={item} />
            <p className="note">{draft.item.state === "clean" ? "Checked again: the numbers lead to the key and to no other option." : "Checked again: no fault left. The key still needs your confirmation."}</p>
            <div className="row"><button className="main" disabled={busy} onClick={() => onUse(draft.item.text)}>Use this version</button><button onClick={onDrop}>Keep the old one</button></div>
          </> : <>
            <p>The rules cannot repair this one. It needs a writer. Send this note, or edit the item below.</p>
            <pre tabIndex={0}>{item.brief}</pre>
            <div className="row"><button onClick={copy}>Copy the note</button><button onClick={onDrop}>Close</button><span role="status">{said}</span></div>
          </>}
        </div>
      )}
      <details>
        <summary>Edit this item</summary>
        <textarea aria-label={`Text of ${item.id}`} value={text} onChange={(e) => setText(e.target.value)} />
        <p className="note">If a number was read wrongly, add a line such as <code>Read: {item.worked ? item.worked.values.map(([k, v]) => `${k}=${value(v).replace(/, /g, "/")}`).join(", ") : "dpmo=6210"}</code></p>
        <button disabled={busy || text === item.text} onClick={() => onUse(text)}>Check my version</button>
      </details>
    </section>
  );
}
