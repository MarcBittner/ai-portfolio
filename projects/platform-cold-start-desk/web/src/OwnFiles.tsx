import { useState } from "react";
import type { Input } from "./api";

export function OwnFiles({ input, change }: { input: Input; change: (x: Partial<Input>) => void }) {
  const [files, setFiles] = useState(input.files), [seconds, setSeconds] = useState(input.seconds), [host, setHost] = useState(input.boot_host);
  const [said, setSaid] = useState("");
  const pick = async (picked: FileList | null) => {
    const all = Array.from(picked ?? []);
    if (!all.length) return;
    if (all.reduce((n, f) => n + f.size, 0) > 400_000) return setSaid("Together these files are over 400 KB, the limit of this demo.");
    const texts = await Promise.all(all.map((f) => f.text()));
    setFiles(texts.map((t, i) => `# ${all[i].name}\n${t.replace(/^---\s*\n/, "")}`).join("\n---\n"));
    setSaid(`${all.length === 1 ? "1 file is" : `${all.length} files are`} in the box below. Press Read these files.`);
  };
  const read = () => { change({ files, seconds, boot_host: host.trim(), chosen: [], hard: [] }); setSaid(""); window.scrollTo({ top: 0, behavior: "smooth" }); };
  return (
    <section id="files">
      <h2>Your own files</h2>
      <p>Paste or choose the manifests of your platform namespaces, or edit the sample. For the proxy of the nodes, add the KubeadmConfigTemplate that sets it. The server reads them, answers, and keeps nothing. Leave out Secret objects: they are not needed.</p>
      <p><label className="button">Choose YAML files<input type="file" accept=".yaml,.yml,.txt" multiple className="unseen" onChange={(e) => { pick(e.target.files); e.target.value = ""; }} /></label> <span role="status">{said}</span></p>
      <label>Manifests<textarea rows={16} spellCheck={false} value={files} onChange={(e) => setFiles(e.target.value)} /></label>
      <label>Seconds each one needs to be ready once it runs (60 if it is not listed), one namespace/name,seconds on each line<textarea rows={6} spellCheck={false} value={seconds} onChange={(e) => setSeconds(e.target.value)} /></label>
      <p><label>Outside registry that can hold start images <input value={host} onChange={(e) => setHost(e.target.value)} /></label></p>
      <button className="main" onClick={read}>Read these files</button>
    </section>
  );
}
