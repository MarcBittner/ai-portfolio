import { Data, Effect, Schema } from "effect";
import { baseShift, UNIT_IDS } from "./domain.ts";
import { decide, DecisionRefused, plan, PRESETS, type PresetId, replay, type ShiftEvent } from "./engine.ts";
import { evaluate } from "./evals.ts";
import { buildMessages, checkModelAnswer, readWithRules } from "./note.ts";

const UnitId = Schema.Literal(...UNIT_IDS);
const Delta = Schema.Int.pipe(Schema.between(-30, 30));
const Change = Schema.Union(
  Schema.Struct({ type: Schema.Literal("census"), unit: UnitId, delta: Delta }),
  Schema.Struct({ type: Schema.Literal("one_to_one"), unit: UnitId, delta: Delta }),
  Schema.Struct({ type: Schema.Literal("call_out"), nurseId: Schema.String.pipe(Schema.maxLength(40)) }),
);
const Preset = Schema.Literal("balanced", "cost", "staff");
const Choice = {
  unit: UnitId,
  optionId: Schema.String.pipe(Schema.maxLength(80)),
  reason: Schema.String.pipe(Schema.maxLength(300)),
};
const Event = Schema.Union(
  Change,
  Schema.Struct({ type: Schema.Literal("decision"), preset: Preset, ...Choice }),
  Schema.Struct({ type: Schema.Literal("new_shift") }),
);
const Base = {
  changes: Schema.Array(Event).pipe(Schema.maxItems(100)),
  preset: Preset,
};
const PlanRequest = Schema.Struct(Base);
const DecideRequest = Schema.Struct({
  ...Base,
  ...Choice,
});
const NoteRequest = Schema.Struct({
  note: Schema.String.pipe(Schema.minLength(1), Schema.maxLength(600)),
  changes: Base.changes,
  useModel: Schema.Boolean,
});

class BadRequest extends Data.TaggedError("BadRequest")<{ detail: string }> {}
class Conflict extends Data.TaggedError("Conflict")<{ detail: string }> {}

const body = <A, I>(req: Request, schema: Schema.Schema<A, I>) =>
  Effect.tryPromise({ try: () => req.json(), catch: () => new BadRequest({ detail: "body is not JSON" }) }).pipe(
    Effect.flatMap(Schema.decodeUnknown(schema)),
    Effect.mapError(() => new BadRequest({ detail: "request does not match the expected shape" })),
  );

const rebuild = (events: readonly ShiftEvent[]) =>
  Effect.suspend(() => {
    try {
      return Effect.succeed(replay(baseShift(), events));
    } catch (e) {
      if (e instanceof DecisionRefused) return Effect.fail(new Conflict({ detail: e.message }));
      throw e;
    }
  });

const view = (events: readonly ShiftEvent[], preset: PresetId) =>
  rebuild(events).pipe(
    Effect.map(({ shift, log }) => ({ label: shift.label, units: plan(shift, preset), nurses: shift.nurses, presets: PRESETS, log })),
  );

class ModelDown extends Data.TaggedError("ModelDown")<{ why: string }> {}

const modelName = (label: string): string =>
  /qwen2\.5-3b/i.test(label) ? "a small language model (Qwen 2.5 3B)" : "a language model";

const askModel = (note: string, visitor: string) =>
  Effect.tryPromise({
    try: async (signal) => {
      const url = process.env.LLM_GATEWAY_URL;
      if (!url) throw new Error("no model gateway configured");
      const r = await fetch(`${url.replace(/\/$/, "")}/v1/chat/completions`, {
        method: "POST",
        signal,
        headers: { "content-type": "application/json", "x-visitor-id": visitor },
        body: JSON.stringify({ messages: buildMessages(note), max_tokens: 80, temperature: 0 }),
      });
      if (!r.ok) throw new Error(r.status === 429 ? "daily model limit reached" : `gateway error ${r.status}`);
      const d: any = await r.json();
      return { text: String(d.choices[0].message.content), label: String(d.x_label ?? "") };
    },
    catch: (e) => new ModelDown({ why: e instanceof Error ? e.message : "unreachable" }),
  }).pipe(
    Effect.timeoutFail({ duration: "60 seconds", onTimeout: () => new ModelDown({ why: "model timed out" }) }),
  );

const readNote = (req: Request) =>
  Effect.gen(function* () {
    const { note, changes, useModel } = yield* body(req, NoteRequest);
    const { shift } = yield* rebuild(changes);
    const offline = (message: string) => ({ ...readWithRules(note, shift), source: "rules", message });
    if (!useModel) return offline("Read by the built-in rules.");
    return yield* askModel(note, req.headers.get("x-forwarded-for") ?? "").pipe(
      Effect.map((a) => ({
        ...checkModelAnswer(a.text, note, shift),
        source: "model",
        message: `Read by ${modelName(a.label)}, then checked by code.`,
      })),
      Effect.catchTag("ModelDown", (e) => Effect.succeed(offline(`Model not used (${e.why}). Read by the built-in rules.`))),
    );
  });

let evalCache: ReturnType<typeof evaluate> | undefined;

const route = (req: Request, path: string): Effect.Effect<unknown, BadRequest | Conflict> | null => {
  if (req.method === "GET" && path === "/health") return Effect.succeed({ status: "ok", gateway: !!process.env.LLM_GATEWAY_URL });
  if (req.method === "GET" && path === "/api/eval") return Effect.sync(() => (evalCache ??= evaluate()));
  if (req.method !== "POST") return null;
  if (path === "/api/plan") return body(req, PlanRequest).pipe(Effect.flatMap((b) => view(b.changes, b.preset)));
  if (path === "/api/decide")
    return body(req, DecideRequest).pipe(
      Effect.flatMap((b) => rebuild(b.changes).pipe(Effect.map(({ shift }) => decide(shift, b.preset, b.unit, b.optionId, b.reason)))),
    );
  if (path === "/api/note") return readNote(req);
  return null;
};

const STATIC: Record<string, string> = {
  "/": "web/index.html",
  "/styles.css": "web/styles.css",
  "/app.js": "dist/app.js",
};

export async function handle(req: Request): Promise<Response> {
  const path = new URL(req.url).pathname;
  const file = STATIC[path];
  if (req.method === "GET" && file) return new Response(Bun.file(new URL(`../${file}`, import.meta.url)), { headers: { "cache-control": "no-cache" } });
  const effect = route(req, path);
  if (!effect) return Response.json({ detail: "not found" }, { status: 404 });
  return Effect.runPromise(
    effect.pipe(
      Effect.map((data) => Response.json(data)),
      Effect.catchTag("BadRequest", (e) => Effect.succeed(Response.json({ detail: e.detail }, { status: 400 }))),
      Effect.catchTag("Conflict", (e) => Effect.succeed(Response.json({ detail: e.detail }, { status: 409 }))),
    ),
  );
}

if (import.meta.main) {
  const port = Number(process.env.PORT ?? 8080);
  Bun.serve({ port, fetch: handle, idleTimeout: 90, maxRequestBodySize: 131_072 });
  console.log(`listening on ${port}`);
}
