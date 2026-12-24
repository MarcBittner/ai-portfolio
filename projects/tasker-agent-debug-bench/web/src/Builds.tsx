import { useState } from "react";
import type { Build, Released } from "./types";

function save(name: string, text: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type: "text/markdown" }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

export default function Builds({ history, live, onBack }:
  { history: (Released & { first?: boolean })[]; live: Build; onBack: (b: Build) => void }) {
  const [paper, setPaper] = useState<"changelog" | "design">("changelog");
  if (!history.length) return <p className="hint">No build released yet. Build {live.version} is live. A release writes its change log and solution design from the actual change.</p>;
  const shown = history.find((h) => h.build.version === live.version) ?? history[0];
  return <div>
    <div className="scroll"><table className="builds">
      <thead><tr><th>Build</th><th>Fingerprint</th><th /></tr></thead>
      <tbody>{history.map((h) => <tr key={h.build.version}>
        <td>{h.build.version}</td><td><code>{h.digest || "sample build"}</code></td>
        <td>{h.build.version === live.version ? "Live" : <button onClick={() => onBack(h.build)}>Go back to {h.build.version}</button>}</td>
      </tr>)}</tbody>
    </table></div>
    {shown.first ? <p className="hint">Build {live.version} came with the sample and has no papers.</p> : <>
      <div className="row">
        <div className="switch">
          <button aria-pressed={paper === "changelog"} onClick={() => setPaper("changelog")}>Change log</button>
          <button aria-pressed={paper === "design"} onClick={() => setPaper("design")}>Solution design</button>
        </div>
        <button onClick={() => save(`${paper}-${shown.build.version}.md`, shown[paper])}>Download as Markdown</button>
      </div>
      <pre className="paper">{shown[paper]}</pre></>}
  </div>;
}
