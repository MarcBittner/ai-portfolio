import { useRef, useState } from "react";
import { diff, fileName, hunks, isVersion, nextMinor } from "./draft";
import type { Draft, Files as FileMap } from "./types";

type Side = "candidate" | "current" | "workspace";
interface Props {
  draft: Draft; change: (d: Draft, typing?: boolean) => void; selected: string; select: (name: string) => void;
}

const FILE_LIMIT = 1_500_000;

export function Files({ draft, change, selected, select }: Props) {
  const [side, setSide] = useState<Side>("candidate");
  const [file, setFile] = useState("main.tf");
  const [note, setNote] = useState("");
  const [adding, setAdding] = useState(false);
  const workspace = draft.workspaces.find((w) => w.name === selected);

  const files: FileMap = side === "workspace"
    ? workspace ? { "main.tf": workspace.main, "terraform.tfstate": workspace.state } : {}
    : draft[side];
  const names = Object.keys(files);
  const open = names.includes(file) ? file : names[0];

  const edit = (text: string) => {
    if (side !== "workspace") return change({ ...draft, [side]: { ...draft[side], [open]: text } }, true);
    const key = open === "main.tf" ? "main" : "state";
    change({
      ...draft, workspaces: draft.workspaces.map((w) => (w.name === selected ? { ...w, [key]: text } : w)),
    }, true);
  };
  const upload = async (list: FileList | null) => {
    if (!list?.length || side === "workspace") return;
    const read = await Promise.all([...list].filter((f) => f.name.endsWith(".tf")).map(async (f) => [fileName(f.name), await f.text()]));
    setNote(read.length ? "" : "Those were not .tf files, so nothing changed.");
    if (read.length) change({ ...draft, [side]: Object.fromEntries(read) });
  };
  const version = (text: string) => change({
    ...draft, current_version: text, version: isVersion(text) ? nextMinor(text) : draft.version,
  }, true);

  return (
    <section className="panel files">
      <h2>Files</h2>
      <p className="hint">Change anything here and the answer above is worked out again. A reload starts from the sample again.</p>
      <div className="tabs" role="group" aria-label="Files of">
        {([["candidate", "Candidate"], ["current", "Published version"], ["workspace", `Workspace ${workspace?.name ?? ""}`]] as const)
          .map(([id, text]) => (
            <button key={id} aria-pressed={side === id} onClick={() => { setSide(id); setAdding(false); setNote(""); }}>{text}</button>
          ))}
        <button onClick={() => setAdding(true)}>Add workspace</button>
      </div>
      {adding
        ? <AddWorkspace draft={draft} close={() => setAdding(false)} add={(next, name) => {
            change(next); select(name); setAdding(false); setSide("workspace");
          }} />
        : (
          <>
            <div className="tools">
              {names.map((n) => (
                <button key={n} className="link" aria-pressed={n === open} onClick={() => setFile(n)}>{n}</button>
              ))}
              {side === "current" && (
                <label>Published as <input value={draft.current_version} size={8} onChange={(e) => version(e.target.value)} /></label>
              )}
              {side !== "workspace" && (
                <label className="upload">
                  Replace with .tf files
                  <input type="file" multiple accept=".tf" onChange={(e) => { void upload(e.target.files); e.target.value = ""; }} />
                </label>
              )}
              {side === "workspace" && workspace && (
                <button className="quiet" onClick={() => change({
                  ...draft, workspaces: draft.workspaces.filter((w) => w.name !== selected),
                })}>Remove {workspace.name}</button>
              )}
            </div>
            {note && <p className="error" role="alert">{note}</p>}
            {open
              ? (
                <div className={side === "candidate" ? "edit" : ""}>
                  <textarea aria-label={`${side} ${open}`} spellCheck={false} wrap="off" value={files[open]}
                    onChange={(e) => edit(e.target.value)} />
                  {side === "candidate" && <Diff before={draft.current[open] ?? ""} after={files[open]} />}
                </div>
              )
              : <p>{side === "workspace" ? "No workspace is selected." : "No files yet. Press Replace with .tf files and pick the files of this version."}</p>}
          </>
        )}
    </section>
  );
}

function Diff({ before, after }: { before: string; after: string }) {
  const lines = hunks(diff(before, after));
  return (
    <div className="diff">
      <h4>Against the published version</h4>
      {lines.length === 0 ? <p>No difference.</p> : (
        <pre>{lines.map((l, i) => (
          <span key={i} className={l ? { " ": "", "+": "add", "-": "del" }[l.sign] : "gap"}>
            {l ? `${l.sign} ${l.text}` : "…"}{"\n"}
          </span>
        ))}</pre>
      )}
    </div>
  );
}

function AddWorkspace({ draft, add, close }: { draft: Draft; add: (d: Draft, name: string) => void; close: () => void }) {
  const [name, setName] = useState("");
  const [main, setMain] = useState("");
  const [state, setState] = useState("");
  const [note, setNote] = useState("");
  const picker = useRef<HTMLInputElement>(null);

  const save = () => {
    const clean = name.trim();
    if (!/^[\w .:/-]{1,80}$/.test(clean)) return setNote("Give it a name: letters, digits, dots and hyphens.");
    if (draft.workspaces.some((w) => w.name === clean)) return setNote("There is already a workspace with this name.");
    if (!main.trim() || !state.trim()) return setNote("Both the file and the state are needed.");
    add({ ...draft, workspaces: [...draft.workspaces, { name: clean, team: "", main, state }] }, clean);
  };
  const pick = async (f: File | undefined) => {
    if (!f) return;
    if (f.size > FILE_LIMIT) return setNote("This state is larger than 1.5 MB. Use the command line version.");
    setState(await f.text());
    setNote("");
  };
  return (
    <div className="add">
      <label>Name <input value={name} onChange={(e) => setName(e.target.value)} /></label>
      <label>The .tf file with the module block
        <textarea value={main} spellCheck={false} onChange={(e) => setMain(e.target.value)}
          placeholder={'module "db" {\n  source  = "…"\n  version = "~> 3.2"\n}'} /></label>
      <label>State, from <code>terraform state pull</code> or <code>terraform show -json</code>
        <textarea value={state} spellCheck={false} onChange={(e) => setState(e.target.value)} /></label>
      <p className="hint">
        A state file can hold secrets. This server uses it for the check and does not keep it. For real state, run the
        command line version on your own machine.
      </p>
      <input ref={picker} type="file" hidden accept=".json,.tfstate" onChange={(e) => void pick(e.target.files?.[0])} />
      <button onClick={() => picker.current?.click()}>Read state from a file</button>{" "}
      <button className="main" onClick={save}>Add this workspace</button>{" "}
      <button className="quiet" onClick={close}>Cancel</button>
      {note && <p className="error" role="alert">{note}</p>}
    </div>
  );
}
