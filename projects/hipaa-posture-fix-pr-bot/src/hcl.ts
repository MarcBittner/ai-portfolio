import { Block, Files, Resource } from './types';

const HEREDOC = /<<-?\s*([A-Za-z_]+)\s*$/;
const BLOCK_OPEN = /^\s*([\w-]+)((?:\s+"[^"]*")*)\s*\{\s*$/;
const MAP_OPEN = /^\s*([\w-]+)\s*=\s*\{\s*$/;
const ATTR = /^\s*"?([\w-]+)"?\s*=\s*(.+?)\s*$/;

function braceDelta(line: string): number {
  const s = line.replace(/"(?:[^"\\]|\\.)*"/g, '""').replace(/#.*$/, '');
  let d = 0;
  for (const c of s) d += c === '{' ? 1 : c === '}' ? -1 : 0;
  return d;
}

function parseBody(lines: string[], from: number, to: number): Block {
  const b: Block = { type: '', labels: [], start: from, end: to, attrs: {}, heredocs: {}, nested: [] };
  let i = from;
  while (i < to) {
    const line = lines[i];
    const open = line.match(BLOCK_OPEN) ?? line.match(MAP_OPEN);
    if (open) {
      let depth = braceDelta(line);
      let j = i + 1;
      while (j < to && depth > 0) depth += braceDelta(lines[j++]);
      const inner = parseBody(lines, i + 1, j - 1);
      inner.type = open[1];
      inner.labels = [...(open[2] ?? '').matchAll(/"([^"]*)"/g)].map((m) => m[1]);
      inner.start = i;
      inner.end = j - 1;
      b.nested.push(inner);
      i = j;
      continue;
    }
    const a = line.match(ATTR);
    if (a) {
      const hd = a[2].match(HEREDOC);
      if (hd) {
        let j = i + 1;
        while (j < to && lines[j].trim() !== hd[1]) j++;
        b.heredocs[a[1]] = { text: lines.slice(i + 1, j).join('\n'), start: i + 1, end: j };
        i = j + 1;
        continue;
      }
      b.attrs[a[1]] = { value: a[2].replace(/^"(.*)"$/, '$1'), line: i };
    }
    i++;
  }
  return b;
}

export function parseFile(file: string, text: string): Resource[] {
  const lines = text.split('\n');
  const out: Resource[] = [];
  let i = 0;
  while (i < lines.length) {
    const m = lines[i].match(/^(resource|variable|data)((?:\s+"[^"]*")+)\s*\{\s*$/);
    if (!m) {
      i++;
      continue;
    }
    let depth = 1;
    let j = i + 1;
    let hd: string | null = null;
    while (j < lines.length && depth > 0) {
      if (hd) {
        if (lines[j].trim() === hd) hd = null;
      } else {
        const h = lines[j].match(HEREDOC);
        if (h) hd = h[1];
        else depth += braceDelta(lines[j]);
      }
      j++;
    }
    const body = parseBody(lines, i + 1, j - 1);
    const labels = [...m[2].matchAll(/"([^"]*)"/g)].map((x) => x[1]);
    out.push({ ...body, type: m[1], labels, start: i, end: j - 1, file, address: labels.join('.') });
    i = j;
  }
  return out;
}

export function parseRepo(files: Files): Resource[] {
  return Object.keys(files)
    .sort()
    .flatMap((f) => parseFile(f, files[f]));
}

export function kindOf(r: Resource): string {
  return r.type === 'resource' ? r.labels[0] : r.type;
}

export function nameOf(r: Resource): string {
  return r.labels[r.labels.length - 1];
}

export function attr(b: Block, key: string): string | undefined {
  return b.attrs[key]?.value;
}

export function refTarget(v: string | undefined): string | undefined {
  const m = v?.match(/^(aws_\w+)\.([\w-]+)\./);
  return m ? `${m[1]}.${m[2]}` : undefined;
}

export function hasStringList(v: string | undefined, needle: string): boolean {
  return !!v && v.includes(`"${needle}"`);
}
