import { useState } from "react";
import { call } from "./api";
import type { Opened } from "./types";

export function OpenOwn({ example, onOpen }: { example: string; onOpen: (o: Opened) => void }) {
  const [yaml, setYaml] = useState("");
  const [state, setState] = useState<"" | "busy" | string>("");

  async function open() {
    setState("busy");
    try {
      onOpen(await call<Opened>("/api/open", { yaml }));
    } catch (e) {
      setState((e as Error).message);
    }
  }

  return (
    <main>
      <section>
        <h1>Open your own submission</h1>
        <p className="lead">One YAML file with the prompt, a SQLite seed, tools written as SQL, the reference solution, the checks and the
          recorded runs. It is replayed in memory and not kept on the server. Start from the example to see every field.</p>
        <p className="acts">
          <button onClick={() => setYaml(example)}>Fill in the example</button>
          <label className="file">Choose a file<input type="file" accept=".yaml,.yml,.txt" onChange={async (e) => {
            const f = e.target.files?.[0];
            e.target.value = "";
            if (!f) return;
            if (f.size > 200_000) setState("The file is larger than 200 KB");
            else { setYaml(await f.text()); setState(""); }
          }} /></label>
        </p>
        <label className="sql">Submission YAML<textarea className="file-text" spellCheck={false} rows={22} value={yaml} onChange={(e) => setYaml(e.target.value)} /></label>
        {state && state !== "busy" && <p className="error" role="alert">{state}</p>}
        <p className="acts"><button className="main" disabled={!yaml.trim() || state === "busy"} onClick={open}>
          {state === "busy" ? "Replaying…" : "Replay and review"}</button></p>
      </section>
    </main>
  );
}
