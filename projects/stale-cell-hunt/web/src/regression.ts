import { size, type Finding } from "./hunt";

/** A found case as a test file for this repository's web/tests folder. */
export function testFile(tables: string, finding: Finding): string {
  const { edits, rows } = size(finding.case);
  const json = (v: unknown) => JSON.stringify(v, null, 2).replace(/\n/g, "\n  ");
  return `import { expect, it } from "vitest";
import { affected } from "../src/recalc";
import { parseSchema } from "../src/schema";
import { Sheet } from "../src/sheet";
import type { Edit, Rows } from "../src/types";

// Found by random editing and cut down to ${edits} ${edits === 1 ? "edit" : "edits"} and ${rows} ${rows === 1 ? "row" : "rows"}. The expected values are SQLite's.
it("leaves no stale cell", () => {
  const tables = ${JSON.stringify(tables)};
  const rows: Rows = ${json(finding.case.rows)};
  const edits: Edit[] = ${json(finding.case.edits)};
  const expected: Rows = ${json(finding.frames.at(-1)!.right)};

  const sheet = new Sheet(parseSchema(tables), rows);
  for (const edit of edits) sheet.apply(edit, affected);

  for (const [table, right] of Object.entries(expected)) {
    for (const [id, row] of Object.entries(right)) {
      for (const [column, value] of Object.entries(row)) {
        const shown = sheet.value(table, Number(id), column);
        if (typeof value === "number") expect(shown, \`\${table} \${id} \${column}\`).toBeCloseTo(value, 6);
        else expect(shown, \`\${table} \${id} \${column}\`).toBe(value);
      }
    }
  }
});
`;
}
