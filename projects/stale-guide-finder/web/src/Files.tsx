import { useState } from "react";
import * as api from "./api";
import type { Desk } from "./App";
import type { Work } from "./types";

export default function Files(props: Desk & { toGuides: () => void }) {
  return (
    <div className="files">
      <Own {...props} />
      <Edit {...props} />
      <Settings {...props} />
    </div>
  );
}

/** Today where the reader is. The sample has its own date, the reader's files do not. */
function today(): string {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 10);
}

function Own({ work, busy, attempt, commit, say, toGuides }: Desk & { toGuides: () => void }) {
  const [before, setBefore] = useState<File[]>([]);
  const [current, setCurrent] = useState<File[]>([]);
  const [guides, setGuides] = useState<File[]>([]);
  const [date, setDate] = useState(today);

  const go = () =>
    attempt(async () => {
      const open = async (list: File[]) => {
        const all: Record<string, string> = {};
        let version = "";
        for (const f of list) {
          const opened = await api.openSolution(f);
          Object.assign(all, opened.files);
          version ||= opened.version;
        }
        return { files: all, version };
      };
      const [a, b] = [await open(before), await open(current)];
      const name = b.version || "after";
      const live = name === (a.version || "before") ? `${name} (live)` : name;
      const documents = [];
      for (const [i, f] of guides.entries()) {
        const { title, text } = await api.openGuide(f);
        documents.push({ id: `guide-${i}`, title, text, original: text });
      }
      const next: Work = {
        versions: [
          { label: a.version || "before", approved_on: date, files: a.files, notice: "" },
          { label: live, approved_on: date, files: b.files, notice: "" },
        ],
        documents,
        as_of: today(),
        standard: work.standard,
        rulings: [],
        signoffs: {},
        approvals: {},
      };
      await commit(next);
      say("Your files are checked. They stay in this browser tab.");
      toGuides();
    });

  const pick = (set: (f: File[]) => void) => (e: React.ChangeEvent<HTMLInputElement>) =>
    set([...(e.target.files ?? [])]);

  return (
    <section className="card">
      <h2>Check your own files</h2>
      <p>
        Export the solution as unmanaged twice: the version your guides describe, and the live one.
        The .zip works as it is. Files are read in memory and not stored on the server.
      </p>
      <label>
        Solution the guides describe
        <input type="file" multiple accept=".zip,.yaml,.json,.xml" onChange={pick(setBefore)} />
      </label>
      <label>
        Live solution
        <input type="file" multiple accept=".zip,.yaml,.json,.xml" onChange={pick(setCurrent)} />
      </label>
      <label>
        Guides (.docx, .md or .txt)
        <input type="file" multiple accept=".docx,.md,.txt" onChange={pick(setGuides)} />
      </label>
      <label>
        Date the change was approved
        <input type="date" value={date} onChange={(e) => setDate(e.target.value)} />
      </label>
      <button
        className="primary"
        disabled={busy || !before.length || !current.length || !guides.length || !date}
        onClick={() => void go()}
      >
        Check my files
      </button>
      <p className="small">
        No export at hand? Try these: <a href="/api/sample/solution-1.7.zip">solution 1.7</a>,{" "}
        <a href="/api/sample/solution-1.8.zip">solution 1.8</a> and{" "}
        <a href="/api/sample/requester-guide.docx">Requester Guide in Word</a>.
      </p>
    </section>
  );
}

function Edit({ work, busy, apply }: Desk) {
  const last = work.versions.length - 1;
  const live = work.versions[last];
  const paths = Object.keys(live.files).sort();
  const [path, setPath] = useState(paths.find((p) => p.includes("Approval-")) ?? paths[0]);
  const [draft, setDraft] = useState<string | null>(null);
  const text = draft ?? live.files[path] ?? "";

  const save = async () => {
    const versions = work.versions.map((v, i) =>
      i === last ? { ...v, files: { ...v.files, [path]: text } } : v,
    );
    if (await apply({ ...work, versions }, "The live version is changed. Every guide was tested again."))
      setDraft(null);
  };

  return (
    <section className="card wide">
      <h2>Change the live version</h2>
      <p>
        Edit a limit, a button text or a role in the files of {live.label} and see which guides it
        breaks. If a file cannot be read, nothing is judged and the last result stays.
      </p>
      <label>
        File
        <select
          value={path}
          onChange={(e) => {
            setPath(e.target.value);
            setDraft(null);
          }}
        >
          {paths.map((p) => (
            <option key={p} value={p}>
              {p.split("/").at(-1)}
            </option>
          ))}
        </select>
      </label>
      <label>
        Content
        <textarea
          className="code"
          rows={16}
          spellCheck={false}
          wrap="off"
          value={text}
          onChange={(e) => setDraft(e.target.value)}
        />
      </label>
      <button className="primary" disabled={busy || draft === null} onClick={() => void save()}>
        Test the guides against this
      </button>
    </section>
  );
}

function Settings({ work, busy, apply }: Desk) {
  const last = work.versions.length - 1;
  const [asOf, setAsOf] = useState(work.as_of);
  const [approved, setApproved] = useState(work.versions[last].approved_on);
  const [standard, setStandard] = useState(String(work.standard));
  const [notice, setNotice] = useState(work.versions[last].notice);
  const value = Number(standard);
  const valid = asOf && approved && standard.trim() !== "" && value >= 0 && value <= 100;

  return (
    <section className="card">
      <h2>Dates and standard</h2>
      <label>
        Today
        <input type="date" value={asOf} onChange={(e) => setAsOf(e.target.value)} />
      </label>
      <label>
        Change {work.versions[last].label} approved on
        <input type="date" value={approved} onChange={(e) => setApproved(e.target.value)} />
      </label>
      <label>
        Accuracy standard in percent
        <input
          type="number"
          min={0}
          max={100}
          value={standard}
          onChange={(e) => setStandard(e.target.value)}
        />
      </label>
      <label>
        Change notice from the developers
        <textarea rows={5} value={notice} onChange={(e) => setNotice(e.target.value)} />
      </label>
      <button
        className="primary"
        disabled={busy || !valid}
        onClick={() =>
          void apply(
            {
              ...work,
              as_of: asOf,
              standard: value,
              versions: work.versions.map((v, i) =>
                i === last ? { ...v, approved_on: approved, notice } : v,
              ),
            },
            "Settings saved.",
          )
        }
      >
        Save settings
      </button>
    </section>
  );
}
