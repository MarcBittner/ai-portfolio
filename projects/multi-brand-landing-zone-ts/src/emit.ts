export class Raw {
  constructor(readonly code: string) {}
}
export const raw = (code: string) => new Raw(code);

const IDENT = /^[A-Za-z_$][\w$]*$/;
const pad = (n: number) => "  ".repeat(n);

export function lit(v: unknown, depth = 0): string {
  if (v instanceof Raw) return v.code;
  if (v === null || typeof v === "number" || typeof v === "boolean") return String(v);
  if (typeof v === "string") return JSON.stringify(v);
  if (Array.isArray(v)) {
    const items = v.map((x) => lit(x, depth + 1));
    const flat = `[${items.join(", ")}]`;
    return flat.length <= 72 && !flat.includes("\n") ? flat : `[\n${items.map((i) => pad(depth + 1) + i).join(",\n")},\n${pad(depth)}]`;
  }
  const entries = Object.entries(v as object).filter(([, x]) => x !== undefined);
  if (!entries.length) return "{}";
  const body = entries.map(([k, x]) => `${pad(depth + 1)}${IDENT.test(k) ? k : JSON.stringify(k)}: ${lit(x, depth + 1)}`);
  return `{\n${body.join(",\n")},\n${pad(depth)}}`;
}

export class Program {
  private body: string[] = [];
  constructor(private imports: string[]) {}

  comment(text: string) {
    this.body.push(`// ${text}`);
  }
  blank() {
    if (this.body.at(-1) !== "") this.body.push("");
  }
  stmt(code: string) {
    this.body.push(code);
  }
  resource(variable: string, type: string, name: string, props: object, opts?: object): string {
    const args = [JSON.stringify(name), lit(props), ...(opts ? [lit(opts)] : [])].join(", ");
    this.body.push(`const ${variable} = new ${type}(${args});`);
    return variable;
  }
  exports(map: Record<string, string>) {
    this.blank();
    for (const [k, v] of Object.entries(map)) this.body.push(`export const ${k} = ${v};`);
  }
  source(): string {
    return [...this.imports, "", ...this.body].join("\n").replace(/\n{3,}/g, "\n\n").trimEnd() + "\n";
  }
}
