import { useRef, useState } from "react";
import type { Report } from "./api";

export function TextBox({ text, file }: { text: string; file: string }) {
  const [said, setSaid] = useState("");
  const box = useRef<HTMLPreElement>(null);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setSaid("Copied.");
    } catch {
      if (box.current) getSelection()?.selectAllChildren(box.current);
      setSaid("The browser blocked the copy. The text is selected, copy it by hand.");
    }
  };
  const save = () => {
    const url = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
    Object.assign(document.createElement("a"), { href: url, download: file }).click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    setSaid(`Saved as ${file}.`);
  };
  return (
    <div className="textbox">
      <div className="row"><button onClick={copy}>Copy</button><button onClick={save}>Download {file}</button><span role="status">{said}</span></div>
      <pre ref={box} tabIndex={0}>{text}</pre>
    </div>
  );
}

function Pick({ items }: { items: { key: string; name: string; text: string; file: string }[] }) {
  const [key, setKey] = useState("");
  const now = items.find((i) => i.key === key) ?? items[0];
  return (
    <>
      <div className="tabs small" role="group">{items.map((i) => (
        <button key={i.key} aria-pressed={i === now} onClick={() => setKey(i.key)}>{i.name}</button>))}</div>
      <TextBox key={now.key + now.text} text={now.text} file={now.file} />
    </>
  );
}

export function Messages({ r }: { r: Report }) {
  return (
    <section>
      <h2>3. One message per partner</h2>
      {r.messages.length === 0 ? <p>Nobody has open work.</p> : <>
        <p>Each holds only that partner's work, with the lines that prove it.</p>
        <Pick items={r.messages.map((m) => ({ key: m.owner, name: m.name, text: m.text, file: `message-${m.owner}.txt` }))} /></>}
    </section>
  );
}

const FILES = {
  host: ["Ansible playbook", "host-fixes.yml"], switch: ["SONiC patch", "leaf-patch.json"], kubelet: ["Kubelet setting", "kubelet.yml"],
} as const;

export function FixFiles({ r }: { r: Report }) {
  const items = (Object.keys(FILES) as (keyof typeof FILES)[]).filter((k) => r.files[k])
    .map((k) => ({ key: k, name: FILES[k][0], text: r.files[k]!, file: FILES[k][1] }));
  return (
    <section>
      <h2>Files that make the fixes stay</h2>
      {items.length === 0 ? <p>No open fix can be made with a file.</p> : <>
        <p>Made from this capture. Hardware work and version changes are not in them.</p>
        <Pick items={items} /></>}
    </section>
  );
}
