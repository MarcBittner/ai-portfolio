import { readFileSync } from "node:fs";
import { join } from "node:path";
import { Desk, type Attempt } from "./Desk";

const NOTES = [
  "The agent's first version.",
  "The agent's answer to the lost order. The new lines are marked.",
  "The agent's answer to the other company's order. The new lines are marked.",
];

export default function Page() {
  const read = (n: number, file: string) => readFileSync(join(process.cwd(), `../php/samples/attempt-${n}/${file}.php`), "utf8");
  const attempts: Attempt[] = NOTES.map((note, i) => ({
    id: `attempt-${i + 1}`, label: `Attempt ${i + 1}`, note,
    code: read(i + 1, "OrderHistory"), tests: read(i + 1, "OrderHistoryTest"),
    before: i > 0 ? read(i, "OrderHistory") : null,
  }));
  return <Desk attempts={attempts} />;
}
