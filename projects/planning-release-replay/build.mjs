import { copyFileSync, readdirSync } from "node:fs";

for (const f of readdirSync("web")) copyFileSync(`web/${f}`, `dist/${f}`);
