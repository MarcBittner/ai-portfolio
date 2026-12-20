import { last4 } from "./util.ts";

export interface Redacted {
  text: string;
  found: string[];
}

const RULES: Array<[string, RegExp, (m: string) => string]> = [
  ["card", /\b(?:\d[ -]?){13,19}\b/g, () => "[CARD]"],
  ["ssn", /\b\d{3}-\d{2}-\d{4}\b/g, () => "[SSN]"],
  ["email", /\b[\w.+-]+@[\w-]+\.[\w.]+\b/g, () => "[EMAIL]"],
  ["phone", /(?:\+?1[ .-]?)?\(?\b\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b/g, (m) => `[PHONE ***${last4(m)}]`],
  ["dob", /\b(0?[1-9]|1[0-2])[/-](0?[1-9]|[12]\d|3[01])[/-](19|20)?\d{2}\b/g, () => "[DOB]"],
];

export function redact(input: string): Redacted {
  let text = input;
  const found: string[] = [];
  for (const [name, rx, rep] of RULES) {
    text = text.replace(rx, (m) => {
      found.push(name);
      return rep(m);
    });
  }
  return { text, found };
}
