import { expect, it } from "vitest";
import { cell } from "./csv";
import { makePlan } from "./planner";
import { checkLog, readLog } from "./proof";
import { complete, fail, reopen, sampleLog, start } from "./run";
import { SAMPLES } from "./sample";
import { parseLocal, toLocal } from "./time";
import type { Run, Way } from "./types";

const FRIDAY = parseLocal("2026-03-06T17:00")!;
const stamp = (at: number) => toLocal(FRIDAY + at * 60000).replace("T", " ");

function finish(ways: Way[], notice: number, run: Run): Run {
  for (let i = 0; i < 50; i++) {
    const plan = makePlan(ways, 60, notice, run);
    if (!plan.steps.length) return run;
    run = complete(run, plan.steps[0], plan);
  }
  throw new Error("the run never ends");
}

it("runs to the end past a failure, then finds and closes the key the log shows open", () => {
  const ways = SAMPLES[0].ways;
  let plan = makePlan(ways, 60, 2880);
  let run = complete(start(plan), plan.steps[0], plan);
  plan = makePlan(ways, 60, 2880, run);
  expect(plan.steps[0].wayId).toBe("eligibility");
  run = fail(run, plan.steps[0]);
  plan = makePlan(ways, 60, 2880, run);
  expect(plan.steps[0].wayId).toBe("reminders");
  expect(plan.lastClose).toBe(53);
  run = finish(ways, 2880, run);
  expect(run.done.eligibility).toBe(53);

  const look = () => {
    const log = readLog(sampleLog(ways, run, stamp, cell), FRIDAY).rows;
    return { end: log[log.length - 1].at, ...checkLog(ways, run.done, run.forced, log) };
  };
  const first = look();
  const bad = first.verdicts.filter((v) => v.state !== "closed");
  expect(bad.map((v) => [v.wayId, v.state])).toEqual([["reminders", "used-after"]]);
  run = finish(ways, 2880, reopen(run, ways.find((w) => w.id === "reminders")!, bad[0].row!.at, first.end));
  expect(look().verdicts.every((v) => v.state === "closed")).toBe(true);
});

it("keeps a late handover on record after it is done", () => {
  const ways = SAMPLES[0].ways;
  const run = finish(ways, 0, start(makePlan(ways, 60, 0)));
  expect(run.late.map((l) => [l.wayId, l.from, l.to])).toEqual([["reminders", 17, 68]]);
  expect(makePlan(ways, 60, 0, run).losses.map((l) => l.wayId)).toEqual(["care"]);
});

it("ends the second sample with only the unseen laptop open", () => {
  const ways = SAMPLES[1].ways;
  const run = finish(ways, 0, start(makePlan(ways, 60, 0)));
  expect(makePlan(ways, 60, 0, run).unknown).toEqual(["laptop"]);
});
