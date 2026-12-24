import type { Fields } from "./api";

export default function Source({ text, fields }: { text: string; fields: Fields }) {
  const spans = Object.values(fields)
    .filter((f) => f.quote && text.includes(f.quote))
    .map((f) => [text.indexOf(f.quote), text.indexOf(f.quote) + f.quote.length])
    .sort((a, b) => a[0] - b[0]);
  const parts = [];
  let at = 0;
  for (const [from, to] of spans) {
    if (from < at) continue;
    parts.push(text.slice(at, from), <mark key={from}>{text.slice(from, to)}</mark>);
    at = to;
  }
  parts.push(text.slice(at));
  return <pre>{parts}</pre>;
}
