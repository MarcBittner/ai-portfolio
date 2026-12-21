export interface Note { rule: string; line: number; severity: "must" | "should"; why: string; fix: string; }

const RULES: { rule: string; severity: Note["severity"]; test: RegExp; why: string; fix: string }[] = [
  { rule: "unhandled-fetch", severity: "must", test: /\bfetch\(/, why: "A failed or non-2xx response is silently treated as success, so users see a blank or stale screen.", fix: "Check `res.ok`, handle the rejection, and render an error state." },
  { rule: "index-as-key", severity: "should", test: /key=\{\s*(i|idx|index)\s*\}/, why: "React reuses DOM by key; after a reorder or delete, state attaches to the wrong row.", fix: "Use the item's stable id as the key." },
  { rule: "direct-dom", severity: "must", test: /document\.(querySelector|getElementById)|\.innerHTML\s*=/, why: "Writing to the DOM behind React's back breaks re-rendering and opens an XSS hole with user text.", fix: "Keep the value in state and render it through JSX." },
  { rule: "any-type", severity: "should", test: /:\s*any\b|<any>/, why: "`any` turns the compiler off exactly where API data enters the app.", fix: "Type the response and validate it at the boundary." },
  { rule: "console-log", severity: "should", test: /console\.log\(/, why: "Debug output reaches production and never reaches monitoring.", fix: "Remove it, or send a structured event to the metrics pipeline." },
  { rule: "mutating-state", severity: "must", test: /state\.\w+(\.\w+)*\.push\(|setState\(\s*state\./, why: "Mutating state in place can skip re-renders and breaks Redux time-travel and tests.", fix: "Return a new array/object, or use a Redux Toolkit slice where mutation is safe." },
];

export function reviewChange(code: string): { notes: Note[]; summary: string } {
  const notes: Note[] = [];
  code.split("\n").forEach((text, i) => {
    for (const r of RULES) if (r.test.test(text)) notes.push({ rule: r.rule, line: i + 1, severity: r.severity, why: r.why, fix: r.fix });
  });
  notes.sort((a, b) => (a.severity === b.severity ? a.line - b.line : a.severity === "must" ? -1 : 1));
  const must = notes.filter((n) => n.severity === "must").length;
  const summary = notes.length === 0
    ? "No issues from the team checklist. Ask the author what they would test next."
    : `${notes.length} note(s), ${must} to fix before merge. Start with line ${notes[0].line} (${notes[0].rule}) and ask the author to explain the failure it causes.`;
  return { notes, summary };
}

export const SAMPLE_CHANGE = `function Orders({ ids }: { ids: any }) {
  const [rows, setRows] = useState([]);
  useEffect(() => {
    fetch("/api/orders?ids=" + ids).then((r) => r.json()).then(setRows);
  }, [ids]);
  console.log(rows);
  return rows.map((r, index) => <Row key={index} {...r} />);
}`;
