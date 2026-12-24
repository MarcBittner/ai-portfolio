import { useMemo, useState } from "react";
import { count } from "./App";
import { parseCsv } from "./core/csv";
import { buildEstate, detect, ImportError, type Estate, type FileKind } from "./core/estate";
import type { NightOption, nightOptions } from "./core/night";
import { addressProblems, batchScript, mondayDate, mondayFile, movesFile, rightsScript, weekendDate, whatStops, type Target } from "./core/pack";
import { explain } from "./core/planner";
import { EXTRA_WEEKEND_COST, HOLD_COST, ITEM_LIMIT_MB, UNLICENSED_SHARED_GB, type Config, type Review, type Waves } from "./core/rules";
import type { SizeRow } from "./jobs";
import { SAMPLE } from "./sample";
import { day } from "./WaveMap";

function save(name: string, text: string) {
  const url = URL.createObjectURL(new Blob(["\uFEFF", text], { type: "text/plain;charset=utf-8" }));
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
const namer = (estate: Estate) => {
  const m = new Map(estate.mailboxes.map((x) => [x.address, x.name]));
  return (a: string) => m.get(a) ?? a;
};

export function Stops({ estate, cfg, waves, review, firstFriday, canKeep, busy, onKeep, onDrop }: {
  estate: Estate; cfg: Config; waves: Waves; review: Review; firstFriday: string; canKeep: boolean; busy: boolean; onKeep: (p: [string, string]) => void; onDrop: (i: number) => void;
}) {
  const [all, setAll] = useState(false);
  const name = useMemo(() => namer(estate), [estate]);
  const shown = all ? review.splits.slice(0, 300) : review.splits.slice(0, 10);
  const why = useMemo(() => (canKeep ? shown.map((s) => explain(estate, cfg, waves, s)) : []), [estate, cfg, waves, review, canKeep, all]);
  return (
    <>
      {cfg.together.length > 0 && (
        <p>Kept together: {cfg.together.map(([a, b], i) => <button key={a + b} className="chip" disabled={busy} title="Stop keeping these together" onClick={() => onDrop(i)}>{name(a)} with {name(b)} <span aria-label="remove">×</span></button>)}</p>
      )}
      {!review.splits.length ? <p>No access is cut in this plan.</p> : (
        <>
          <p>{canKeep ? "What the plan still cuts, most painful first. Press Keep together when a pair must not be split, and see what it costs." : "What this plan cuts, most painful first."}{!estate.hasUsage && " There is no usage file, so every right counts as used every day."}</p>
          <div className="scroll">
            <table className="stack">
              <thead><tr><th>Person</th><th>Mailbox</th><th>What they notice</th><th className="n">Days used in 90</th><th>From, until</th><th className="n">Access-days</th>{canKeep && <th>Why they are apart</th>}{canKeep && <th />}</tr></thead>
              <tbody>
                {shown.map((s, i) => (
                  <tr key={s.link.person + s.link.mailbox}>
                    <td data-l="Person">{name(s.link.person)}</td>
                    <td data-l="Mailbox"><span>{name(s.link.mailbox)}{s.link.via.length > 0 && <small>through {s.link.via.map((v) => v.split("@")[0]).join(", ")}</small>}</span></td>
                    <td data-l="Notices">{whatStops(s, cfg.path) || "Nothing: it keeps working"}</td>
                    <td className="n" data-l="Days used in 90">{s.link.days ?? "?"}</td>
                    <td className="nowrap" data-l="From, until">{day(mondayDate(firstFriday, s.from))}, {day(mondayDate(firstFriday, s.until))}</td>
                    <td className="n" data-l="Access-days">{s.cost.toFixed(1)}</td>
                    {canKeep && <td className="why" data-l="Why apart">{why[i]}</td>}
                    {canKeep && <td>{s.link.person in cfg.done || s.link.mailbox in cfg.done ? <small>one side has moved</small> : <button className="second" disabled={busy} onClick={() => onKeep([s.link.person, s.link.mailbox])}>Keep together</button>}</td>}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {review.splits.length > 10 && <button className="plain" onClick={() => setAll(!all)}>{all ? "Show the first 10" : review.splits.length > 300 ? `Show the first 300 of ${review.splits.length}` : `Show all ${review.splits.length}`}</button>}
        </>
      )}
    </>
  );
}

export function Night({ estate, cfg, waves, finished, blocked, result, busy, onAsk, onClear, onApply }: {
  estate: Estate; cfg: Config; waves: Waves; finished: boolean; blocked: boolean; result: ReturnType<typeof nightOptions> | null; busy: boolean; onAsk: (failed: string[]) => void; onClear: () => void; onApply: (o: NightOption) => void;
}) {
  const [failed, setFailed] = useState<string[]>([]);
  const name = useMemo(() => namer(estate), [estate]);
  if (finished) return <p>Everyone has moved. Press Reset sample data to start over.</p>;
  if (blocked) return <p>The rules above leave no plan that fits. Fix that first, then finish the weekend.</p>;
  const tonight = estate.mailboxes.filter((m) => waves[m.address] === cfg.next && !(m.address in cfg.done))
    .sort((a, b) => Number(b.largestItemMB > ITEM_LIMIT_MB) - Number(a.largestItemMB > ITEM_LIMIT_MB) || Number(a.kind === "User") - Number(b.kind === "User") || (a.name < b.name ? -1 : 1));
  const bad = failed.filter((f) => tonight.some((m) => m.address === f));
  const flip = (a: string) => { onClear(); setFailed((f) => (f.includes(a) ? f.filter((x) => x !== a) : [...f, a])); };
  const names = (list: string[]) => list.slice(0, 12).map(name).join(", ") + (list.length > 12 ? ` and ${list.length - 12} more` : "");
  return (
    <>
      <p>Weekend {cfg.next}, {count(tonight.length, "mailbox", "mailboxes")}. Tick every mailbox that did not finish. The desk then works out who else should stay behind with it, and plans the later weekends again for each choice.</p>
      <fieldset className="ticks">
        <legend>Did not finish</legend>
        {tonight.map((m) => (
          <label key={m.address} className={m.kind === "User" ? "" : "sharedbox"}>
            <input type="checkbox" checked={bad.includes(m.address)} disabled={busy} onChange={() => flip(m.address)} /> {m.name}
            {m.largestItemMB > ITEM_LIMIT_MB && <small className="bad">has a {m.largestItemMB} MB item, the limit is {ITEM_LIMIT_MB}</small>}
          </label>
        ))}
      </fieldset>
      {!result && <button className="main" disabled={busy} onClick={() => onAsk(bad)}>{bad.length ? "Work out who to hold back" : `Everything moved, finish weekend ${cfg.next}`}</button>}
      {result && (
        <div className="options">
          {result.options.map((o) => (
            <article key={o.id} className={o.id === result.best ? "best" : ""}>
              <h3>{bad.length ? o.label : "Everything moved"}{bad.length > 0 && o.id === result.best && <span>costs least</span>}</h3>
              {o.waves ? (
                <>
                  <p className="big">{o.total.toFixed(1)} <small>access-days over the whole move</small></p>
                  <ul>
                    <li>{o.held.length ? <>Held back: {names(o.held)}.</> : "Nothing is held back."}</li>
                    {bad.length > 0 && <li>{o.newlyLost.length ? <>Breaks on Monday, on top of the plan: {names([...new Set(o.newlyLost.map((l) => l.person))])}.</> : "Nothing breaks on Monday that was not already planned."}</li>}
                    {o.heldPeople > 0 && <li>{count(o.heldPeople, "person", "people")} to tell tonight that the move is off.</li>}
                    <li>The move ends on weekend {o.cfg.weekends}{o.cfg.weekends > cfg.weekends ? `, ${count(o.cfg.weekends - cfg.weekends, "weekend")} later` : ", as booked"}.</li>
                  </ul>
                  <button className={o.id === result.best ? "main" : "second"} onClick={() => onApply(o)}>{!bad.length ? `Finish weekend ${cfg.next}` : o.id === "only" ? "Hold only these" : o.id === "group" ? "Hold this group" : "Call it off"}</button>
                </>
              ) : <p className="bad">No plan is left after this: {o.problem}</p>}
            </article>
          ))}
          {bad.length > 0 && <p className="fine">Each total adds {HOLD_COST} access-day for every person told at the last minute and {EXTRA_WEEKEND_COST} for every extra weekend.</p>}
        </div>
      )}
    </>
  );
}

export function Files({ estate, cfg, waves, target, onDomain }: { estate: Estate; cfg: Config; waves: Waves; target: Target; onDomain: (d: string) => void }) {
  const last = Math.max(cfg.weekends, ...Object.values(waves));
  const [picked, setWeekend] = useState(Math.min(cfg.next, last));
  const weekend = Math.min(picked, last);
  const [open, setOpen] = useState(0);
  const okDomain = /^[a-z0-9-]+(\.[a-z0-9-]+)+$/i.test(target.domain);
  const files = useMemo(() => {
    if (!okDomain) return [];
    const base = `weekend-${weekend}`;
    return [
      { name: `${base}-moves.csv`, what: cfg.path === "hybrid" ? "Mailboxes for the migration batch" : "Old and new address for the migration tool", text: movesFile(estate, cfg, waves, weekend, target) },
      ...(cfg.path === "hybrid" ? [{ name: `${base}-batch.ps1`, what: "Starts the batch and sets the switch-over time", text: batchScript(cfg, weekend, target) }] : []),
      { name: `${base}-rights.ps1`, what: cfg.path === "hybrid" ? "Adds Send As on the cloud side" : "Gives back the access whose two ends have both arrived", text: rightsScript(estate, cfg, waves, weekend, target) },
      ...(weekend < last ? [{ name: `${base}-monday-calls.csv`, what: "For the help desk: who may call, about what, until when", text: mondayFile(estate, cfg, waves, weekend, target) }] : []),
    ];
  }, [estate, cfg, waves, weekend, target.domain, target.firstFriday, okDomain, last]);
  const file = files[Math.min(open, files.length - 1)];
  const collisions = okDomain ? addressProblems(estate, cfg.path, target.domain) : [];
  const checks = estate.mailboxes.filter((m) => waves[m.address] === weekend).flatMap((m) => [
    ...(m.largestItemMB > ITEM_LIMIT_MB ? [`${m.name} holds a ${m.largestItemMB} MB item. Exchange Online takes at most ${ITEM_LIMIT_MB} MB, so export and remove it first.`] : []),
    ...(m.kind === "Shared" && m.sizeGB > UNLICENSED_SHARED_GB ? [`${m.name} is ${m.sizeGB} GB. A shared mailbox over ${UNLICENSED_SHARED_GB} GB needs a licence.`] : []),
  ]);
  return (
    <>
      <div className="fields">
        <label>Weekend<select value={weekend} onChange={(e) => setWeekend(Number(e.target.value))}>{Array.from({ length: last }, (_, i) => <option key={i} value={i + 1}>{i + 1}, {day(weekendDate(target.firstFriday, i + 1))}</option>)}</select></label>
        <label>Target routing domain<input value={target.domain} aria-invalid={!okDomain} onChange={(e) => onDomain(e.target.value.trim())} />{!okDomain && <span className="err">Like tenant.onmicrosoft.us</span>}</label>
      </div>
      {[...collisions, ...checks].map((c) => <p key={c} className="conflict">{c}</p>)}
      <div className="filetabs">{files.map((f, i) => <button key={f.name} aria-pressed={f === file} onClick={() => setOpen(i)}>{f.name}</button>)}</div>
      {file && (
        <>
          <p>{file.what}. <button className="second" onClick={() => save(file.name, file.text)}>Download {file.name}</button></p>
          <pre className="scroll" tabIndex={0}>{file.text}</pre>
        </>
      )}
    </>
  );
}

export function DeskSize({ cfg, regrouped, rows, busy, finished, firstFriday, onAsk, onUse }: { cfg: Config; regrouped: boolean; rows: SizeRow[]; busy: boolean; finished: boolean; firstFriday: string; onAsk: () => void; onUse: (r: SizeRow) => void }) {
  if (finished) return <p>There is no open plan to compare.</p>;
  return (
    <>
      <p>More hands on Monday mean larger weekends, so fewer teams are split. This regroups the rest of the move for each size.</p>
      {!rows.length && <button className="main" disabled={busy} onClick={onAsk}>Compare desk sizes</button>}
      {rows.length > 0 && (
        <div className="scroll">
          <table className="stack">
            <thead><tr><th className="n">People a weekend</th><th className="n">Weekends</th><th>Last Friday</th><th className="n">People locked out</th><th className="n">Access-days</th><th /></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.later}>
                  <td className="n" data-l="People a weekend">{r.later}</td>
                  {r.waves ? <><td className="n" data-l="Weekends">{r.weekends}</td><td data-l="Last Friday">{day(weekendDate(firstFriday, r.weekends))}</td><td className="n" data-l="People locked out">{r.people}</td><td className="n" data-l="Access-days">{r.cost.toFixed(1)}</td><td>{r.later === cfg.later && regrouped ? <small>shown now</small> : <button className="second" disabled={busy} onClick={() => onUse(r)}>Use this size</button>}</td></>
                    : <td colSpan={5}>No plan fits the rules at this size.</td>}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}

export function LeftOut({ estate }: { estate: Estate }) {
  return estate.dropped.length ? (
    <>
      <p>Rows of the permission export that do not decide who moves with whom.</p>
      <div className="scroll">
        <table>
          <thead><tr><th className="n">Rows</th><th>Why it is left out</th><th>For example</th></tr></thead>
          <tbody>{estate.dropped.map((d) => <tr key={d.reason}><td className="n">{d.count}</td><td>{d.reason}</td><td className="why">{d.examples.join(", ")}</td></tr>)}</tbody>
        </table>
      </div>
    </>
  ) : <p>Every row of the permission export was used.</p>;
}

const WHAT: Record<FileKind, string> = {
  mailboxes: "Mailbox list (needed): Address, Type, and if you have them DisplayName, Department, SizeGB, LargestItemMB, Wave",
  permissions: "Permissions (needed): Mailbox, Trustee, AccessRights, and if you have them IsInherited, Deny",
  members: "Group members: Group, Member",
  usage: "Usage: Mailbox, Delegate, DaysUsed (of the last 90). Without a row, calendar-only access counts as used daily",
};

export function OwnExport({ onLoad }: { onLoad: (e: Estate) => void }) {
  const [files, setFiles] = useState<Partial<Record<FileKind, { name: string; text: string }>>>({});
  const [problems, setProblems] = useState<string[]>([]);
  const [paste, setPaste] = useState("");
  const add = (list: { name: string; text: string }[]) => {
    const bad: string[] = [], next = { ...files };
    for (const f of list) {
      try {
        const kind = detect(parseCsv(f.text));
        if (kind) next[kind] = f;
        else bad.push(`${f.name}: the columns match none of the four files.`);
      } catch (e) {
        bad.push(`${f.name}: ${(e as Error).message}`);
      }
    }
    setFiles(next);
    setProblems(bad);
    return !bad.length;
  };
  const read = async (list: FileList | null) => {
    if (!list) return;
    const out: { name: string; text: string }[] = [];
    for (const f of [...list]) {
      if (f.size > 20_000_000) return setProblems([`${f.name} is larger than 20 MB.`]);
      const bytes = new Uint8Array(await f.arrayBuffer());
      // PowerShell 5 redirects write UTF-16.
      out.push({ name: f.name, text: new TextDecoder(bytes[0] === 0xff && bytes[1] === 0xfe ? "utf-16le" : "utf-8").decode(bytes) });
    }
    add(out);
  };
  const plan = () => {
    try {
      onLoad(buildEstate(Object.fromEntries(Object.entries(files).map(([k, f]) => [k, f!.text]))));
    } catch (e) {
      setProblems(e instanceof ImportError ? e.problems : [(e as Error).message]);
    }
  };
  return (
    <div className="own">
      <ol>
        <li>Run <a href="/collect-mailbox-rights.ps1" download>collect-mailbox-rights.ps1</a> against Exchange Online. It only reads, and writes four files. Or <button className="plain" onClick={() => Object.entries(SAMPLE).forEach(([k, t], i) => setTimeout(() => save(`${k}.csv`, t), i * 200))}>download the sample files</button> and edit them.</li>
        <li>
          <label>Choose the files <input type="file" multiple accept=".csv,.txt" onChange={(e) => { void read(e.target.files); e.target.value = ""; }} /></label>
          <label>or paste one at a time, with its header line<textarea rows={4} value={paste} onChange={(e) => setPaste(e.target.value)} placeholder={"Mailbox,Trustee,AccessRights\nsales@corp.example,ana@corp.example,FullAccess"} /></label>
          <button className="second" disabled={!paste.trim()} onClick={() => add([{ name: "Pasted text", text: paste }]) && setPaste("")}>Add pasted text</button>
        </li>
      </ol>
      <ul className="have">{(Object.keys(WHAT) as FileKind[]).map((k) => <li key={k} className={files[k] ? "yes" : ""}><b>{files[k] ? `Ready: ${files[k]!.name}` : "Not added"}</b> {WHAT[k]}</li>)}</ul>
      {problems.map((p) => <p key={p} className="conflict">{p}</p>)}
      <button className="main" disabled={!files.mailboxes || !files.permissions} onClick={plan}>Plan these mailboxes</button>
      <p className="fine">The files are read in this tab and never uploaded.</p>
    </div>
  );
}
