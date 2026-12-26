import { useState } from "react";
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

type Place = { kind: "base"; file: string } | { kind: "rules" } | { kind: "read" } | { kind: "branch"; id: string; file: string } | { kind: "checks"; id: string } | { kind: "new" };
const keyOf = (p: Place) => JSON.stringify(p);

export function CodePage({ ws, apply }: { ws: Workspace; apply: (ws: Workspace) => void }) {
  const [draft, setDraft] = useState(ws);
  const [at, setAt] = useState<Place>({ kind: "new" });
  const [file, setFile] = useState("");
  const [note, setNote] = useState("");
  const changed = JSON.stringify(draft) !== JSON.stringify(ws);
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
    setAt({ kind: "base", file: Object.keys(files)[0] });
  };
  const addNamed = () => {
    const name = file.trim().replace(/^\.?\//, "");
    if (!/^(?:[\w-]+\/)*[\w.-]+\.ts$/.test(name) || name === RULES) return setNote("A file name ends in .ts and has no spaces, for example cart.ts.");
    if (Object.hasOwn(draft.base, name)) return setNote(`${name} is already there.`);
    setNote(""); setFile(""); addFiles({ [name]: "" });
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
    apply(draft);
  };
  const Item = ({ p, label }: { p: Place; label: string }) => (
    <button className={keyOf(at) === keyOf(p) ? "file on" : "file"} onClick={() => { setAt(p); setNote(""); }}>{label}</button>
  );

  return (
    <div className="code">
      <section className="lead">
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
          {Object.keys(draft.base).sort().map((f) => <Item key={f} p={{ kind: "base", file: f }} label={f} />)}
          <form className="add" onSubmit={(e) => { e.preventDefault(); addNamed(); }}>
            <label>New file <input value={file} onChange={(e) => setFile(e.target.value)} placeholder="cart.ts" maxLength={80} /></label><button className="quiet">Add file</button>
          </form>
          <label className="up">Open .ts files<input type="file" accept=".ts" multiple onChange={(e) => { void upload(e.target.files); e.target.value = ""; }} /></label>
          <h2>The team's rules</h2>
          <Item p={{ kind: "rules" }} label={RULES} />
          <Item p={{ kind: "read" }} label="Files a person must read" />
          <h2>Branches</h2>
          <Item p={{ kind: "new" }} label="Add a branch" />
          {draft.branches.map((b) => (
            <div key={b.id} className="group"><h3>{b.name}</h3>
              {Object.keys(b.files).map((f) => <Item key={f} p={{ kind: "branch", id: b.id, file: f }} label={b.files[f] === null ? `${f} (deleted)` : f} />)}
              <Item p={{ kind: "checks", id: b.id }} label="its checks" />
              <button className="file rm" onClick={() => { setDraft({ ...draft, branches: draft.branches.filter((x) => x !== b) }); setAt({ kind: "new" }); }}>Remove branch<span className="sr"> {b.name}</span></button>
            </div>
          ))}
        </aside>
        {at.kind === "new" ? <NewBranch draft={draft} add={(b) => { setDraft({ ...draft, branches: [...draft.branches, b] }); setAt({ kind: "checks", id: b.id }); setNote(""); }} />
          : at.kind === "read" ? <ReadList key={text} text={text} save={(read) => setDraft({ ...draft, read })} />
          : <label className="pad"><span>{at.kind === "rules" ? "rules.ts: check(sentence, function), same(is, should be, what) and fail(why) are ready to use"
              : at.kind === "checks" ? `${branch?.name}: the checks of its ticket` : at.kind === "branch" ? `${branch?.name}: ${at.file}, the whole file on the branch` : at.file}</span>
              <textarea spellCheck={false} value={text} onChange={(e) => edit(e.target.value)} /></label>}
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
  const [name, setName] = useState(""), [ticket, setTicket] = useState(""), [diff, setDiff] = useState(""), [checks, setChecks] = useState(HELP);
  const [error, setError] = useState("");
  const submit = () => {
    try {
      const id = idOf(name);
      if (!id) throw new Error("Give the branch a name.");
      if (draft.branches.some((b) => b.id === id)) throw new Error("There is already a branch with this name.");
      if (draft.branches.length >= MAX_BRANCHES) throw new Error(`At most ${MAX_BRANCHES} branches, because each combination is run. Remove one first.`);
      add({ id, name: name.trim(), ticket: ticket.trim() || "No ticket text.", files: fromPatch(draft.base, diff), checks, version: 1 });
    } catch (e) { setError((e as Error).message); }
  };
  return (
    <form className="pad" onSubmit={(e) => { e.preventDefault(); submit(); }}>
      <label><span>Branch name</span><input value={name} maxLength={60} onChange={(e) => setName(e.target.value)} placeholder="Free shipping over $100" /></label>
      <label><span>The ticket in one sentence</span><input value={ticket} maxLength={300} onChange={(e) => setTicket(e.target.value)} /></label>
      <label><span>Output of git diff main...branch</span><textarea className="mid" spellCheck={false} value={diff} onChange={(e) => setDiff(e.target.value)} placeholder={"--- a/price.ts\n+++ b/price.ts\n@@ -8,3 +8,3 @@\n …"} /></label>
      <label><span>The checks of its ticket</span><textarea className="mid" spellCheck={false} value={checks} onChange={(e) => setChecks(e.target.value)} /></label>
      {error && <p className="bad" role="alert">{error}</p>}
      <p><button className="go">Add this branch</button></p>
    </form>
  );
}
