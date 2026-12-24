import type { Excerpt } from "./types";

export function Source({ at, what }: { at: Excerpt | null; what: string }) {
  if (!at) {
    return (
      <figure className="source empty">
        <figcaption>{what}</figcaption>
        <p>Not in the files of this version.</p>
      </figure>
    );
  }
  return (
    <figure className="source">
      <figcaption>
        <strong>{what}</strong> {at.path.split("/").at(-1)?.replace(/-[0-9A-F]{8}-[0-9A-F-]{27}(?=\.json$)/i, "")}, line {at.line}
      </figcaption>
      <div className="scroll" tabIndex={0} role="group" aria-label={`${what}, ${at.path}`}>
        <pre>
          {at.lines.map((line, i) => (
            <span key={i} className={at.from + i === at.line ? "hit" : ""}>
              <i>{at.from + i}</i>
              {line || " "}
              {"\n"}
            </span>
          ))}
        </pre>
      </div>
    </figure>
  );
}
