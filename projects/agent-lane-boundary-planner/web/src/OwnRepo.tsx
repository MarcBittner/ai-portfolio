import { useState } from "react";
import { parseLog, readRepo, wanted } from "./core/read";
import type { Change, Repo } from "./core/types";

const COMMAND = "git log --no-merges -n 200 --name-only --format='commit %h %s'";
const MOST = 3000;

export function OwnRepo({ onLoad }: { onLoad: (repo: Repo, changes: Change[], name: string) => void }) {
  const [log, setLog] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const useful = files.filter((f) => wanted(path(f)));

  const load = async () => {
    setError(""); setBusy(true);
    try {
      if (!files.length) throw new Error("Choose the top folder of a monorepo first.");
      if (useful.length > MOST) throw new Error(`This folder has ${useful.length.toLocaleString("en-US")} code files. The limit is ${MOST.toLocaleString("en-US")}. Open a part of it.`);
      const changes = parseLog(log);
      const tree = Object.fromEntries(await Promise.all(useful.map(async (f) => [path(f), await f.text()] as const)));
      const repo = readRepo(tree);
      if (!changes.some((c) => c.files.some((p) => repo.packages.some((k) => p.startsWith(`${k.dir}/`))))) throw new Error("No path in the git log is inside a package of this folder. Run the command in the folder you opened.");
      onLoad(repo, changes, files[0].webkitRelativePath.split("/")[0] || "your repository");
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };
  return (
    <section className="wide" aria-labelledby="h-own">
      <h2 id="h-own">Use your own repository</h2>
      <p>For TypeScript and JavaScript monorepos. The folder is read in this browser and is not uploaded. It needs a desktop browser.</p>
      <div className="fields">
        <div>
          <label htmlFor="dir">Top folder</label>
          <input id="dir" type="file" ref={(el) => el?.setAttribute("webkitdirectory", "")} onChange={(e) => setFiles(Array.from(e.target.files ?? []))} />
          {files.length > 0 && <p className="small">{useful.length.toLocaleString("en-US")} code and package files will be read.</p>}
        </div>
        <div>
          <label htmlFor="log">Git log</label>
          <p className="small">Run <code>{COMMAND}</code> there and paste the output.</p>
          <textarea id="log" className="mono" rows={5} value={log} onChange={(e) => setLog(e.target.value)} />
        </div>
      </div>
      <button disabled={busy} onClick={() => void load()}>{busy ? "Reading…" : "Replay my changes"}</button>
      {error && <p className="error" role="alert">{error}</p>}
      <p className="small">Test minutes are not in a repository. They are guessed as 1 minute per package plus half a minute for each test file. A package counts as tested when it has a test file. Without a CODEOWNERS file each package counts as its own owner. A changed file that is no longer there, or is not code, counts as a change to the entry of its package.</p>
    </section>
  );
}

const path = (f: File) => f.webkitRelativePath.split("/").slice(1).join("/");
