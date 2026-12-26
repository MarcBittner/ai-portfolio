import { mark } from "./view";

export function Marked({ text, words }: { text: string; words: string[] }) {
  return <p className="body">{mark(text, words).map((p, i) => (p.marked ? <mark key={i} className="held">{p.text}</mark> : p.text))}</p>;
}

const names: Record<string, string> = { name: "Name", phone: "Phone", contact: "How to reach them", age: "Age", county: "County", need: "Needs", amount: "Amount", needed_by: "Needed by", housing: "Sleeps now", children: "Children", school: "School", care: "Care", health: "Health", note: "Note" };
export const order = Object.keys(names);

export function Fields({ of, skip = [] }: { of: Record<string, string>; skip?: string[] }) {
  const keys = order.filter((k) => k in of && !skip.includes(k));
  return keys.length === 0 ? <p className="none">Nothing.</p> : <dl className="fields">{keys.map((k) => <div key={k}><dt>{names[k]}</dt><dd>{of[k]}</dd></div>)}</dl>;
}
