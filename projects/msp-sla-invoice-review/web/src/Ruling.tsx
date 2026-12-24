import { useState } from "react";
import type { Point } from "./types";

interface Props { point: Point; accept: (id: string, note: string) => void; withdraw: (id: string) => void; button: string; hint: string }

export default function Ruling({ point, accept, withdraw, button, hint }: Props) {
  const [note, setNote] = useState("");
  const [missing, setMissing] = useState(false);
  if (!point.can_accept) return null;
  if (point.accepted) {
    return (
      <p className="given">
        Accepted: {point.note} <button onClick={() => withdraw(point.id)}>Withdraw</button>
      </p>
    );
  }
  const submit = () => (note.trim() ? accept(point.id, note.trim()) : setMissing(true));
  return (
    <form className="ruling" onSubmit={(e) => { e.preventDefault(); submit(); }}>
      <label>
        <span>What the provider sent</span>
        <input value={note} maxLength={300} placeholder={hint} aria-invalid={missing}
          onChange={(e) => { setNote(e.target.value); setMissing(false); }} />
      </label>
      <button>{button}</button>
      {missing && <em role="alert">Write down what you were shown first.</em>}
    </form>
  );
}
