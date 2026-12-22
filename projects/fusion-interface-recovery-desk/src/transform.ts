import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import type { Mapped } from "./engine.js";
import type { Id } from "./interfaces.js";

const SaxonJS = createRequire(import.meta.url)("saxon-js");

export const ROOT = fileURLToPath(new URL("../..", import.meta.url));

export function transformXml(id: Id, xml: string): Mapped {
  const out = SaxonJS.transform({ stylesheetFileName: join(ROOT, "dist", "sef", `${id}.sef.json`), sourceText: xml, destination: "serialized" }, "sync");
  return JSON.parse(out.principalResult) as Mapped;
}

export const transformSample = (id: Id): Mapped => transformXml(id, readFileSync(join(ROOT, "sample", `${id}.xml`), "utf8"));
