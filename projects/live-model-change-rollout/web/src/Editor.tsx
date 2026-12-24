interface Props {
  value: string;
  changed: number[];
  error: { message: string; line?: number } | null;
  locked: boolean;
  onChange: (value: string) => void;
}

/** A plain textarea laid over a copy of its text, which carries the marks. */
export function Editor({ value, changed, error, locked, onChange }: Props) {
  const lines = value.split("\n");
  const mark = (n: number) => (error?.line === n ? "bad" : changed.includes(n) ? "changed" : "");
  return (
    <div className="editor">
      <div className="sheet">
        <pre aria-hidden="true">
          {lines.map((l, i) => (
            <div key={i} className={mark(i + 1)}>
              {l || " "}
            </div>
          ))}
        </pre>
        <textarea
          aria-label="Proposed model"
          spellCheck={false}
          autoCapitalize="off"
          autoCorrect="off"
          wrap="off"
          readOnly={locked}
          value={value}
          onChange={(ev) => onChange(ev.target.value)}
        />
      </div>
    </div>
  );
}
