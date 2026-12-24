import type { Cell, Change, Doc } from "../types";

/** Which formula cells must be worked out again after this change? */
export function affected(change: Change, doc: Doc): Cell[] {
  const cells: Cell[] = [];
  const seen = new Set<string>();
  const columns =
    change.kind === "cell" ? [change.column] : doc.columns(change.table);
  for (const changed of columns) {
    for (const use of doc.uses(change.table, changed)) {
      const { table, column } = use;
      const add = (rows: number[]) => {
        for (const row of rows) {
          const name = `${table}:${column}:${row}`;
          if (!seen.has(name)) cells.push({ table, column, row });
          seen.add(name);
        }
      };
      if (use.kind === "same row") {
        add([change.row]);
      } else if (use.kind === "reference") {
        add(doc.rowsWhere(table, use.through, change.row));
      } else {
        const key = doc.value(change.table, change.row, use.match);
        add(doc.rowsWhere(table, use.equals, key));
        if (change.kind === "cell" && change.column === use.match) {
          add(doc.rowsWhere(table, use.equals, change.before));
        }
        if (change.kind === "row removed") {
          const last = change.values[use.match] ?? null;
          add(doc.rowsWhere(table, use.equals, last));
        }
      }
    }
  }
  return cells;
}
