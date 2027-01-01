export interface Statement { text: string; line: number }

/** Cuts a migration into statements. Knows quotes, dollar quotes and comments, so a semicolon inside them does not cut. */
export function splitSql(sql: string): Statement[] {
  const out: Statement[] = [];
  let i = 0, start = 0, line = 1, startLine = 1, seen = false;
  const n = sql.length;
  const advance = (to: number) => {
    for (; i < to && i < n; i++) if (sql[i] === "\n") line++;
  };
  const begin = () => { if (!seen) { seen = true; start = i; startLine = line; } };
  const finish = (end: number) => {
    const text = sql.slice(start, end).trim();
    if (seen && text) out.push({ text, line: startLine });
    seen = false;
  };
  while (i < n) {
    const c = sql[i], two = sql.slice(i, i + 2);
    if (two === "--") {
      const e = sql.indexOf("\n", i);
      advance(e < 0 ? n : e);
    } else if (two === "/*") {
      let depth = 1, j = i + 2;
      while (j < n && depth) {
        const t = sql.slice(j, j + 2);
        if (t === "/*") { depth++; j += 2; } else if (t === "*/") { depth--; j += 2; } else j++;
      }
      advance(j);
    } else if (c === "\\" && !seen) {
      // psql commands such as \restrict, which pg_dump writes
      const e = sql.indexOf("\n", i);
      advance(e < 0 ? n : e);
    } else if (c === "'" || c === '"') {
      begin();
      const escapes = c === "'" && /(^|[^\w])e$/i.test(sql.slice(Math.max(0, i - 2), i));
      let j = i + 1;
      while (j < n) {
        if (escapes && sql[j] === "\\") j += 2;
        else if (sql[j] === c && sql[j + 1] === c) j += 2;
        else if (sql[j] === c) break;
        else j++;
      }
      advance(j + 1);
    } else if (c === "$" && !/[\w$]/.test(sql[i - 1] ?? "")) {
      begin();
      const tag = /^\$(?:[A-Za-z_]\w*)?\$/.exec(sql.slice(i, i + 80))?.[0];
      if (!tag) { advance(i + 1); continue; }
      const e = sql.indexOf(tag, i + tag.length);
      advance(e < 0 ? n : e + tag.length);
    } else if (c === ";") {
      finish(i);
      advance(i + 1);
    } else {
      if (!/\s/.test(c)) begin();
      advance(i + 1);
    }
  }
  finish(n);
  return out;
}
