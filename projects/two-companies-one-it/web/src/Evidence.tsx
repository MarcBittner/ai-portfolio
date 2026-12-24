import { useState } from "react";
import type { Commit } from "./App";
import { call } from "./api";
import type { SignIns, Workspace } from "./types";
import { fmt, plural } from "./view";

type Props = { ws: Workspace; commit: Commit };

export function Evidence({ ws, commit }: Props) {
  const log = ws.sign_ins;
  const covered = log ? ws.systems.filter((s) => log.systems[s.id]).length : 0;
  return (
    <section>
      <h2>Use your own files</h2>
      <div className="files">
        <Reader
          title="Sign-in export" sample="Show the sample export" action="Read this export"
          about={log
            ? `${plural(log.rows, "sign-in")} read for ${fmt(log.read_for)}. ${covered} of ${plural(ws.systems.length, "tool")} covered.`
            : "None loaded. The plan uses the paid seats, and nothing can be switched off."}
          hint="Columns: system, person, clinic, signed_in_at. Only counts and the five latest sign-ins of each tool are kept."
          load={() => call<string>("/api/sample/sign-ins", { workspace: ws })}
          read={async (text) => {
            const out = await call<{ sign_ins: SignIns; problems: string[]; skipped: number }>("/api/sign-ins", { workspace: ws, text });
            await commit({ set: { sign_ins: out.sign_ins } });
            const skipped = out.skipped ? ` ${plural(out.skipped, "line")} skipped. ${out.problems.slice(0, 4).join(". ")}.` : "";
            return `${plural(out.sign_ins.rows, "sign-in")} read.${skipped}`;
          }} />
        <Reader
          title="Both tool lists" sample="Show the current list" action="Replace the list"
          about={`${plural(ws.systems.length, "tool")} in the plan.`}
          hint={`One CSV for both companies. Press "Show the current list" for the columns. The side is ${ws.name_a} or ${ws.name_b}. Loading a list clears the sign-in export.`}
          load={() => call<string>("/api/inventory/csv", { workspace: ws })}
          read={async (text) => {
            const next = await call<Workspace>("/api/inventory", { workspace: ws, text });
            return (await commit(next)) ? `${plural(next.systems.length, "tool")} read.` : "The list was read, but no plan can be made from it.";
          }} />
      </div>
    </section>
  );
}

type ReaderProps = {
  title: string; about: string; hint: string; sample: string; action: string;
  load: () => Promise<string>; read: (text: string) => Promise<string>;
};

function Reader({ title, about, hint, sample, action, load, read }: ReaderProps) {
  const [text, setText] = useState("");
  const [said, setSaid] = useState<{ ok: boolean; text: string } | null>(null);
  const run = async (work: () => Promise<string>) => {
    try {
      const out = await work();
      setSaid(out ? { ok: true, text: out } : null);
    } catch (e) {
      setSaid({ ok: false, text: (e as Error).message });
    }
  };
  return (
    <div>
      <h3>{title}</h3>
      <p>{about}</p>
      <textarea aria-label={title} rows={7} spellCheck={false} placeholder="Paste CSV here" value={text}
        onChange={(e) => setText(e.target.value)} />
      <div className="actions">
        <button className="main" disabled={!text.trim()} onClick={() => run(() => read(text))}>{action}</button>
        <button onClick={() => run(async () => { setText(await load()); return ""; })}>{sample}</button>
        <label className="file">
          Choose a file
          <input type="file" accept=".csv,text/csv,text/plain"
            onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) run(async () => { setText(await f.text()); return ""; }); }} />
        </label>
      </div>
      <p className="small">{hint}</p>
      {said && <p className={said.ok ? "note" : "error"} role="status">{said.text}</p>}
    </div>
  );
}
