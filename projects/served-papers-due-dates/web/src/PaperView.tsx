import { useEffect, useRef } from "react";
import type { Paper } from "./types";

/** A paper as plain text, with the sentence a date comes from marked. */
export function PaperView({ paper, words, close }: { paper: Paper; words: string; close: () => void }) {
  const box = useRef<HTMLDialogElement>(null);
  const mark = useRef<HTMLElement>(null);
  useEffect(() => {
    box.current?.showModal();
    mark.current?.scrollIntoView({ block: "center" });
  }, []);
  const found = words ? paper.text.indexOf(words) : -1;
  return (
    <dialog ref={box} onClose={close} aria-label={paper.title}>
      <div className="paper-head">
        <strong>{paper.title}</strong>
        <button onClick={() => box.current?.close()}>Close</button>
      </div>
      <pre>
        {found < 0 ? paper.text : (
          <>
            {paper.text.slice(0, found)}
            <mark ref={mark}>{words}</mark>
            {paper.text.slice(found + words.length)}
          </>
        )}
      </pre>
    </dialog>
  );
}
