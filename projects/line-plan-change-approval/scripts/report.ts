// Prints the scores of the saved answers for one set.
import { replay, type Recordings } from "../src/agent/recorded";
import { samplePlan } from "../src/domain/data";
import { score } from "../src/evals/score";
import { TASKS } from "../src/evals/tasks";
import saved from "../src/agent/recordings.json";

const total = { without: 0, with: 0 };
for (const task of TASKS.filter((t) => t.set === process.argv[2])) {
  for (const sentence of [false, true]) {
    const run = replay(saved as Recordings, samplePlan(), task.text, sentence);
    if (!run) { console.log(task.id, "not recorded"); continue; }
    const s = score(task, run.proposals);
    if (s.right) total[sentence ? "with" : "without"]++;
    console.log(task.id, sentence ? "with" : "w/o ", s.right ? "RIGHT" : "WRONG", run.toolCalls, "calls", run.replies, "replies",
      run.finished ? "" : "UNFINISHED", s.why.join(" "), "|", run.proposals.map((p) => `${p.itemId} ${p.field} ${p.to}`).join(", "), "|", run.note.slice(0, 160));
  }
}
console.log(total);
