export interface Token {
  type: 'name' | 'string' | 'number' | 'op';
  text: string;
  line: number;
}

const OPS = ['===', '!==', '==', '!=', '<>', '<=', '>=', '&&', '||', '++', '--', '+=', '-=', '?.'];

/** Shared by Apex and formulas: both need comments dropped and strings kept whole. */
export function tokenize(source: string): Token[] {
  const out: Token[] = [];
  let line = 1;
  let i = 0;
  while (i < source.length) {
    const c = source[i];
    if (c === '\n') { line++; i++; continue; }
    if (/\s/.test(c)) { i++; continue; }
    if (source.startsWith('//', i)) {
      while (i < source.length && source[i] !== '\n') i++;
      continue;
    }
    if (source.startsWith('/*', i)) {
      const end = source.indexOf('*/', i + 2);
      const stop = end < 0 ? source.length : end + 2;
      line += source.slice(i, stop).split('\n').length - 1;
      i = stop;
      continue;
    }
    if (c === "'" || c === '"') {
      let j = i + 1;
      let value = '';
      while (j < source.length && source[j] !== c) {
        if (source[j] === '\\') j++;
        value += source[j] ?? '';
        j++;
      }
      if (j >= source.length) throw new Error(`line ${line}: a string is not closed`);
      out.push({ type: 'string', text: value, line });
      i = j + 1;
      continue;
    }
    const word = /^[A-Za-z_$][A-Za-z0-9_$]*/.exec(source.slice(i, i + 200));
    if (word) { out.push({ type: 'name', text: word[0], line }); i += word[0].length; continue; }
    const num = /^\d+(\.\d+)?/.exec(source.slice(i, i + 40));
    if (num) { out.push({ type: 'number', text: num[0], line }); i += num[0].length; continue; }
    const op = OPS.find((o) => source.startsWith(o, i)) ?? c;
    out.push({ type: 'op', text: op, line });
    i += op.length;
  }
  return out;
}
