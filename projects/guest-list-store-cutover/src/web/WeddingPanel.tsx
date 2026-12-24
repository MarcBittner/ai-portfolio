import { useState } from "react";
import { FIXES, TRIGGER_BIT } from "../shared/fixes.ts";
import { explain, names, shortDate } from "../shared/explain.ts";
import type { Advice } from "../shared/planner.ts";
import { causes, daysBetween, fixesNeeded, isClean, outcome, silentOldPhones, writesDirect } from "../shared/rules.ts";
import type { Evidence, Party, Settings, SplitParty, TapeEntry, WeddingEvidence } from "../shared/types.ts";
import { Dialog } from "./Dialog.tsx";

type Choices = Record<string, "phone" | "website">;
interface Props {
  wedding: WeddingEvidence; evidence: Evidence; advice: Advice; settings: Settings; busy: boolean; notice: string | null;
  onClose: () => void; onSettle: (action: "carry" | "back", choices: Choices) => void;
}

const say = (p: Party | null): string =>
  !p ? "not on the list" : p.rsvp === "yes" ? `coming, ${p.seats} ${p.seats === 1 ? "seat" : "seats"}` : p.rsvp === "no" ? "not coming" : "no answer yet";
const detail = (p: Party | null, other: Party | null): string =>
  p && other && say(p) === say(other) ? `${say(p)}, ${p.name}, ${p.meal || "no meal"}` : say(p);

const daysAgo = (n: number): string => (n <= 0 ? "today" : n === 1 ? "yesterday" : `${n} days ago`);

function remark(e: TapeEntry, tape: TapeEntry[]): string {
  if (e.direct) return "Never queued";
  const earlier = tape.filter((x) => x.party === e.party && x.arrival < e.arrival);
  if (earlier.some((x) => x.id === e.id)) return "Delivered again";
  const newer = earlier.find((x) => x.updateTime > e.updateTime);
  return newer ? `Late: older than number ${newer.arrival}` : "";
}

export function WeddingPanel({ wedding: w, evidence, advice, settings, busy, notice, onClose, onSettle }: Props) {
  const [mask, setMask] = useState(evidence.shipped);
  const result = outcome(w, mask);
  const clean = isClean(w, mask);
  const partyName = (id: string): string => {
    const e = w.tape.find((x) => x.party === id);
    return (e?.after ?? e?.before)?.name || id;
  };
  const silent = silentOldPhones(w, evidence.asOf, settings);
  const needed = fixesNeeded(w, evidence.asOf, evidence.shipped, settings);

  return (
    <Dialog title={w.couple} onClose={onClose}>
      <p>{shortDate(w.date)} · {w.partyCount} parties · {w.headcount} guests coming. <b>{explain(w, evidence, advice, settings).text}</b></p>
      {notice && <p className="notice bad" role="alert">{notice}</p>}

      {w.store === "postgres" ? <Settle wedding={w} trigger={!!(evidence.shipped & TRIGGER_BIT)} asOf={evidence.asOf} busy={busy} onSettle={onSettle} /> : <>
        {causes(w, evidence.shipped).length > 0 && <><h3>What went wrong</h3><ul>{causes(w, evidence.shipped).map((c) => <li key={c}>{c}</li>)}</ul></>}

        <h3>Try the fixes on this wedding</h3>
        <p className="small">Tick a fix to see the queue replayed with it. Nothing goes live here.{needed?.length ? ` The smallest set that works: ${names(needed)}.` : ""}</p>
        <div className="tries">{FIXES.map((f) => (
          <label key={f.id} className="check"><input type="checkbox" checked={!!(mask & f.bit)} disabled={!!(evidence.shipped & f.bit)}
            onChange={() => setMask(mask ^ f.bit)} />{f.name}{!!(evidence.shipped & f.bit) && " (live)"}</label>
        ))}</div>
        <div className={`result ${clean ? "good" : "bad"}`} role="status">
          <div><span className="small">Firebase</span><b>{w.headcount}</b></div>
          <div><span className="small">Postgres</span><b>{result.headcount}</b></div>
          <p>{clean ? "Every party and the headcount match." : `${result.differences.length ? `${result.differences.length} ${result.differences.length === 1 ? "party differs" : "parties differ"}` : "Every party matches"}, ${result.headcount === w.headcount ? "but the headcount is the same, so a check of the total would miss it" : `${result.differences.length ? "and" : "but"} the headcount is off by ${Math.abs(result.headcount - w.headcount)}`}.`}</p>
        </div>
        {result.differences.length > 0 && <div className="scroll"><table>
          <thead><tr><th>Party</th><th>Firebase says</th><th>Postgres says</th></tr></thead>
          <tbody>{result.differences.map((d) => <tr key={d.party}><th scope="row">{(d.firebase ?? d.postgres)!.name}</th><td>{detail(d.firebase, d.postgres)}</td><td className="off">{detail(d.postgres, d.firebase)}</td></tr>)}</tbody>
        </table></div>}

        <h3>How the changes arrived</h3>
        {w.tape.length === 0 ? <p className="small">Every change arrived once and in order.</p> : <div className="scroll"><table>
          <thead><tr><th>Arrived</th><th>Written</th><th>Party</th><th>Change</th><th>Note</th></tr></thead>
          <tbody>{w.tape.map((e) => {
            const note = remark(e, w.tape);
            return <tr key={e.arrival} className={note ? "noted" : ""}><td className="num">{e.direct ? "" : e.arrival}</td>
              <td className="nowrap">{e.updateTime.startsWith("9999") ? "unknown" : `${e.updateTime.slice(5, 10)} ${e.updateTime.slice(11, 19)}`}</td>
              <td>{partyName(e.party)}</td><td>{e.op === "delete" ? "deleted" : say(e.after)}</td><td>{note}</td></tr>;
          })}</tbody>
        </table></div>}
        <h3>Phones</h3>
        {w.phones.length === 0 && <p className="small">None known.</p>}
        <ul>{w.phones.map((p, i) => <li key={i}>{p.owner}, app {p.app}, last seen {daysAgo(daysBetween(p.lastSeen, evidence.asOf))}{writesDirect(p) && ". Writes straight to Firebase"}</li>)}</ul>
        {silent.length > 0 && <p className="small"><b>Risk that stays:</b> an old phone was silent for longer than {settings.phoneWindow} days. If it comes back after the move, its answers go to Firebase only.</p>}
      </>}
    </Dialog>
  );
}

