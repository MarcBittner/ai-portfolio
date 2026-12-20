import { buildSchema, graphql } from "graphql";
import type { CallRecord, World } from "./world.ts";

const schema = buildSchema(`
  type Call {
    id: ID!
    startedAt: String!
    channel: String!
    intent: String!
    outcome: String!
    durationSec: Int!
    petName: String
    handledBy: String!
    summary: String!
  }
  type OutcomeCount { outcome: String!, count: Int! }
  type Stats {
    total: Int!
    byOutcome: [OutcomeCount!]!
    handledByAiPct: Float!
    bookingRatePct: Float!
    avgDurationSec: Float!
  }
  type Query {
    stats(channel: String): Stats!
    calls(outcome: String, channel: String, intent: String, limit: Int = 8): [Call!]!
    call(id: ID!): Call
    missedBookings(limit: Int = 8): [Call!]!
  }
`);

function filtered(w: World, a: { channel?: string | null; outcome?: string | null; intent?: string | null }): CallRecord[] {
  return w.calls.filter((c) => (!a.channel || c.channel === a.channel) && (!a.outcome || c.outcome === a.outcome) && (!a.intent || c.intent === a.intent));
}

function root(w: World) {
  const newest = (xs: CallRecord[], n: number) => [...xs].sort((a, b) => b.startedAt.localeCompare(a.startedAt)).slice(0, Math.min(50, Math.max(1, n)));
  return {
    stats: (a: { channel?: string }) => {
      const cs = filtered(w, a);
      const counts = new Map<string, number>();
      for (const c of cs) counts.set(c.outcome, (counts.get(c.outcome) ?? 0) + 1);
      const booking = cs.filter((c) => c.intent === "book");
      const booked = booking.filter((c) => c.outcome === "booked" || c.outcome === "booking_queued").length;
      return {
        total: cs.length,
        byOutcome: [...counts].sort((x, y) => y[1] - x[1]).map(([outcome, count]) => ({ outcome, count })),
        handledByAiPct: cs.length ? Math.round((cs.filter((c) => c.handledBy === "ai").length / cs.length) * 1000) / 10 : 0,
        bookingRatePct: booking.length ? Math.round((booked / booking.length) * 1000) / 10 : 0,
        avgDurationSec: cs.length ? Math.round((cs.reduce((x, c) => x + c.durationSec, 0) / cs.length) * 10) / 10 : 0,
      };
    },
    calls: (a: { outcome?: string; channel?: string; intent?: string; limit: number }) => newest(filtered(w, a), a.limit),
    call: (a: { id: string }) => w.calls.find((c) => c.id === a.id) ?? null,
    missedBookings: (a: { limit: number }) => newest(w.calls.filter((c) => c.intent === "book" && (c.outcome === "abandoned" || c.outcome === "handoff")), a.limit),
  };
}

export async function runGraphql(w: World, query: string, variables?: Record<string, unknown>) {
  if (query.length > 4000) return { errors: [{ message: "query too long (4000 character limit)" }] };
  const r = await graphql({ schema, source: query, rootValue: root(w), variableValues: variables });
  return { data: r.data ?? null, errors: r.errors?.map((e) => ({ message: e.message })) };
}

export const PRESETS = [
  { label: "Outcome mix, last two weeks", query: "{\n  stats {\n    total\n    handledByAiPct\n    bookingRatePct\n    byOutcome { outcome count }\n  }\n}" },
  { label: "Booking requests that did not complete", query: "{\n  missedBookings(limit: 6) {\n    id\n    channel\n    petName\n    outcome\n    summary\n  }\n}" },
  { label: "Emergency escalations", query: "{\n  calls(outcome: \"escalated\", limit: 5) {\n    id\n    startedAt\n    channel\n    handledBy\n    summary\n  }\n}" },
  { label: "Stats for SMS only", query: "{\n  stats(channel: \"sms\") {\n    total\n    avgDurationSec\n    byOutcome { outcome count }\n  }\n}" },
  { label: "A query the schema rejects", query: "{\n  calls(limit: 3) {\n    id\n    callerPhone\n  }\n}" },
];
