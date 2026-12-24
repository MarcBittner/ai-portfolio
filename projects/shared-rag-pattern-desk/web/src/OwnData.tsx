import { useEffect, useRef, useState } from "react";
import { getSample, type ApiError, type Tables } from "./api";

const TABS: [string, string, string][] = [
  ["teams", "Teams", "One line per team: its own value for each part, the hours a move would take, and its working hours a week. rights: on, off. versions: current, all. passage: paragraph, whole. words: none, merged, own. floor: 20, 35, 50."],
  ["documents", "Pages", "The pages each team's assistant answers from. status is current or replaced. readers is all, or roles parted by a slash. // starts a new paragraph."],
  ["questions", "Test questions", "expect is the page that holds the answer, or none when the assistant should say it does not know. answer_contains is a phrase the passage must hold."],
  ["words", "Word lists", "word is the one word people say, means is what the page says."],
  ["changes", "Fixes last quarter", "week is 1 to 12. part is rights, versions, passage, words or floor. Write the same fault the same way in each team, so it counts as one."],
  ["work", "Engineers' week", "What each engineer already does, in hours a week, and whether a customer waits for a date."],
];

export function OwnData({ tables, apply }: { tables: Tables | null; apply: (t: Tables) => Promise<ApiError | null> }) {
  const [draft, setDraft] = useState<Tables | null>(tables);
  const [tab, setTab] = useState("questions");
  const [fault, setFault] = useState<{ message: string; table?: string; line?: number } | null>(null);
  const [busy, setBusy] = useState(false);
  const file = useRef<HTMLInputElement>(null);
  const area = useRef<HTMLTextAreaElement>(null);
  const load = () => getSample().then((s) => { setDraft(s); setFault(null); }, (e) => setFault(e));
  useEffect(() => { if (!tables) void load(); }, []); // eslint-disable-line

  const use = async () => {
    if (!draft || busy) return;
    setBusy(true);
    const e = await apply(draft);
    setBusy(false);
    setFault(e);
    if (e?.table) {
      setTab(e.table);
      requestAnimationFrame(() => {
        const lines = draft[e.table!]?.split("\n") ?? [];
        const from = lines.slice(0, (e.line ?? 1) - 1).join("\n").length + (e.line! > 1 ? 1 : 0);
        area.current?.focus();
        area.current?.setSelectionRange(from, from + (lines[(e.line ?? 1) - 1]?.length ?? 0));
      });
    }
  };
  const read = async (f: File | undefined) => {
    if (!f || !draft) return;
    if (f.size > 300_000) { setFault({ message: "This file is larger than 300 KB." }); return; }
    setDraft({ ...draft, [tab]: await f.text() }); setFault(null);
  };
  const about = TABS.find((t) => t[0] === tab)!;
  return (
    <section id="own-data">
      <h2>Your own teams</h2>
      <p className="hint">Six small tables in CSV. They start with the sample: change a line, or replace a table with your own.
        Do not paste real customer data.</p>
      <div className="row">{TABS.map(([id, name]) => <button key={id} aria-pressed={id === tab} onClick={() => setTab(id)}>{name}</button>)}</div>
      <p>{about[2]}</p>
      <textarea ref={area} aria-label={about[1]} spellCheck={false} rows={14} value={draft?.[tab] ?? ""} disabled={!draft}
        onChange={(e) => setDraft({ ...draft, [tab]: e.target.value })} />
      {fault && <p className="error" role="alert">{fault.table && `${TABS.find((t) => t[0] === fault.table)?.[1] ?? fault.table}, line ${fault.line}: `}{fault.message}</p>}
      <div className="row">
        <button className="main" disabled={!draft || busy} onClick={() => void use()}>{busy ? "Testing…" : "Test with these tables"}</button>
        <button onClick={() => file.current?.click()} disabled={!draft}>Read this table from a file</button>
        <button onClick={() => void load()}>Put the sample back in the tables</button>
        <input ref={file} type="file" accept=".csv,text/csv,text/plain" hidden onChange={(e) => { void read(e.target.files?.[0]); e.target.value = ""; }} />
      </div>
    </section>
  );
}
