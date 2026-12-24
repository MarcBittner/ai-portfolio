import { useState } from "react";
import type { Change } from "../engine/types.ts";

export function Diff({ lines }: { lines: string[] }) {
  return (
    <pre className="diff">
      {lines.map((line, index) => <span key={index} className={line.startsWith("+") ? "add" : line.startsWith("-") ? "del" : undefined}>{line || " "}</span>)}
    </pre>
  );
}

export function changeDiff(source: string, change: Change): string[] {
  const from = source.lastIndexOf("\n", change.start - 1) + 1;
  const stop = source.indexOf("\n", change.end);
  const to = stop === -1 ? source.length : stop;
  const replacement = change.kind === "removed call" ? "/* removed */" : change.replacement;
  const mark = (sign: string, text: string) => text.split("\n").map((line) => `${sign} ${line}`);
  return [...mark("-", source.slice(from, to)), ...mark("+", source.slice(from, change.start) + replacement + source.slice(change.end, to))];
}

export function TakeFile({ name, text, note }: { name: string; text: string; note: string }) {
  const [copied, setCopied] = useState("");
  const copy = () => navigator.clipboard.writeText(text).then(() => setCopied("Copied"), () => setCopied("Copy is not allowed here. Use Download."));
  const download = () => {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
    link.download = name.split("/").at(-1)!;
    link.click();
    URL.revokeObjectURL(link.href);
  };
  return (
    <details className="file">
      <summary><code>{name}</code> <span>{note}</span></summary>
      <div className="actions"><button onClick={copy}>Copy</button><button onClick={download}>Download</button><span role="status">{copied}</span></div>
      <pre>{text}</pre>
    </details>
  );
}
