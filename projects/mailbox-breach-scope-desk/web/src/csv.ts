export interface Row { line: number; cells: Record<string, string> }
export type Table = { ok: true; rows: Row[] } | { ok: false; error: string };

export const norm = (s: string) => s.trim().toLowerCase().replace(/[^a-z0-9]+/g, '');

/** RFC 4180 reader. The JSON in an audit export is full of quotes and commas, so splitting on commas will not do. */
export function readCsv(text: string): Table {
  const src = text.replace(/^\uFEFF/, '');
  const rows: { line: number; cells: string[] }[] = [];
  let cells: string[] = [];
  let part: string[] = [];
  let from = 0;
  let line = 1;
  let start = 1;
  let i = 0;
  const cut = (to: number) => { part.push(src.slice(from, to)); };
  const endCell = () => { cells.push(part.join('')); part = []; };
  const endRow = () => {
    endCell();
    if (cells.some((c) => c.trim())) rows.push({ line: start, cells });
    cells = [];
  };
  while (i <= src.length) {
    if (src[i] === '"' && i === from && !part.length) {
      i++;
      from = i;
      for (;;) {
        const q = src.indexOf('"', i);
        if (q < 0) return { ok: false, error: `Line ${start}: a quoted cell is never closed. The file may be cut off.` };
        for (let k = i; k < q; k++) if (src.charCodeAt(k) === 10) line++;
        if (src[q + 1] === '"') { cut(q + 1); from = i = q + 2; continue; }
        cut(q);
        from = i = q + 1;
        break;
      }
      continue;
    }
    const ch = src[i];
    if (ch === ',' || ch === '\n' || ch === undefined) {
      cut(ch === '\n' && src[i - 1] === '\r' ? Math.max(from, i - 1) : i);
      if (ch === ',') endCell();
      else { endRow(); line++; start = line; }
      from = i + 1;
    }
    i++;
  }
  if (rows.length < 2) return { ok: false, error: 'There are no rows under the column names.' };
  const head = rows[0]!.cells.map(norm);
  return {
    ok: true,
    rows: rows.slice(1).map((r) => ({ line: r.line, cells: Object.fromEntries(head.map((h, k) => [h, (r.cells[k] ?? '').trim()])) })),
  };
}

export const quote = (s: string) => {
  // A leading = + - @ would run as a formula when the list is opened in a spreadsheet.
  const safe = /^[=+\-@\t\r]/.test(s) ? `'${s}` : s;
  return /[",\n]/.test(safe) ? `"${safe.replace(/"/g, '""')}"` : safe;
};
