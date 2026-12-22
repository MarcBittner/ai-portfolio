import { useState } from "react";
import type { View } from "../src/desk";
import { call } from "./api";

interface Score {
  points: number;
  current: number;
  proposed: number;
}

export function Preview({ changeId, items, touches }: { changeId: string; items: View["items"]; touches: string }) {
  const item = items.find((i) => i.kind === touches)!;
  const [picked, setPicked] = useState<number[]>([]);
  const [text, setText] = useState("");
  const [score, setScore] = useState<Score>();

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const answer = item.kind === "numeric" ? text : picked;
    call<Score>(`/api/changes/${changeId}/preview`, { itemId: item.id, answer }).then(setScore);
  };

  return (
    <section>
      <h2>Answer it as a student</h2>
      <form onSubmit={submit}>
        <fieldset>
          <legend>{item.prompt}</legend>
          {item.kind === "multi" ? (
            item.choices.map((choice, i) => (
              <label key={choice}>
                <input
                  type="checkbox"
                  checked={picked.includes(i)}
                  onChange={(e) => (setScore(undefined), setPicked(e.target.checked ? [...picked, i] : picked.filter((p) => p !== i)))}
                />
                {choice}
              </label>
            ))
          ) : (
            <input aria-label="Your answer" value={text} maxLength={40} onChange={(e) => (setScore(undefined), setText(e.target.value))} />
          )}
        </fieldset>
        <button type="submit">Score both ways</button>
        <output aria-live="polite">
          {score && (
            <>
              Today: <b>{score.current}</b> of {score.points}. With the change: <b>{score.proposed}</b> of {score.points}.
            </>
          )}
        </output>
      </form>
    </section>
  );
}
