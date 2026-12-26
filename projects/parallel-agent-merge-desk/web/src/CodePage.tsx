import { useEffect, useRef, useState } from "react";
import { MAX_BRANCHES, RULES } from "./engine.ts";
import { fromPatch } from "./patch.ts";
import type { Branch, Workspace } from "./types.ts";

const MAX_TEXT = 400_000;
const HELP = `import { something } from "./file";

check("What must be true, as a sentence", () => {
  same(something(2), 4, "what is compared");
});
`;
const idOf = (name: string) => name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 40);

const DRAFT = "merge-desk-draft";
export const forgetDraft = () => { try { sessionStorage.removeItem(DRAFT); } catch { /* storage blocked: nothing was kept */ } };
function kept(ws: Workspace): Workspace {
  try {
    const d = JSON.parse(sessionStorage.getItem(DRAFT) ?? "") as Workspace;
    if (d.base && d.read && typeof d.rules === "string" && Array.isArray(d.branches)) return d;
  } catch { /* no draft, or not readable */ }
  return ws;
}

type Place = { kind: "base"; file: string } | { kind: "rules" } | { kind: "read" } | { kind: "branch"; id: string; file: string } | { kind: "checks"; id: string } | { kind: "new" };
const keyOf = (p: Place) => JSON.stringify(p);

