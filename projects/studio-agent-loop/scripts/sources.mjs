import { readdirSync, readFileSync, writeFileSync } from "node:fs";
const dir = new URL("../web/lib/attempts/", import.meta.url);
const names = readdirSync(dir).filter((f) => f.endsWith(".ts")).sort();
const body = names.map((f) => `  ${JSON.stringify(f.slice(0, -3))}: ${JSON.stringify(readFileSync(new URL(f, dir), "utf8"))},`).join("\n");
export const generated = `// Written by scripts/sources.mjs from web/lib/attempts.\nexport const SOURCES: Record<string, string> = {\n${body}\n};\n`;
if (process.argv[1]?.endsWith("sources.mjs")) writeFileSync(new URL("../web/lib/sources.gen.ts", import.meta.url), generated);
