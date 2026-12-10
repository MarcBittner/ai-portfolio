import type { PGlite } from "@electric-sql/pglite";
import { Chat, type Guards, type Message } from "./chat.ts";
import { resetDb } from "./db.ts";

export type Faults = { lostAck: boolean; reorder: boolean; offline: boolean; skewedClock: boolean; staleReceipt: boolean };
export const NO_FAULTS: Faults = { lostAck: false, reorder: false, offline: false, skewedClock: false, staleReceipt: false };

export const SCENARIOS = [
  { id: "bad-night", name: "Everything at once", blurb: "Lost replies, shuffled delivery, a phone in a tunnel, a wrong clock and a late read receipt.",
    faults: { lostAck: true, reorder: true, offline: true, skewedClock: true, staleReceipt: true } },
  { id: "lost-ack", name: "The reply gets lost", blurb: "The server saves a message, the answer never arrives, so the app sends it again.",
    faults: { ...NO_FAULTS, lostAck: true } },
  { id: "wrong-clock", name: "A phone has the wrong time", blurb: "One member's phone is two minutes slow.",
    faults: { ...NO_FAULTS, skewedClock: true } },
  { id: "tunnel", name: "A phone goes through a tunnel", blurb: "Some live deliveries never reach the device.",
    faults: { ...NO_FAULTS, offline: true } },
  { id: "two-devices", name: "Read on the tablet, then the phone catches up", blurb: "An old read receipt arrives after a newer one.",
    faults: { ...NO_FAULTS, staleReceipt: true } },
  { id: "calm", name: "A calm evening", blurb: "Nothing goes wrong on the network. Only the push rules differ: the naive version buzzes a phone that is already open.", faults: NO_FAULTS },
] as const;

const SCRIPT: [string, string][] = [
  ["Maya", "Are you going to the gallery opening on Friday?"],
  ["Theo", "Yes! Doors at seven."],
  ["Maya", "Want to get dinner first?"],
  ["Theo", "I know a good noodle place nearby."],
  ["Maya", "Perfect. 5:30?"],
  ["Theo", "5:30 works."],
  ["Maya", "Booked a table for two."],
  ["Maya", "See you there."],
];

const CONVERSATION = "maya-theo";
const READER = "Theo";

export type Check = { id: string; label: string; ok: boolean; detail: string };
export type Run = {
  screen: { seq: number; sender: string; body: string }[];
  stored: number;
  sent: number;
  unread: number;
  pushes: number;
  trace: string[];
  checks: Check[];
};

