import { writeFileSync } from "node:fs";
import { toMarkdown } from "./backlog.js";
import { seed } from "./seed.js";

writeFileSync("BACKLOG.md", toMarkdown(seed()));
