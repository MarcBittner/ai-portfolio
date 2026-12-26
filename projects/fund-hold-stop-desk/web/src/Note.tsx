import { useMemo, useRef, useState } from "react";
import type { Decision } from "./engine";
import { ceoNote } from "./explain";
import type { Data } from "./types";

export function Note({ data, c }: { data: Data; c: Decision }) {
  const text = useMemo(() => ceoNote(data, c), [data, c]);
  const box = useRef<HTMLTextAreaElement>(null);
  const [said, setSaid] = useState("");
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(box.current!.value);
      setSaid("Copied.");
    } catch {
      box.current!.select();
      setSaid("This browser does not let a page copy. The text is selected: copy it yourself.");
    }
  };
  return (
    <section>
      <h2>Note to the CEO</h2>
      <p>Written by fixed rules from the plan as it stands now. No AI model is used. You can edit it before you copy it. An edit is lost when you leave this page.</p>
      <textarea key={text} ref={box} className="note" defaultValue={text} aria-label="Note to the CEO" rows={Math.min(48, text.split("\n").length + 8)} />
      <div className="buttons"><button onClick={copy}>Copy the note</button><span role="status">{said}</span></div>
    </section>
  );
}
