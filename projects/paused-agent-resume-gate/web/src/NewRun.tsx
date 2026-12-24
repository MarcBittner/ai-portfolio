import { useState } from "react";
import type { Act } from "./App";
import type { State } from "./types";
import { memberIds } from "./view";

export function NewRun({ state, busy, act, done }: { state: State; busy: boolean; act: Act; done: () => void }) {
  const [f, setF] = useState({ amenity: "Courts", first: "2026-05-01", last: "2026-05-06",
    ids: state.members.map((m) => m.id).join(", ") });
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  return <section>
    <h2>Start a run for another closure</h2>
    <p>The planner reads the records, applies the policy and stops for approval. Then resume it and pick a moment to kill the worker.</p>
    <form onSubmit={async (e) => {
      e.preventDefault();
      if (await act("/api/runs", { amenity: f.amenity, first_day: f.first, last_day: f.last, members: memberIds(f.ids) })) done();
    }}>
      <div className="row">
        <label>What was closed <select value={f.amenity} onChange={set("amenity")}>
          {["Pool", "Courts", "Gym floor"].map((a) => <option key={a}>{a}</option>)}</select></label>
        <label>First closed day <input type="date" required value={f.first} onChange={set("first")} /></label>
        <label>Last closed day <input type="date" required value={f.last} onChange={set("last")} /></label>
      </div>
      <label htmlFor="ids">Member numbers</label>
      <textarea id="ids" rows={3} value={f.ids} onChange={set("ids")} />
      <p>Add HS-2207, a member of another business on the same platform. It reads the same as a number that does not exist.</p>
      <button className="main" disabled={busy}>Plan the run</button>
    </form>
  </section>;
}
