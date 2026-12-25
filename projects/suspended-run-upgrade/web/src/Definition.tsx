import { useEffect, useRef, useState } from "react";
import type { Do } from "./App";
import { type State, tools } from "./api";
import { count, nextDraft, plural } from "./view";

export function Definition({ state, busy, doIt, onEdit }: { state: State; busy: string | null; doIt: Do; onEdit: (edited: boolean) => void }) {
  const base = nextDraft(state);
  const [text, setText] = useState(base);
  const [problems, setProblems] = useState<{ line: number | null; text: string }[]>([]);
  const [list, setList] = useState<Awaited<ReturnType<typeof tools>>>([]);
  const box = useRef<HTMLTextAreaElement>(null);
  const live = state.versions.find((v) => v.version === state.live)!.source;
  useEffect(() => void tools().then(setList, () => undefined), []);

  const edited = text !== base;
  useEffect(() => {
    onEdit(edited);
    return () => onEdit(false);
  }, [edited, onEdit]);

  const before = new Set(live.split("\n"));
  const added = text.split("\n").filter((l) => !before.has(l)).length;
  const check = async () => {
    const problem = await doIt("check", { source: text }, (s) => `${plural(s.plan?.runs.length ?? 0, "suspended run")} checked against version ${s.live + 1}: ${count(s, "moves")} can move, ${count(s, "ask")} must be asked again, ${count(s, "stays")} must finish on the old version.`);
    if (!problem) scrollTo({ top: 0, behavior: "smooth" });
    setProblems(problem?.status === 422 ? (problem.problems.length ? problem.problems : [{ line: null, text: problem.message }]) : []);
  };
  const jump = (line: number) => {
    const lines = text.split("\n");
    const from = lines.slice(0, line - 1).join("\n").length + (line > 1 ? 1 : 0);
    box.current?.focus();
    box.current?.setSelectionRange(from, from + (lines[line - 1]?.length ?? 0));
    if (box.current) box.current.scrollTop = Math.max(0, (line - 6) * 20);
  };
  return (
    <section className="definition" id="definition">
      <h2>Version {state.live + 1} as text</h2>
      <p>
        {added ? `${plural(added, "line differs", "lines differ")} from version ${state.live}.` : `Same as version ${state.live} so far.`} Change anything, then check. Checking reads and compares, it sends nothing outside.
      </p>
      <div className="editor">
        <textarea ref={box} aria-label={`Definition of version ${state.live + 1}`} spellCheck={false} wrap="off" value={text} onChange={(e) => setText(e.target.value)} />
        <div className="side">
          {problems.length > 0 && (
            <ul className="problems" role="alert">
              {problems.map((p, i) => (
                <li key={i}>
                  {p.line && <button onClick={() => jump(p.line!)}>Line {p.line}</button>} {p.text}
                </li>
              ))}
            </ul>
          )}
          <button className="main" disabled={!!busy || (!!state.job && state.job.state !== "done")} onClick={check}>
            Check the suspended runs
          </button>
          {edited && <button onClick={() => { setText(base); setProblems([]); }}>Undo my edits</button>}
          <h3>Words that settle a clash</h3>
          <dl>
            <dt>was: old_name</dt>
            <dd>This step had another name.</dd>
            <dt>if_missed: skip</dt>
            <dd>Leave it out in runs that are already past it.</dd>
            <dt>if_done: keep</dt>
            <dd>Fine as it was done, even if this version would do it another way.</dd>
            <dt>dropped: [step]</dt>
            <dd>This step is gone on purpose, also where it was done.</dd>
          </dl>
          <h3>Tools</h3>
          <ul className="tools">
            {list.map((t) => (
              <li key={t.name}>
                <code>{t.name}</code> {t.about}
                {t.effect && <i>, acts outside</i>}
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  );
}
