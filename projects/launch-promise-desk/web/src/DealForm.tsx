import { useState } from "react";
import { CHANNELS } from "./board";
import { isDate } from "./calendar";
import { DateBox, Field, Num } from "./fields";
import type { Board, Channel, Deal } from "./types";
import { itemName } from "./view";

export function DealForm({ board, start, save, onSave, onCancel }: { board: Board; start: Deal; save: string; onSave: (d: Deal) => void; onCancel?: () => void }) {
  const [d, setD] = useState(start);
  const [error, setError] = useState("");
  const set = (part: Partial<Deal>) => setD((old) => ({ ...old, ...part }));
  const systems = board.capabilities.filter((c) => c.kind === "system");

  const item = (key: string, on: boolean, toggle: () => void) => {
    const follow = d.canFollow.find((f) => f.item === key);
    const name = itemName(board, key);
    return (
      <li key={key}>
        <label className="check"><input type="checkbox" checked={on} onChange={toggle} /> {name}</label>
        {on && <label className="check quiet"><input type="checkbox" checked={!!follow} aria-label={`${name} could follow later`}
          onChange={() => set({ canFollow: follow ? d.canFollow.filter((f) => f.item !== key) : [...d.canFollow, { item: key, price: 0 }] })} /> could follow later</label>}
        {on && follow && <span className="check quiet">for a discount of $<Num label={`Discount for moving ${name}`} value={follow.price} max={1e8}
          onChange={(price) => set({ canFollow: d.canFollow.map((f) => (f.item === key ? { ...f, price } : f)) })} /></span>}
      </li>
    );
  };
  const flip = <T extends string>(xs: T[], x: T) => (xs.includes(x) ? xs.filter((y) => y !== x) : [...xs, x]);

  const submit = () => {
    const name = d.name.trim();
    const problem = !name ? "Give the customer a name." : name.length > 80 ? "The name is too long."
      : board.deals.some((x) => x.id !== d.id && x.name.toLowerCase() === name.toLowerCase()) ? "This customer is already on the board."
      : !d.languages.length ? "Choose at least one language." : !d.channels.length ? "Choose at least one channel."
      : !isDate(d.askedDate) ? "Enter the date they asked for." : "";
    setError(problem);
    if (!problem) onSave({ ...d, name });
  };

  return (
    <form className="deal-form" onSubmit={(e) => { e.preventDefault(); submit(); }}>
      <div className="fields">
        <Field label="Customer"><input value={d.name} maxLength={80} onChange={(e) => set({ name: e.target.value })} /></Field>
        <Field label="Country"><select value={d.market} onChange={(e) => set({ market: e.target.value })}>{board.markets.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}</select></Field>
        <Field label="Stage"><select value={d.stage} onChange={(e) => set({ stage: e.target.value as Deal["stage"] })}><option value="open">Open deal</option><option value="signed">Signed</option></select></Field>
        <Field label="Asked to go live"><DateBox label="Asked to go live" value={d.askedDate || null} onChange={(s) => s && set({ askedDate: s })} /></Field>
        {d.stage === "signed"
          ? <Field label="Penalty per week late, $"><Num label="Penalty per week late" value={d.penaltyPerWeek} max={1e7} onChange={(penaltyPerWeek) => set({ penaltyPerWeek })} /></Field>
          : <>
            <Field label="Yearly value, $"><Num label="Yearly value" value={d.value} max={1e9} onChange={(value) => set({ value })} /></Field>
            <Field label="Chance to win, %"><Num label="Chance to win" value={d.chance} max={100} onChange={(chance) => set({ chance })} /></Field>
            <Field label="Weeks late they accept"><Num label="Weeks late they accept" value={d.toleranceWeeks} max={52} onChange={(toleranceWeeks) => set({ toleranceWeeks })} /></Field>
          </>}
        <Field label="Hosting"><select value={d.hosting} onChange={(e) => set({ hosting: e.target.value as Deal["hosting"] })}>
          <option value="rule">Follow the country's rule</option><option value="customer-site">Customer's own servers</option></select></Field>
      </div>
      <div className="picks">
        <fieldset><legend>Languages</legend><ul>{board.languages.map((l) => item(`language:${l.id}`, d.languages.includes(l.id), () => set({ languages: flip(d.languages, l.id) })))}</ul></fieldset>
        <fieldset><legend>Channels</legend><ul>{CHANNELS.map((c) => item(`channel:${c}`, d.channels.includes(c), () => set({ channels: flip<Channel>(d.channels, c) })))}</ul></fieldset>
        <fieldset><legend>Systems to connect</legend><ul>{systems.map((c) => c.id.slice(4)).map((s) => item(`system:${s}`, d.systems.includes(s), () => set({ systems: flip(d.systems, s) })))}</ul></fieldset>
        <fieldset><legend>Already done</legend><ul>{(["scoping", "security"] as const).map((s) => (
          <li key={s}><label className="check"><input type="checkbox" checked={d.doneSteps.includes(s)} onChange={() => set({ doneSteps: flip(d.doneSteps, s) })} /> {s === "scoping" ? "Scoping" : "Security review"}</label></li>))}</ul></fieldset>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="row"><button className="primary">{save}</button>{onCancel && <button type="button" onClick={onCancel}>Cancel</button>}</div>
    </form>
  );
}
