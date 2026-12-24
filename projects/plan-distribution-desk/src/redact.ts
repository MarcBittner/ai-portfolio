export type Redaction = { text: string; counts: Record<string, number> };

const PATTERNS: [string, RegExp][] = [
  ["email", /[\w.+-]+@[\w-]+(?:\.[\w-]+)+/g],
  ["ssn", /\b\d{3}[- ]?\d{2}[- ]?\d{4}\b/g],
  ["phone", /(?<![\d$,])(?:\+?1[-. ])?\(?\d{3}\)?[-. ]?\d{3}[-. ]\d{4}\b/g],
  ["date of birth", /\b(?:0?[1-9]|1[0-2])\/(?:0?[1-9]|[12]\d|3[01])\/(?:19|20)\d{2}\b/g],
  ["account number", /(?<![$\d,.])\b\d{7,17}\b/g],
];

/** Pattern masking. Names and street addresses are not detected. */
export function redact(input: string): Redaction {
  let text = input;
  const counts: Record<string, number> = {};
  for (const [kind, pattern] of PATTERNS) {
    text = text.replace(pattern, () => {
      counts[kind] = (counts[kind] ?? 0) + 1;
      return `[${kind}]`;
    });
  }
  return { text, counts };
}
