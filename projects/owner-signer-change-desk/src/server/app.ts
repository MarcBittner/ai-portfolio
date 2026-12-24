import { bodyParser } from "@koa/bodyparser";
import Router from "@koa/router";
import Koa from "koa";
import serve from "koa-static";
import { z } from "zod";
import { applyEdit, checkApplication, describeChange, EditError, editSchema, FIELD_LABEL, shorten } from "../shared/edits";
import { factSchema, stateSchema, type Proof, type State } from "../shared/model";
import { PARTNERS, type Partner } from "../shared/partners";
import { phaseOf } from "../shared/phase";
import { consequences, diffFacts, planFor, proofOf, sameFacts, type Task } from "../shared/plan";
import { sampleState } from "../shared/sample";
import { Store } from "./store";
import { IdentityVendor } from "./vendor";

class Refusal extends Error {
  constructor(readonly status: number, readonly code: string, message: string, readonly more: object = {}) {
    super(message);
  }
}

const by = z.string().trim().min(1).max(60).default("You");
const editBody = z.object({ edit: editSchema, by });
const signBody = z.object({ taskId: z.string().max(40), seen: z.array(factSchema).max(800) });
const checkBody = z.object({ taskId: z.string().max(40) });

const PROOFS_PER_TASK = 6;
const LOG_LINES = 12;

