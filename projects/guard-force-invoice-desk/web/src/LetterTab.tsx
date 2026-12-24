import { useState } from "react";
import { post, save } from "./api";
import type { Case, Letter } from "./types";

const WRITING = "Writing. This can take half a minute.";

export default function LetterTab({ c }: { c: Case }) {
  const [letter, setLetter] = useState<Letter | null>(null);
  const [state, setState] = useState("");
  const write = async () => {
    setState(WRITING);
    try { setLetter(await post<Letter>("/api/letter", c)); setState(""); } catch (e) { setState((e as Error).message); }
  };
  const copy = async () => {
    try { await navigator.clipboard.writeText(letter!.text); setState("Copied."); } catch { setState("The browser refused. Mark the text and copy it."); }
  };
  return (
    <section>
      <h2>Letter to the vendor</h2>
      <p>Says what is paid, disputed and held, with every line behind it. A language model may write the opening. The rules fill in the amounts and write the list. Nothing is sent.</p>
      <div className="row spaced">
        <button className="main" onClick={write} disabled={state === WRITING}>Write the letter</button>
        {letter && <><button onClick={copy}>Copy</button><button onClick={() => save("letter-to-vendor.txt", letter.text)}>Download</button></>}
        <span role="status">{state}</span>
      </div>
      {letter && <><p className="note"><b>{letter.by_model ? `Opening written by ${letter.source}.` : "This is the plain template."}</b> {letter.checked}</p>
        <pre className="letter">{letter.text}</pre></>}
    </section>
  );
}
