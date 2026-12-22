import { useState } from "react";

const ANSWERS = [
  { label: "All 6 ship today", correct: false },
  { label: "2 ship today, 4 arrive Thursday", correct: true },
  { label: "None until Thursday", correct: false },
];

export function Prototype({ onDone }: { onDone: (s: { correct: boolean; seconds: number }) => void }) {
  const [started, setStarted] = useState<number | null>(null);
  const [checked, setChecked] = useState(false);
  const [last, setLast] = useState("");

  const finish = (correct: boolean) => {
    const seconds = Math.max(1, Math.round((Date.now() - started!) / 1000));
    onDone({ correct, seconds });
    setLast(`Recorded: ${correct ? "right" : "wrong"} answer in ${seconds}s.`);
    setStarted(null);
    setChecked(false);
  };

  if (started === null) {
    return (
      <div className="proto">
        <p><b>Test task:</b> a shop phones and wants 6 hydraulic seal kits today. Tell them what you can do.</p>
        <button onClick={() => { setStarted(Date.now()); setLast(""); }}>Start test session</button>
        {last && <p role="status">{last}</p>}
      </div>
    );
  }
  return (
    <div className="proto">
      <p className="level">Prototype, order entry screen</p>
      <p>Hydraulic seal kit · quantity <b>6</b> <button onClick={() => setChecked(true)}>Check stock</button></p>
      {checked && <p className="stock">On shelf 5 · already promised to other orders 3 · <b>free to sell 2</b> · next delivery Thursday</p>}
      <p>What do you tell the caller?</p>
      {ANSWERS.map((a) => <button key={a.label} onClick={() => finish(a.correct)}>{a.label}</button>)}
    </div>
  );
}
