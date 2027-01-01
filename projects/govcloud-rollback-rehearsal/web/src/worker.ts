import { PGlite } from "@electric-sql/pglite";
import { rehearse } from "./core/rehearse.ts";
import { checkProposal, proposeByRules, type Proposal } from "./core/rewrite.ts";
import { InputError, type Bundle } from "./core/types.ts";

export type Job =
  | { do: "rehearse"; bundle: Bundle }
  | { do: "rules"; bundle: Bundle }
  | { do: "check"; bundle: Bundle; proposal: Proposal; names: [string, string] };

const started = PGlite.create();
started.then(
  () => postMessage({ ready: true }),
  (e) => postMessage({ dead: String(e?.message ?? e) }),
);

let queue: Promise<unknown> = Promise.resolve();
onmessage = ({ data }: MessageEvent<{ id: number; job: Job }>) => {
  queue = queue.then(async () => {
    const { id, job } = data;
    try {
      const pg = await started;
      const value =
        job.do === "rehearse" ? await rehearse(pg, job.bundle)
        : job.do === "rules" ? await proposeByRules(pg, job.bundle)
        : await checkProposal(pg, job.bundle, job.proposal, job.names);
      postMessage({ id, value });
    } catch (e) {
      const known = e instanceof InputError;
      postMessage({ id, error: { message: (e as Error)?.message ?? String(e), file: known ? e.file : undefined, line: known ? e.line : undefined } });
    }
  });
};