export function CodePage({ ws, apply, onPending }: { ws: Workspace; apply: (ws: Workspace, changed: boolean) => void; onPending: (changed: boolean) => void }) {
  const [draft, setDraft] = useState(() => kept(ws));
  const [at, setAt] = useState<Place>({ kind: "new" });
  const [file, setFile] = useState("");
  const [note, setNote] = useState("");
  const changed = JSON.stringify(draft) !== JSON.stringify(ws);
  const before = useRef(ws), pad = useRef<HTMLDivElement>(null), top = useRef<HTMLElement>(null);
  useEffect(() => {
    try { if (changed) sessionStorage.setItem(DRAFT, JSON.stringify(draft)); else forgetDraft(); } catch { /* storage full or blocked */ }
    onPending(changed);
  }, [draft, changed, onPending]);
  // An answer accepted on the other tab reaches the draft too, unless that branch was edited here.
  useEffect(() => {
    const old = before.current;
    before.current = ws;
    if (old !== ws) setDraft((d) => (d === old ? ws : { ...d, branches: d.branches.map((b) => {
      const was = old.branches.find((x) => x.id === b.id), now = ws.branches.find((x) => x.id === b.id);
      return now && JSON.stringify(was) === JSON.stringify(b) ? now : b;
    }) }));
  }, [ws]);
  const show = (p: Place) => {
    setAt(p); setNote("");
    // On a phone the editor stands below the list of files.
    if (matchMedia("(max-width:900px)").matches) requestAnimationFrame(() => pad.current?.scrollIntoView({ block: "start" }));
  };
  const branch = at.kind === "branch" || at.kind === "checks" ? draft.branches.find((b) => b.id === at.id) : undefined;

  const put = (b: Branch) => setDraft({ ...draft, branches: draft.branches.map((x) => (x.id === b.id ? b : x)) });
  const text = at.kind === "base" ? draft.base[at.file] : at.kind === "rules" ? draft.rules
    : at.kind === "read" ? Object.entries(draft.read).map(([f, w]) => `${f}: ${w}`).join("\n")
    : at.kind === "branch" ? branch?.files[at.file] ?? "" : at.kind === "checks" ? branch?.checks ?? "" : "";
  const edit = (t: string) => {
    if (at.kind === "base") setDraft({ ...draft, base: { ...draft.base, [at.file]: t } });
    if (at.kind === "rules") setDraft({ ...draft, rules: t });
    if (at.kind === "branch" && branch) put({ ...branch, files: { ...branch.files, [at.file]: t } });
    if (at.kind === "checks" && branch) put({ ...branch, checks: t });
  };

  const addFiles = (files: Record<string, string>) => {
    setDraft({ ...draft, base: { ...draft.base, ...files } });
    show({ kind: "base", file: Object.keys(files)[0] });
  };
  const addNamed = () => {
    const name = file.trim().replace(/^\.?\//, "");
    if (!/^(?:[\w-]+\/)*[\w.-]+\.ts$/.test(name) || name === RULES) return setNote("A file name ends in .ts and has no spaces, for example cart.ts.");
    if (Object.hasOwn(draft.base, name)) return setNote(`${name} is already there.`);
    setFile(""); addFiles({ [name]: "" });
  };
  const upload = async (list: FileList | null) => {
    const files = [...(list ?? [])];
    const bad = files.find((f) => !/^[\w.-]+\.ts$/.test(f.name) || f.size > 60_000);
    if (!files.length) return;
    if (bad) return setNote(`${bad.name} was not taken. Only .ts files up to 60 KB, without spaces in the name.`);
    const read = Object.fromEntries(await Promise.all(files.map(async (f) => [f.name, await f.text()])));
    const { [RULES]: rules, ...rest } = read as Record<string, string>;
    setNote("");
    if (rules !== undefined) setDraft((d) => ({ ...d, rules }));
    if (Object.keys(rest).length) setDraft((d) => ({ ...d, base: { ...d.base, ...rest } }));
  };
  const run = () => {
    if (JSON.stringify(draft).length > MAX_TEXT) return setNote("This is more than 400 KB of code. Leave out files the checks do not need.");
    setNote(""); apply(draft, changed);
  };
  const item = (p: Place, label: string) => (
    <button key={keyOf(p)} aria-pressed={keyOf(at) === keyOf(p)} className={keyOf(at) === keyOf(p) ? "file on" : "file"} onClick={() => show(p)}>{label}</button>
  );

  return (
    <div className="code">
      <section className="lead" ref={top}>
        <h1>The code behind the decision, and yours if you like</h1>
        <p className="answer">Edit a file, add a branch, or start empty with your own TypeScript. It runs in this browser tab and is not stored on a server.
          If you send a branch back, the order with its code goes to this app's server, and to a model if one is connected.</p>
        <p className="acts">
          <button className="go" onClick={run}>{changed ? "Run with my changes" : "Run again"}</button>
          <button className="quiet" disabled={!changed} onClick={() => { setDraft(ws); setAt({ kind: "new" }); setNote(""); }}>Undo my changes</button>
          <button className="quiet" onClick={() => { setDraft({ base: { "example.ts": "export const double = (n: number) => n * 2;\n" }, rules: 'import { double } from "./example";\n\ncheck("Double of two is four", () => {\n  same(double(2), 4, "double(2)");\n});\n', read: {}, branches: [] }); setAt({ kind: "base", file: "example.ts" }); }}>Start empty</button>
        </p>
        {note && <p className="bad" role="alert">{note}</p>}
      </section>
      <div className="editor">
        <aside>
          <h2>Shared code</h2>
          {Object.keys(draft.base).sort().map((f) => item({ kind: "base", file: f }, f))}
          <form className="add" onSubmit={(e) => { e.preventDefault(); addNamed(); }}>
            <label>New file <input value={file} onChange={(e) => setFile(e.target.value)} placeholder="cart.ts" maxLength={80} /></label><button className="quiet">Add file</button>
          </form>
          <label className="up">Open .ts files<input type="file" accept=".ts" multiple onChange={(e) => { void upload(e.target.files); e.target.value = ""; }} /></label>
          <h2>The team's rules</h2>
          {item({ kind: "rules" }, RULES)}
          {item({ kind: "read" }, "Files a person must read")}
          <h2>Branches</h2>
          {item({ kind: "new" }, "Add a branch")}
          {draft.branches.map((b) => (
            <div key={b.id} className="group"><h3>{b.name}</h3>
              {Object.keys(b.files).map((f) => item({ kind: "branch", id: b.id, file: f }, b.files[f] === null ? `${f} (deleted)` : f))}
              {item({ kind: "checks", id: b.id }, "its checks")}
              <button className="file rm" onClick={() => { setDraft({ ...draft, branches: draft.branches.filter((x) => x !== b) }); setAt({ kind: "new" }); }}>Remove branch<span className="sr"> {b.name}</span></button>
            </div>
          ))}
        </aside>
        <div ref={pad}>
        <button className="link back" onClick={() => top.current?.scrollIntoView({ block: "start" })}>Back to the files and the run button</button>
        {at.kind === "new" ? <NewBranch draft={draft} add={(b) => { setDraft({ ...draft, branches: [...draft.branches, b] }); show({ kind: "checks", id: b.id }); }} />
          : at.kind === "read" ? <ReadList key={text} text={text} save={(read) => setDraft({ ...draft, read })} />
          : <label className="pad"><span>{at.kind === "rules" ? "rules.ts: check(sentence, function), same(is, should be, what) and fail(why) are ready to use"
              : at.kind === "checks" ? `${branch?.name}: the checks of its ticket` : at.kind === "branch" ? `${branch?.name}: ${at.file}, the whole file on the branch` : at.file}</span>
              <textarea spellCheck={false} value={text} onChange={(e) => edit(e.target.value)} /></label>}
        </div>
      </div>
    </div>
  );
}

function ReadList({ text, save }: { text: string; save: (read: Record<string, string>) => void }) {
  const [value, setValue] = useState(text);
  const rows = value.split("\n").filter((l) => l.trim()).map((l) => /^\s*([^:\s]+)\s*:\s*(.+?)\s*$/.exec(l));
  const bad = rows.includes(null);
  return (
    <label className="pad"><span>One file on each line, then a colon and the reason, for example "checkout.ts: money"</span>
      <textarea spellCheck={false} value={value} onChange={(e) => setValue(e.target.value)}
        onBlur={() => { if (!bad) save(Object.fromEntries(rows.map((r) => [r![1], r![2]]))); }} />
      {bad && <span className="bad">A line without a file name, a colon and a reason is not saved.</span>}</label>
  );
}

function NewBranch({ draft, add }: { draft: Workspace; add: (b: Branch) => void }) {
  const [name, setName] = useState(""), [ref, setRef] = useState(""), [ticket, setTicket] = useState(""), [diff, setDiff] = useState(""), [checks, setChecks] = useState(HELP);
  const [error, setError] = useState("");
  const submit = () => {
    try {
      const id = idOf(name);
      if (!id) throw new Error("Give the branch a name with letters or digits.");
      if (draft.branches.some((b) => b.id === id)) throw new Error("There is already a branch with this name.");
      if (!/^\w[\w.\/-]*$/.test(ref.trim())) throw new Error("Give the name of the branch in git, without spaces, for example agent/free-shipping.");
      if (draft.branches.length >= MAX_BRANCHES) throw new Error(`At most ${MAX_BRANCHES} branches, because each combination is run. Remove one first.`);
      add({ id, ref: ref.trim(), name: name.trim(), ticket: ticket.trim() || "No ticket text.", files: fromPatch(draft.base, diff), checks, version: 1 });
    } catch (e) { setError((e as Error).message); }
  };
  return (
    <form className="pad" onSubmit={(e) => { e.preventDefault(); submit(); }}>
      <label><span>What the branch does, in a few words</span><input value={name} maxLength={60} onChange={(e) => setName(e.target.value)} placeholder="Free shipping over $100" /></label>
      <label><span>Its name in git</span><input value={ref} maxLength={100} autoCapitalize="none" onChange={(e) => setRef(e.target.value)} placeholder="agent/free-shipping" /></label>
      <label><span>The ticket in one sentence</span><input value={ticket} maxLength={300} onChange={(e) => setTicket(e.target.value)} /></label>
      <label><span>Output of git diff main...branch</span><textarea className="mid" spellCheck={false} value={diff} onChange={(e) => setDiff(e.target.value)} placeholder={"--- a/price.ts\n+++ b/price.ts\n@@ -8,3 +8,3 @@\n …"} /></label>
      <label><span>The checks of its ticket</span><textarea className="mid" spellCheck={false} value={checks} onChange={(e) => setChecks(e.target.value)} /></label>
      {error && <p className="bad" role="alert">{error}</p>}
      <p><button className="go">Add this branch</button></p>
    </form>
  );
}