export function random(seed: number): () => number {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export async function simulate(db: PGlite, guards: Guards, faults: Faults, seed = 7): Promise<Run> {
  await resetDb(db);
  const chat = new Chat(db, guards);
  const rnd = random(seed);
  const trace: string[] = [];
  const device: Message[] = [];
  const inFlight: Message[] = [];
  let pushes = 0;
  let needless = 0;

  const receive = (m: Message) => {
    if (guards.serverOrder && device.some((d) => d.seq === m.seq)) return;
    device.push(m);
  };
  const catchUp = async () => {
    let have = 0;
    while (device.some((d) => d.seq === have + 1)) have++;
    const missing = (await chat.after(CONVERSATION, have)).filter((m) => !device.some((d) => d.seq === m.seq));
    if (missing.length) trace.push(`Theo's phone asks for everything after #${have} and gets ${missing.length}`);
    missing.forEach(receive);
  };

  for (const [i, [sender, body]] of SCRIPT.entries()) {
    const skew = faults.skewedClock && sender === "Maya" ? -120 : 0;
    const send = { conversation: CONVERSATION, sender, clientMsgId: `c${i}`, body, clientSentAt: 1000 + i * 20 + skew };
    const attempts = faults.lostAck && (i === 2 || i === 6 || (seed !== 7 && rnd() < 0.2)) ? 2 : 1;
    for (let a = 0; a < attempts; a++) {
      const { message, deduped } = await chat.send(send);
      if (a === 0) trace.push(`${sender} sends "${body}" and the server saves it as #${message.seq}`);
      else trace.push(deduped ? `retry of "${body}" recognised, same #${message.seq} returned` : `retry of "${body}" saved again as #${message.seq}`);
      if (a === 0 && attempts > 1) trace.push("the server's reply is lost; the app will retry");

      const tunnel = faults.offline && sender === "Maya" && (seed === 7 ? i === 4 || i === 6 : rnd() < 0.4);
      if (sender !== READER) {
        if (await chat.notify(CONVERSATION, READER, message, !tunnel)) {
          pushes++;
          if (!tunnel) needless++;
        }
      }
      if (tunnel) trace.push(`#${message.seq} never reaches Theo's phone (no signal)`);
      else if (faults.reorder && (seed === 7 ? i === 2 || i === 4 : rnd() < 0.3)) {
        inFlight.push(message);
        trace.push(`#${message.seq} is delayed on the way`);
      } else {
        receive(message);
        for (const late of inFlight.splice(0)) {
          trace.push(`#${late.seq} arrives late`);
          receive(late);
        }
      }
      if (guards.serverOrder) await catchUp();
    }
  }
  inFlight.splice(0).forEach(receive);
  if (guards.serverOrder) await catchUp();

  const all = (await chat.after(CONVERSATION, 0));
  const last = all.at(-1)!.seq;
  await chat.markRead(CONVERSATION, READER, last);
  trace.push(`Theo reads up to #${last} on his tablet`);
  if (faults.staleReceipt) {
    const now = await chat.markRead(CONVERSATION, READER, 3);
    trace.push(`a late receipt from his phone says "read up to #3"; read position is now #${now}`);
  }
  // The push queue is at-least-once: replay the last message to the notifier after it has been read.
  const lastFromOther = all.filter((m) => m.sender !== READER).at(-1)!;
  if (faults.staleReceipt || faults.lostAck) {
    if (await chat.notify(CONVERSATION, READER, lastFromOther, false)) {
      pushes++;
      needless++;
      trace.push(`the push queue redelivers a job and Theo is buzzed about a message he already read`);
    }
  }

  const screen = [...device].sort((a, b) => (guards.serverOrder ? a.seq - b.seq : a.client_sent_at - b.client_sent_at));
  const unread = await chat.unread(CONVERSATION, READER);
  const bodies = screen.map((m) => m.body);
  const intended = SCRIPT.map(([, b]) => b);
  const copies = all.length - new Set(all.map((m) => m.client_msg_id)).size;
  const missing = intended.filter((b) => !bodies.includes(b)).length;
  const firsts = [...new Set(bodies)];
  const inOrder = firsts.every((b, i) => i === 0 || intended.indexOf(firsts[i - 1]) < intended.indexOf(b));

  const checks: Check[] = [
    { id: "once", label: "Each message is stored once", ok: copies === 0,
      detail: copies ? `${copies} duplicate row(s) in the database` : `${all.length} rows for ${SCRIPT.length} messages` },
    { id: "complete", label: "The phone has every message", ok: missing === 0,
      detail: missing ? `${missing} message(s) never showed up` : "nothing missing" },
    { id: "order", label: "Replies appear after what they reply to", ok: inOrder,
      detail: inOrder ? "screen order matches the conversation" : "screen order is scrambled" },
    { id: "unread", label: "The unread badge is right", ok: unread === 0,
      detail: unread ? `badge says ${unread} unread after everything was read` : "0 unread" },
    { id: "push", label: "No needless or repeated push", ok: needless === 0,
      detail: needless ? `${pushes} push(es), ${needless} to a phone already showing the chat or about a message already read` : `${pushes} push(es), each one needed` },
  ];

  return {
    screen: screen.map((m) => ({ seq: m.seq, sender: m.sender, body: m.body })),
    stored: all.length,
    sent: SCRIPT.length,
    unread,
    pushes,
    trace,
    checks,
  };
}
