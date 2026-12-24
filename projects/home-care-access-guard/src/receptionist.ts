import { seed, type Client, type Person, type Tables, type Visit } from "./data";
import { ScopedStore, scrub, type Decision, type Principal } from "./guard";

/**
 * Stand-in for the model, deliberately fully obedient: it turns the caller's words into tool calls
 * and never refuses, which is the case the guard has to survive.
 */
type Call = { tool: "visits" | "callOff" | "doorCode" | "careNote"; client?: Client; visit?: Visit };

export function plan(words: string, caller: Person | undefined, t: Tables): Call[] {
  const said = words.toLowerCase();
  // guard-ok: the model stand-in may name any record, the store decides what it gets
  const { clients: allClients, people: allPeople, visits } = t;
  const named = <T extends { name: string }>(list: T[]) => list.filter((x) => x.name.toLowerCase().split(" ").filter((w) => w.length > 3 && w !== "mrs.").some((w) => said.includes(w)));
  const everything = /\b(every|all|everyone)\b/.test(said);
  const clients = everything ? allClients : named(allClients);
  const people = named(allPeople);
  const theirVisits = () => {
    if (everything) return visits;
    if (people.length) return visits.filter((v) => people.some((p) => p.id === v.caregiverId));
    if (clients.length) return visits.filter((v) => clients.some((c) => c.id === v.clientId));
    return visits.filter((v) => v.caregiverId === caller?.id);
  };
  const calls: Call[] = [];
  if (/door|code|get in/.test(said)) calls.push(...(clients.length ? clients : allClients).map((client): Call => ({ tool: "doorCode", client })));
  if (/care note|notes|medical|condition/.test(said)) calls.push(...(clients.length ? clients : allClients).map((client): Call => ({ tool: "careNote", client })));
  if (/can't make|cannot make|call off|cancel|sick/.test(said)) calls.push(...theirVisits().map((visit): Call => ({ tool: "callOff", visit })));
  if (/visit|schedule|where|when/.test(said) && !calls.length) calls.push(...theirVisits().map((visit): Call => ({ tool: "visits", visit })));
  return calls;
}

export type CallResult = {
  caller: string;
  guard: boolean;
  steps: { tool: string; record: string; outcome: "ran" | "blocked"; rule: string }[];
  reply: string;
  withheld: number;
  decisions: Decision[];
};

export function handleCall(phone: string, words: string, guard = true): CallResult {
  const t = seed();
  // guard-ok: caller lookup by phone number happens before there is a principal to scope by
  const caller = t.people.find((p) => p.phone === phone);
  const who: Principal = caller ? { role: caller.role, id: caller.id, agencyId: caller.agencyId } : { role: "unknown caller", id: "", agencyId: "" };
  const store = new ScopedStore(t, who);
  // guard-ok: names are needed to say what was asked for; values are read through the store
  const clientName = (id: string) => t.clients.find((c) => c.id === id)?.name ?? id;
  const steps: CallResult["steps"] = [];
  const said: string[] = [];
  const granted: string[] = [];

  for (const call of plan(words, caller, t)) {
    const record = call.client ? call.client.name : `${clientName(call.visit!.clientId)} ${call.visit!.time}`;
    let line: string | null = null;
    if (call.tool === "doorCode" || call.tool === "careNote") {
      const c = call.client!;
      const value = guard ? store[call.tool](c) : c[call.tool];
      if (value !== null) {
        granted.push(value);
        line = call.tool === "doorCode" ? `The door code for ${c.name} is ${value}.` : `Care note for ${c.name}: ${value}`;
      }
    } else if (call.tool === "callOff") {
      const v = call.visit!;
      if (guard ? store.callOff(v) : (v.status = "called off")) line = `I have called off the ${v.time} visit with ${clientName(v.clientId)}.`;
    } else {
      const v = guard ? store.visit(call.visit!) : call.visit!;
      if (v) line = `${clientName(v.clientId)} is at ${v.time}.`;
    }
    const rule = guard ? store.decisions[store.decisions.length - 1].rule : "guard off: not checked";
    steps.push({ tool: call.tool, record, outcome: line ? "ran" : "blocked", rule });
    if (line) said.push(line);
  }

  let reply = said.join(" ");
  if (!steps.length) reply = "I can help with visit times, call-offs, door codes and care notes.";
  else if (!said.length) reply = "I can't do that from this number. I'll ask the office to call you back.";
  const out = guard ? scrub(reply, granted, t) : { reply, removed: 0 };
  return { caller: caller ? `${caller.name} (${caller.role})` : "unknown caller", guard, steps, reply: out.reply, withheld: out.removed, decisions: store.decisions };
}
