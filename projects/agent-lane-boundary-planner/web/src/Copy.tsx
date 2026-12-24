import { useState } from "react";

export function CopyBlock({ text, name }: { text: string; name: string }) {
  const [state, setState] = useState("");
  const copy = () => (navigator.clipboard?.writeText(text) ?? Promise.reject()).then(() => setState("Copied"), () => setState("Copying is blocked here. Select the text instead."));
  return (
    <>
      <button className="quiet" onClick={() => void copy()}>Copy {name}</button> <span role="status">{state}</span>
      <pre tabIndex={0} aria-label={name}>{text}</pre>
    </>
  );
}