function Settle({ wedding: w, trigger, asOf, busy, onSettle }: { wedding: WeddingEvidence; trigger: boolean; asOf: string; busy: boolean; onSettle: Props["onSettle"] }) {
  const [choices, setChoices] = useState<Choices>({});
  const conflicts = w.split.filter((s) => s.conflict);
  const missing = conflicts.filter((s) => !choices[s.party]).length;
  const active = w.phones.some((p) => writesDirect(p) && daysBetween(p.lastSeen, asOf) === 0);
  const back = active && !trigger;
  const label = (s: SplitParty): string => (s.website ?? s.phone ?? s.base)!.name;
  const buttons = [
    <button key="carry" className={back ? "" : "primary"} disabled={busy || missing > 0} onClick={() => onSettle("carry", choices)}>Carry over and stay on Postgres</button>,
    <button key="back" className={back ? "primary" : ""} disabled={busy || missing > 0} onClick={() => onSettle("back", choices)}>Send back to Firebase</button>,
  ];
  if (!w.split.length) return <>
    <p>Both stores hold the same list. Sending it back is safe: nothing would be lost.</p>
    <div className="row">{buttons[1]}</div>
  </>;
  return <>
    <h3>Two answers since the move</h3>
    <div className="scroll"><table>
      <thead><tr><th>Party</th><th>At the move</th><th>Old phone, Firebase</th><th>Website, Postgres</th></tr></thead>
      <tbody>{w.split.map((s) => <tr key={s.party}>
        <th scope="row">{label(s)}</th><td>{say(s.base)}</td><td>{say(s.phone)}</td><td>{say(s.website)}</td>
      </tr>)}</tbody>
    </table></div>
    {conflicts.length > 0 ? <p><b>Both sides changed the same party.</b> No rule can know which answer the guest meant. Ask the couple, then choose. The other answer is dropped.</p>
      : <p>Only one side changed, so that change counts.</p>}
    {conflicts.map((s) => <fieldset key={s.party}>
      <legend>Which answer counts for the {label(s)}?</legend>
      {(["phone", "website"] as const).map((side) => (
        <label key={side} className="check"><input type="radio" name={s.party} checked={choices[s.party] === side} onChange={() => setChoices({ ...choices, [s.party]: side })} />
          {side === "phone" ? "Old phone" : "Website"}: {say(s[side])}</label>
      ))}
    </fieldset>)}
    <p>{back
      ? "Advice: send it back. The old phone is active again and will keep writing to Firebase, and direct writes are not caught yet."
      : "Advice: carry it over. Direct writes are caught now, so the next answer from this phone will arrive."}{missing > 0 && " Choose an answer above first."}</p>
    <div className="row">{back ? [...buttons].reverse() : buttons}</div>
  </>;
}
