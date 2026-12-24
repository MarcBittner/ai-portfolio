import { useState } from "react";
import * as api from "./api";
import type { Workspace } from "./types";

function download(name: string, text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/markdown" }));
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export default function Releases({ work, save, edit }: { work: Workspace; save: (w: Workspace) => void; edit: () => void }) {
  const live = work.versions.at(-1)!;
  const [picked, setPicked] = useState(live.number);
  const [paper, setPaper] = useState<"log" | "design">("log");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const version = work.versions.find((v) => v.number === picked) ?? live;
  const text = version[paper];

  const back = async () => {
    setBusy(true);
    setError("");
    try {
      const { version: made } = await api.release({
        published: live.definition, draft: version.definition, cases: work.cases, runner: "rules", kind: "rollback",
        number: live.number + 1, replaces: live.number, restores: version.number, reason: `Go back to version ${version.number}`,
      });
      save({ ...work, versions: [...work.versions, made] });
      setPicked(made.number);
      setPaper("log");
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };

  return (
    <div className="split releases">
      <section>
        <h1>Releases</h1>
        <ul className="versions">
          {[...work.versions].reverse().map((v) => (
            <li key={v.number}><button className={v === version ? "tab on" : "tab"} onClick={() => setPicked(v.number)}>Version {v.number}{v === live ? ", live" : ""}</button></li>))}
        </ul>
        {version !== live && <>
          <button className="main" disabled={busy} onClick={back}>Roll back to version {version.number}</button>
          <p><small>A rollback is never blocked. It runs the tests and writes down what it breaks. Your draft stays.</small></p>
        </>}
        <button onClick={() => { save({ ...work, draft: version.definition }); edit(); }}>Copy version {version.number} into the draft</button>
        {error && <p className="error" role="alert">{error}</p>}
      </section>
      <section className="trace">
        <div className="bar">
          <button className={paper === "log" ? "tab on" : "tab"} onClick={() => setPaper("log")}>Change log</button>
          <button className={paper === "design" ? "tab on" : "tab"} onClick={() => setPaper("design")}>Solution design</button>
          {text && <button onClick={() => download(`version-${version.number}-${paper === "log" ? "change-log" : "solution-design"}.md`, text)}>Download</button>}
        </div>
        {text ? <pre className="paper">{text}</pre> : <p>Version {version.number} was live before this bench was used, so it has no papers. Publish a draft and both are written for you.</p>}
      </section>
    </div>
  );
}