export function createApp({ webRoot, vendor = new IdentityVendor(), store = new Store() }: { webRoot?: string; vendor?: IdentityVendor; store?: Store } = {}) {
  const app = new Koa();
  const router = new Router();

  const parse = <T>(schema: z.ZodType<T>, value: unknown): T => {
    const r = schema.safeParse(value);
    if (r.success) return r.data;
    const i = r.error.issues[0];
    const field = String(i.path.findLast((p) => typeof p === "string") ?? "request");
    throw new Refusal(422, "invalid", `${FIELD_LABEL[field] ?? field}: ${i.message}`);
  };
  const target = (params: Record<string, string>): { key: string; partner: Partner } => {
    const partner = Object.hasOwn(PARTNERS, params.partner) ? PARTNERS[params.partner] : undefined;
    if (!partner) throw new Refusal(404, "no-partner", "This partner does not exist.");
    if (!/^[A-Za-z0-9-]{16,64}$/.test(params.sid)) throw new Refusal(422, "invalid", "The session id is not valid.");
    return { key: `${params.sid}/${partner.id}`, partner };
  };
  const load = (key: string): State => {
    const s = store.get(key);
    if (!s) throw new Refusal(404, "unknown-session", "The server no longer holds this application. Open it again in the browser it was started in.");
    return s;
  };
  const save = (key: string, state: State, next: Partial<State>, who: string, text: string) =>
    store.set(key, {
      ...state,
      ...next,
      rev: state.rev + 1,
      log: [{ at: new Date().toISOString(), by: who, text: text.slice(0, 1400) }, ...state.log].slice(0, LOG_LINES),
    });
  const withProof = (state: State, proof: Proof): Proof[] => {
    const same = state.proofs.filter((p) => p.taskId === proof.taskId && !sameFacts(p.facts, proof.facts));
    return [...state.proofs.filter((p) => p.taskId !== proof.taskId), ...same.slice(1 - PROOFS_PER_TASK), proof].slice(-400);
  };
  const taskOf = (state: State, partner: Partner, id: string, kinds: Task["kind"][]): Task => {
    const task = planFor(state, partner).tasks.find((t) => t.id === id && kinds.includes(t.kind));
    if (!task) throw new Refusal(409, "not-needed", "This step is no longer needed. The application has changed.", { state });
    if (task.missing.length) throw new Refusal(422, "missing", `Add first: ${task.missing.join(", ")}.`, { state });
    return task;
  };

  app.use(async (ctx, next) => {
    ctx.set("X-Content-Type-Options", "nosniff");
    ctx.set("Referrer-Policy", "no-referrer");
    ctx.set("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:");
    if (ctx.path.startsWith("/api/") || ctx.path === "/health") ctx.set("Cache-Control", "no-store");
    try {
      await next();
      if (ctx.path.startsWith("/api/") && ctx.status === 404 && !ctx.body) {
        ctx.status = 404;
        ctx.body = { error: "not-found", message: "There is nothing at this address." };
      }
    } catch (e) {
      if (e instanceof Refusal) {
        ctx.status = e.status;
        ctx.body = { error: e.code, message: e.message, ...e.more };
      } else if (e instanceof EditError) {
        ctx.status = e.conflicts.length ? 409 : 422;
        ctx.body = { error: e.conflicts.length ? "conflict" : "invalid", message: e.message, conflicts: e.conflicts };
      } else {
        const status = (e as { status?: number }).status;
        const known = status !== undefined && status >= 400 && status < 500;
        if (!known) console.error(e);
        ctx.status = known ? status : 500;
        ctx.body = { error: "bad-request", message: known ? "The request could not be read." : "Something went wrong. Nothing was saved." };
      }
    }
  });
  app.use(bodyParser({ enableTypes: ["json"], jsonLimit: "512kb" }));

  router.get("/health", (ctx) => {
    ctx.body = { status: "ok" };
  });

  const at = "/api/applications/:sid/:partner";
  router.get(at, (ctx) => {
    ctx.body = load(target(ctx.params).key);
  });

  router.put(at, (ctx) => {
    const { key, partner } = target(ctx.params);
    const held = store.get(key);
    const { state } = parse(z.object({ state: stateSchema.nullish() }), ctx.request.body ?? {});
    if (state && (!held || state.rev > held.rev)) {
      checkApplication(state.app);
      if (state.submitted) checkApplication(state.submitted.app);
      ctx.body = store.set(key, state);
    } else ctx.body = held ?? store.set(key, sampleState(partner, crypto.randomUUID()));
  });

  router.post(`${at}/reset`, (ctx) => {
    const { key, partner } = target(ctx.params);
    // Without the held version the new one would start at 1, and the browser's older copy would win.
    const rev = load(key).rev + 1;
    ctx.body = store.set(key, { ...sampleState(partner, crypto.randomUUID()), rev });
  });

  router.post(`${at}/edit`, (ctx) => {
    const { key, partner } = target(ctx.params);
    const { edit, by: who } = parse(editBody, ctx.request.body);
    const state = load(key);
    let app2;
    try {
      app2 = applyEdit(state.app, edit);
    } catch (e) {
      if (e instanceof EditError && e.conflicts.length) throw new Refusal(409, "conflict", e.message, { conflicts: e.conflicts, state });
      throw e;
    }
    const what = describeChange(state.app, app2);
    if (!what.length) {
      ctx.body = state;
      return;
    }
    const text = shorten(what);
    ctx.body = save(key, state, { app: app2, lastChange: { by: who, what: text, result: consequences(state, app2, partner) } }, who, text.join(". "));
  });

  router.post(`${at}/check`, async (ctx) => {
    const { key, partner } = target(ctx.params);
    const { taskId } = parse(checkBody, ctx.request.body);
    const asked = load(key);
    const task = taskOf(asked, partner, taskId, ["identity", "business"]);
    if (task.status === "done") {
      ctx.body = asked;
      return;
    }
    if (asked.attempts[taskId]?.result === "mismatch" && task.status === "failed")
      throw new Refusal(409, "same-facts", "Nothing changed since this check failed. The answer would be the same. Correct a detail first.", { state: asked });
    const verdict = await vendor.check(`${key}/${asked.epoch}/${taskId}`, task.facts);

    // The application may have moved on while the provider was working.
    const state = load(key);
    if (state.epoch !== asked.epoch) throw new Refusal(409, "reset", "The sample was reset while the check ran.", { state });
    const attempts = { ...state.attempts };
    if (!verdict) {
      const note = "The identity provider did not answer in time. Nothing is lost: trying again picks up the same check.";
      attempts[taskId] = { facts: task.facts, result: "timeout", note };
      throw new Refusal(424, "provider-timeout", note, { state: save(key, state, { attempts }, "Provider", `${task.title}: no answer in time`) });
    }
    if (!verdict.ok) {
      attempts[taskId] = { facts: task.facts, result: "mismatch", note: verdict.note };
      throw new Refusal(422, "mismatch", verdict.note, { state: save(key, state, { attempts }, "Provider", `${task.title}: no match`) });
    }
    delete attempts[taskId];
    const proofs = withProof(state, proofOf(task, new Date().toISOString(), verdict.ref));
    ctx.body = save(key, state, { attempts, proofs }, "Provider", `${task.title}: passed (${verdict.ref})`);
  });

  router.post(`${at}/sign`, (ctx) => {
    const { key, partner } = target(ctx.params);
    const { taskId, seen } = parse(signBody, ctx.request.body);
    const state = load(key);
    const task = taskOf(state, partner, taskId, ["certificate", "resolution", "agreement"]);
    if (!sameFacts(seen, task.facts))
      throw new Refusal(409, "changed", "This document changed after you opened it. Your signature was not taken.", { changes: diffFacts(seen, task.facts), state });
    if (task.status === "done") {
      ctx.body = state;
      return;
    }
    const signer = state.app.parties.find((p) => p.id === task.who)!.name;
    const proofs = withProof(state, proofOf(task, new Date().toISOString(), `sig-${crypto.randomUUID().slice(0, 8)}`));
    ctx.body = save(key, state, { proofs }, signer, `Signed: ${task.title}`);
  });

  router.post(`${at}/submit`, (ctx) => {
    const { key, partner } = target(ctx.params);
    const state = load(key);
    const phase = phaseOf(state);
    if (phase === "open") throw new Refusal(409, "no-change", "The account is open and nothing has changed since.", { state });
    const plan = planFor(state, partner);
    if (!plan.ready) {
      const open = [...plan.issues.map((i) => i.text), ...plan.tasks.filter((t) => t.status !== "done").map((t) => t.title)];
      throw new Refusal(409, "not-ready", `Not ready. Still open: ${open.join("; ")}`, { state });
    }
    ctx.body = save(key, state, { submitted: { app: state.app, at: new Date().toISOString() }, lastChange: null }, "You", phase === "applying" ? "Application submitted" : "Account change submitted");
  });

  router.post(`${at}/discard`, (ctx) => {
    const { key } = target(ctx.params);
    const state = load(key);
    if (phaseOf(state) !== "changing") throw new Refusal(409, "no-change", "There is no account change to discard.", { state });
    ctx.body = save(key, state, { app: state.submitted!.app, lastChange: null }, "You", "Account change discarded");
  });

  app.use(router.routes());
  if (webRoot) {
    app.use(async (ctx, next) => {
      if (ctx.path === "/sign") ctx.path = "/index.html";
      await next();
      if (ctx.status === 404 && ctx.method === "GET" && !ctx.path.startsWith("/api/") && !ctx.path.includes(".")) ctx.redirect("/");
    });
    app.use(serve(webRoot, { setHeaders: (res, path) => void res.setHeader("Cache-Control", path.includes("/assets/") ? "public, max-age=31536000, immutable" : "no-cache") }));
  }
  return app;
}
