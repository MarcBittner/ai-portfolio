import { useState } from "react";
import { NUMBER, parseNumber, sentencesOf } from "../../src/checks";
import { amount } from "../../src/format";
import type { Row, Table } from "../../src/types";

interface Cell {
  row: string;
  column: "current" | "previous" | "changePct";
}

/** A figure in the prose maps to the table cell of the row its sentence names, or to the total. */
function locate(token: string, sentence: string, table: Table): Cell | undefined {
  const named = table.rows.filter((r) => sentence.includes(r.name));
  const value = parseNumber(token);
  for (const row of named.length ? named : [table.total, ...table.rows]) {
    for (const column of ["current", "previous", "changePct"] as const) {
      if (Math.abs(row[column]) === value) return { row: row.name, column };
    }
  }
  return undefined;
}

export function Artifact({ table, text }: { table: Table; text: string }) {
  const [picked, setPicked] = useState<Cell>();
  const max = Math.max(...table.rows.map((r) => Math.max(r.current, r.previous)), 1);
  const cell = (row: Row, column: Cell["column"], shown: string) => (
    <td className={picked?.row === row.name && picked.column === column ? "picked" : ""}>{shown}</td>
  );

  return (
    <>
      <p className="prose">
        {sentencesOf(text).map((sentence, i) => (
          <span key={i}>
            {sentence.split(new RegExp(`(${NUMBER.source})`)).map((part, j) => {
              if (j % 2 === 0) return part;
              const found = locate(part, sentence, table);
              return (
                <button
                  key={j}
                  className={found ? "figure" : "figure bad"}
                  title={found ? `${found.row}, ${found.column}` : "not in the table"}
                  onClick={() => setPicked(found)}
                >
                  {part}
                </button>
              );
            })}{" "}
          </span>
        ))}
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>{table.groupBy === "region" ? "Region" : "Product"}</th>
              <th>Q3</th>
              <th>Q2</th>
              <th>Change</th>
              <th>Q3 bar</th>
            </tr>
          </thead>
          <tbody>
            {[...table.rows, table.total].map((row) => (
              <tr key={row.name}>
                <th>{row.name}</th>
                {cell(row, "current", amount(table, row.current))}
                {cell(row, "previous", amount(table, row.previous))}
                {cell(row, "changePct", `${row.changePct}%`)}
                <td>
                  {row.name !== "All" && <span className="bar" style={{ width: `${(row.current / max) * 90}px` }} />}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
