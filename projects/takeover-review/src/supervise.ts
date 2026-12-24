import { count } from "./core/job.ts";
import type { Event } from "./core/review.ts";
import type { Job, Result, Step } from "./core/types.ts";

export type Message = Event | { type: "done"; result: Result } | { type: "error"; message: string };

/** A worker, in a browser or in Node. It can be ended from outside while Postgres is stuck. */
export interface Port {
  send(job: Job): void;
  listen(message: (message: Message) => void, ended: (reason: string) => void): void;
  stop(): void;
}

export const LIMIT_MS = 20_000;
const START_MS = 120_000; // the first start may have to fetch Postgres over a slow line
export const START = "Start Postgres";

/** Runs a review in a worker. A stage that takes too long ends the worker, and what is known so far is kept. */
export function supervise(open: () => Port, job: Job, onEvent: (event: Event) => void = () => {}, limit = LIMIT_MS): Promise<Result> {
  return new Promise((resolve, reject) => {
    const port = open();
    let stage = START;
    let step: Step = { key: "", sql: "" };
    let last: Result | null = null;
    let timer: ReturnType<typeof setTimeout>;
    let over = false;
    const finish = (settle: () => void): void => {
      if (over) return;
      over = true;
      clearTimeout(timer);
      port.stop();
      settle();
    };
    const stop = (reason: string): void => finish(() => {
      if (!last) return reject(new Error(`${stage}: ${reason}`));
      last.stopped = { ...step, stage, reason };
      count(last);
      resolve(last);
    });
    const arm = (ms: number): void => {
      clearTimeout(timer);
      timer = setTimeout(() => stop(`This did not finish within ${Math.round(ms / 1000)} seconds.`), ms);
    };
    port.listen((message) => {
      if (over) return;
      if (message.type === "done") return finish(() => resolve(message.result));
      if (message.type === "error") return finish(() => reject(new Error(message.message)));
      if (message.type === "stage") { stage = message.label; arm(stage === START ? START_MS : limit); }
      if (message.type === "step") step = message.step;
      if (message.type === "progress") last = message.result;
      onEvent(message);
    }, (reason) => stop(reason));
    arm(START_MS);
    port.send(job);
  });
}

/** The same job on a fresh database, minus the statement that hung or crashed. */
export function without(job: Job, stopped: Result["stopped"]): Job | null {
  if (!stopped || !/[:]/.test(stopped.key)) return null;
  const reason = `Left out by you: ${stopped.reason.replace(/^This/, "The statement")}`;
  return { ...job, options: { ...job.options, skip: { ...job.options.skip, [stopped.key]: reason } } };
}
