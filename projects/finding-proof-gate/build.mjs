import { copyFileSync, readdirSync, writeFileSync } from "node:fs";
import { ENDPOINTS } from "./dist/target.js";
import { SYSTEM, prompt } from "./dist/agent.js";

for (const f of readdirSync("web")) copyFileSync(`web/${f}`, `dist/${f}`);
writeFileSync("dist/prompts.json", JSON.stringify(Object.fromEntries(ENDPOINTS.map((e) => [e.id, { system: SYSTEM, user: prompt(e) }]))));
