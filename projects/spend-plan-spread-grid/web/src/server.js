import { findBreaks } from "./check.js";
import { readCommitments } from "./feed.js";
import { makePlan } from "./plan.js";

/**
 * @typedef {import("./plan.js").Plan} Plan
 * @typedef {{kind: "published"} | {kind: "stale", sameRun: boolean} | {kind: "refused", breaks: import("./check.js").Break[]}
 *   | {kind: "unknown"} | {kind: "failed", why: string}} Answer
 */

/** @param {string} path @param {RequestInit} [init] */
async function call(path, init) {
  try {
    return await fetch(path, { signal: AbortSignal.timeout(15000), ...init });
  } catch {
    throw new Error("The server did not answer.");
  }
}

/** Plan amounts come as JSON, held money as XML. They must belong to the same version. @param {string} id @returns {Promise<Plan>} */
export async function readPlan(id) {
  for (let attempt = 0; attempt < 3; attempt++) {
    const [planAnswer, feedAnswer] = await Promise.all([call(`/api/plans/${id}`), call(`/api/plans/${id}/commitments.xml`)]);
    if (!planAnswer.ok) throw new Error(`The plan did not load (${planAnswer.status}).`);
    if (!feedAnswer.ok) throw new Error(`The commitments feed did not load (${feedAnswer.status}).`);
    const plan = await planAnswer.json().catch(() => {
      throw new Error("The plan is not readable.");
    });
    const feed = readCommitments(await feedAnswer.text(), plan.lines.length);
    if (feed.epoch === plan.epoch && feed.revision === plan.revision)
      return makePlan({ ...plan, obligated: feed.obligated, committed: feed.committed });
  }
  throw new Error("The plan and the commitments feed keep reporting different versions.");
}

/** @param {string} id @param {Plan} plan @param {{analyst: string, note: string, draft: string, cells: [number, number, number][]}} body @returns {Promise<Answer>} */
export async function publish(id, plan, body) {
  let answer;
  try {
    answer = await call(`/api/plans/${id}/publish`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ epoch: plan.epoch, revision: plan.revision, ...body }),
    });
    if (answer.ok) return { kind: "published" };
    const reply = await answer.json();
    if (answer.status === 409) return { kind: "stale", sameRun: reply.same_run };
    if (answer.status === 422 && reply.breaks) return { kind: "refused", breaks: reply.breaks };
    if (answer.status < 500) return { kind: "failed", why: `The server did not accept the draft (${answer.status}).` };
  } catch {
    // No readable answer: the plan may have been published all the same.
  }
  return { kind: "unknown" };
}

/** @param {string} id @param {"reset" | "second-analyst"} action */
export async function act(id, action) {
  const answer = await call(`/api/plans/${id}/${action}`, { method: "POST" });
  if (!answer.ok) throw new Error((await answer.json().catch(() => ({}))).detail ?? `The server answered ${answer.status}.`);
}

/** The same steps for a visitor's own lines, which never leave the browser.
 * @param {Plan} plan @param {ArrayLike<number>} values @param {string} note @param {number} cells
 * @returns {{breaks: import("./check.js").Break[], plan: Plan}} */
export function publishLocally(plan, values, note, cells) {
  const breaks = findBreaks(plan, values);
  if (breaks.length) return { breaks, plan };
  const revision = plan.revision + 1;
  const history = [...plan.history, { revision, analyst: "You", note, cells }].slice(-30);
  return { breaks, plan: { ...plan, values: Array.from(values), revision, history } };
}
