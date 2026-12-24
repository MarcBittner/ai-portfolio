import { useEffect, useRef, useState } from "react";
import { day, isoDay } from "./domain/dates";
import type { Problem } from "./domain/files";
import { FILE_KINDS, check } from "./domain/load";
import type { FileKind } from "./domain/sample";
import type { State } from "./store";
import { download } from "./ui";

export const FILE_NAMES: Record<FileKind, string> = {
  warehouse: "Warehouse report", register: "Our device register", activity: "Terminal activity",
  waves: "Migration waves", standards: "Model standards", inbound: "Inbound orders",
};
const HELP: Record<FileKind, string> = {
  warehouse: "serial, model, status (ready, allocated, shipped, returned, repair, scrapped), firmware, key_profile, bin, moved_on, certificate",
  register: "serial, model, state (stock, live, returning, lost, stolen, compromised, retired), merchant, since",
  activity: "serial, merchant, last_sale, tamper",
  waves: "wave, business_unit, needs (C20:60 P60:40), merchants, confirmed, certified_week, promised_week, closed_weeks (4-6), delay_cost, miss_cost",
  standards: "model, min_firmware, key_profile, swaps_per_week, resupply_weeks, unit_cost",
  inbound: "order, model, units, week",
};
const MAX_BYTES = 8_000_000;

export function FilesDialog({ state, open, onClose, onUse }: { state: State; open: boolean; onClose: () => void; onUse: (p: Partial<State>) => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  const [kind, setKind] = useState<FileKind>("warehouse");
  const [text, setText] = useState(state.files.warehouse);
  const [date, setDate] = useState(isoDay(state.today));
  const [message, setMessage] = useState<{ ok: boolean; text: string; problems: Problem[] } | null>(null);
  useEffect(() => {
    if (open && !ref.current?.open) { ref.current?.showModal(); setText(state.files[kind]); setDate(isoDay(state.today)); setMessage(null); }
    if (!open) ref.current?.close();
    // Only opening the dialog loads the current text; later edits must not be overwritten.
  }, [open]);
  const choose = (k: FileKind) => { setKind(k); setText(state.files[k]); setMessage(null); };
  const use = () => {
    const today = day(date);
    if (today === null) return setMessage({ ok: false, text: "The report date cannot be read. Nothing was changed.", problems: [] });
    const r = check(kind, text);
    const none = !r.error && r.problems.length > 0 && (Array.isArray(r.data) ? r.data.length === 0 : kind === "standards" && Object.keys(r.data as object).length === 0);
    if (r.error || none) return setMessage({ ok: false, text: `${r.error ?? "No row could be read."} Nothing was changed.`, problems: r.problems });
    const changed = text !== state.files[kind];
    onUse({
      today, files: { ...state.files, [kind]: text },
      mine: changed && !state.mine.includes(kind) ? [...state.mine, kind] : state.mine,
      // A new report replaces the bin counts made on the old one.
      ...(kind === "warehouse" && changed ? { decisions: { ...state.decisions, counts: {} } } : {}),
    });
    setMessage({ ok: true, text: `${FILE_NAMES[kind]} is in use.${r.problems.length ? ` ${r.problems.length} rows need a look:` : ""}`, problems: r.problems });
  };
  const upload = async (f: File | undefined) => {
    if (!f) return;
    if (f.size > MAX_BYTES) return setMessage({ ok: false, text: "The file is larger than 8 MB. Nothing was changed.", problems: [] });
    setText(await f.text());
    setMessage({ ok: true, text: `${f.name} is in the box. Press Use this file.`, problems: [] });
  };
  return (
    <dialog ref={ref} onClose={onClose} aria-labelledby="files-title">
      <div className="row"><h2 id="files-title">Your files</h2><button onClick={onClose}>Close</button></div>
      <p>Paste, upload or edit a CSV. It is read in this browser tab and is never sent anywhere.</p>
      <div className="filters">
        <label className="field"><span>File</span>
          <select value={kind} onChange={(e) => choose(e.target.value as FileKind)}>
            {FILE_KINDS.map((k) => <option key={k} value={k}>{FILE_NAMES[k]}{state.mine.includes(k) ? " (yours)" : ""}</option>)}
          </select></label>
        <label className="field"><span>Report date, Monday of week 1</span><input type="date" value={date} onChange={(e) => setDate(e.target.value)} /></label>
        <label className="field"><span>Upload</span><input type="file" accept=".csv,.tsv,.txt" key={kind} onChange={(e) => void upload(e.target.files?.[0])} /></label>
      </div>
      <p className="quiet">Columns: {HELP[kind]}</p>
      <textarea value={text} spellCheck={false} aria-label={FILE_NAMES[kind]} onChange={(e) => { setText(e.target.value); setMessage(null); }} />
      <div className="row start">
        <button className="main" onClick={use}>Use this file</button>
        <button onClick={() => download(`${kind}.csv`, state.files[kind])}>Download the current file</button>
      </div>
      {message && (
        <div role="status" className={message.ok ? "good" : "bad"}>
          <p>{message.text}</p>
          {message.problems.length > 0 && <ul>{message.problems.slice(0, 8).map((p) => <li key={p.line}>Line {p.line}: {p.text}</li>)}{message.problems.length > 8 && <li>and {message.problems.length - 8} more</li>}</ul>}
        </div>
      )}
    </dialog>
  );
}
