import { EVAL_SET } from "./evalset.ts";
import { tagByRules } from "./tagger.ts";
import { HOOKS, HOOK_LABEL } from "./taxonomy.ts";

export interface EvalRow {
  hook: string;
  total: number;
  right: number;
  wrong: number;
  abstained: number;
}

export function runEval(): EvalRow[] {
  return HOOKS.map((hook) => {
    const got = EVAL_SET.filter(([, want]) => want === hook).map(([line]) => tagByRules(line).tag);
    return {
      hook: HOOK_LABEL[hook],
      total: got.length,
      right: got.filter((t) => t === hook).length,
      wrong: got.filter((t) => t !== hook && t !== "unclear").length,
      abstained: got.filter((t) => t === "unclear").length,
    };
  });
}

if (process.argv[1]?.endsWith("eval.ts")) console.table(runEval());
