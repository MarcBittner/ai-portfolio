import { readFileSync } from "node:fs";
import { join } from "node:path";
import { ROOT } from "@/pipeline/db.ts";
import { readRows, score } from "@/proof/evaluate.ts";
import { route } from "@/server/http.ts";

/** Runs the checker over the labelled lines, now. No stored result is shown. */
export const POST = route(async () => {
  const rows = readRows(readFileSync(join(ROOT, "eval/lines.csv"), "utf8"));
  const of = (set: string) => score(rows.filter((r) => r.set === set));
  const [holdout, stories, dev] = [of("holdout"), of("stories"), of("dev")];
  const slips = [...holdout.judged, ...stories.judged, ...dev.judged]
    .filter((j) => (j.label === "wrong" ? j.got.verdict === "right" || j.got.verdict === "words" : j.got.verdict === "wrong"))
    .map((j) => ({ id: j.id, set: j.set, line: j.line, context: j.context, label: j.label, got: j.got.verdict, reason: j.got.reason ?? "" }));
  return { holdout: holdout.score, stories: stories.score, dev: dev.score, slips };
});
