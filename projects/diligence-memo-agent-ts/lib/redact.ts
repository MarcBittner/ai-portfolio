const PATTERNS: [string, RegExp][] = [
  ["SSN", /\b\d{3}-\d{2}-\d{4}\b/g],
  ["PHONE", /\(\d{3}\)\s*\d{3}-\d{4}|\b\d{3}[-.]\d{3}[-.]\d{4}\b/g],
  ["EMAIL", /\b[\w.+-]+@[\w-]+\.[\w.-]+\b/g],
  ["ACCT", /(?<=account no\. )\d{8,12}/gi],
];

export function redact(text: string): { text: string; counts: Record<string, number> } {
  const counts: Record<string, number> = {};
  for (const [label, rx] of PATTERNS) {
    let n = 0;
    text = text.replace(rx, () => (n++, `[${label}]`));
    if (n) counts[label] = n;
  }
  return { text, counts };
}
