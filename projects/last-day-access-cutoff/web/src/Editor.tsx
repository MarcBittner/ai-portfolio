import { useEffect, useRef, useState } from "react";
import { problems } from "./engine/csv";
import type { Way } from "./engine/types";

interface Props { way: Way; ways: Way[]; onSave: (w: Way) => void; onRemove: () => void; onClose: () => void }

export function Editor({ way, ways, onSave, onRemove, onClose }: Props) {
  const [w, setW] = useState(way);
  const form = useRef<HTMLFormElement>(null);
  useEffect(() => form.current?.scrollIntoView({ block: "center" }), []);
  const [error, setError] = useState("");
  const set = (p: Partial<Way>) => setW({ ...w, ...p });
  const number = (v: string, min: number, max: number) => (v === "" ? null : Math.min(max, Math.max(min, Math.round(+v) || min)));
  const check = (next: Way[]) => problems(next)[0]?.text ?? (next.length ? "" : "the list needs at least one row");

  const save = () => {
    const bad = check(ways.map((x) => (x.id === way.id ? w : x)));
    if (bad) setError(`Not saved: ${bad}.`);
    else onSave(w);
  };
  const remove = () => {
    const bad = check(ways.filter((x) => x.id !== way.id));
    if (bad) setError(`Not removed: ${bad}.`);
    else onRemove();
  };

  return (
    <form ref={form} className="editor" onSubmit={(e) => { e.preventDefault(); save(); }}>
      <h3>{way.name}</h3>
      {w.kind !== "identity" && (
        <label>Members reachable
          <input type="number" min="0" value={w.uncounted ? "" : w.records} onChange={(e) => set({ uncounted: e.target.value === "" && w.uncounted, records: number(e.target.value, 0, 10_000_000) ?? 0 })} />
        </label>
      )}
      {w.kind === "app" && (
        <>
          <label>Sign-in
            <select value={w.signIn ?? "password"} onChange={(e) => set({ signIn: e.target.value as Way["signIn"] })}>
              <option value="sso">Single sign-on only</option>
              <option value="password">Own password works</option>
            </select>
          </label>
          <label>User removal
            <select value={w.removal} onChange={(e) => set({ removal: e.target.value as Way["removal"], removalMinutes: w.removalMinutes || 40 })}>
              <option value="none">By hand</option>
              <option value="creates">Automatic, but only creates users</option>
              <option value="removes">Automatic, also removes users</option>
            </select>
          </label>
          {w.removal === "removes" && (
            <label>Removed within (min)
              <input type="number" min="0" value={w.removalMinutes} onChange={(e) => set({ removalMinutes: number(e.target.value, 0, 100_000) ?? 0 })} />
            </label>
          )}
          <label>Session limit (min, empty: none)
            <input type="number" min="0" value={w.sessionMinutes ?? ""} onChange={(e) => set({ sessionMinutes: number(e.target.value, 0, 1_000_000) })} />
          </label>
        </>
      )}
      {w.kind === "device" && (
        <label>Next online (min after leaving, empty: unknown)
          <input type="number" min="0" value={w.onlineIn ?? ""} onChange={(e) => set({ onlineIn: number(e.target.value, 0, 1_000_000) })} />
        </label>
      )}
      <label>Work to close it (min, empty: no step)
        <input type="number" min="1" max="600" value={w.handsOn ?? ""} onChange={(e) => set({ handsOn: number(e.target.value, 1, 600) })} />
      </label>
      <label className="tick">
        <input type="checkbox" checked={w.onChecklist} onChange={(e) => set({ onChecklist: e.target.checked })} /> On today's checklist
      </label>
      <div className="row">
        <button type="submit">Save</button>
        <button type="button" className="plain" onClick={remove}>Remove from list</button>
        <button type="button" className="plain" onClick={onClose}>Cancel</button>
      </div>
      {error && <p role="alert">{error}</p>}
    </form>
  );
}
