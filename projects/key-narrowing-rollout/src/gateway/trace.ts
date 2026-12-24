import { type Context, ROOT_CONTEXT, SpanStatusCode, trace } from "@opentelemetry/api";
import { BasicTracerProvider, type ReadableSpan, type SpanProcessor } from "@opentelemetry/sdk-trace-base";
import type { Span } from "./handle.ts";

export interface TraceView { id: string; at: number; ms: number; about: Record<string, unknown>; spans: { name: string; from: number; ms: number; about: Record<string, unknown> }[] }
const ms = (t: [number, number]) => t[0] * 1000 + t[1] / 1e6;

/** Keeps the last traces of each organisation in memory, for the page. */
class Recent implements SpanProcessor {
  private open = new Map<string, ReadableSpan[]>();
  private done = new Map<string, TraceView[]>();
  onStart() {}
  onEnd(s: ReadableSpan) {
    const id = s.spanContext().traceId, list = this.open.get(id) ?? [];
    list.push(s);
    if (s.parentSpanContext) { this.open.set(id, list); return; }
    this.open.delete(id);
    const start = ms(s.startTime), org = String(s.attributes.org ?? "");
    if (!org) return;
    const view: TraceView = {
      id, at: start, ms: ms(s.duration), about: s.attributes,
      spans: list.map((x) => ({ name: x.name, from: ms(x.startTime) - start, ms: ms(x.duration), about: x.attributes })).sort((a, b) => a.from - b.from),
    };
    this.done.set(org, [view, ...(this.done.get(org) ?? [])].slice(0, 12));
    if (this.done.size > 40) this.done.delete(this.done.keys().next().value!);
  }
  of(org: string) { return this.done.get(org) ?? []; }
  async forceFlush() {}
  async shutdown() {}
}

export function tracing(gateway: string) {
  const recent = new Recent();
  const tracer = new BasicTracerProvider({ spanProcessors: [recent] }).getTracer(gateway);
  return {
    recent: (org: string) => recent.of(org),
    start() {
      const root = tracer.startSpan("call", { attributes: { gateway } }, ROOT_CONTEXT);
      const inside: Context = trace.setSpan(ROOT_CONTEXT, root);
      const span: Span = (name, run, about) => {
        const s = tracer.startSpan(name, { attributes: about }, inside);
        const end = <T>(v: T) => { s.end(); return v; };
        try {
          const r = run();
          return r instanceof Promise ? (r.then(end, (e) => { s.setStatus({ code: SpanStatusCode.ERROR }); s.end(); throw e; }) as typeof r) : end(r);
        } catch (e) { s.setStatus({ code: SpanStatusCode.ERROR }); s.end(); throw e; }
      };
      return { id: root.spanContext().traceId, span, end: (about: Record<string, string | number>) => { root.setAttributes(about); root.end(); } };
    },
  };
}
