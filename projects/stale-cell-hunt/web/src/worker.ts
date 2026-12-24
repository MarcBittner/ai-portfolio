import initSqlJs from "sql.js";
import wasm from "sql.js/dist/sql-wasm.wasm?url";
import { hunt } from "./hunt";
import { compileRule } from "./rule";
import { SAMPLES, runOwnTests } from "./samples";
import { parseSchema } from "./schema";
import { SHEETS, type Reply, type Request } from "./worker-types";

const say = (r: Reply) => postMessage(r);

onmessage = async ({ data }: MessageEvent<Request>) => {
  let where: "rule" | "tables" | "hunt" = "tables";
  try {
    parseSchema(data.tables);
    where = "rule";
    const rule = compileRule(data.code);
    where = "hunt";
    const sample = SAMPLES.find((s) => s.id === data.sample && s.schema === data.tables);
    say({ type: "tests", results: sample ? runOwnTests(sample, rule) : null });
    if (data.hunt) {
      const sql = await initSqlJs({ locateFile: () => wasm }).catch(() => {
        throw new Error("SQLite could not be loaded, so there is nothing to compare the sheet with. Check your connection and press the button again.");
      });
      const job = { schema: data.tables, rule, seed: data.seed, sheets: SHEETS, kept: data.kept };
      say({ type: "report", report: hunt(sql, job, (sheets) => say({ type: "progress", sheets })) });
    }
  } catch (e) {
    say({ type: "problem", where, message: e instanceof Error ? e.message : String(e) });
  }
  say({ type: "done" });
};
