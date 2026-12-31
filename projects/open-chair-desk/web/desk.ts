export type Chair = "hygiene" | "dentist";
export interface Slot { id: string; at: string; office: string; chair: Chair; minutes: number; cancelledBy: string; bookedBy?: string }
export interface Patient {
  id: string; name: string; visit: string; chair: Chair; minutes: number; value: number; office: string | "either";
  overdueMonths: number; waitingDays: number; smsOk: boolean; lastTextDays: number | null; insurance: "verified" | "not verified";
}
export interface Rules { minGapDays: number; managerAbove: number; managerForInsurance: boolean }
export type OfferStatus = "needs manager" | "draft" | "sent" | "booked" | "declined" | "no answer" | "with a person" | "closed";
export interface Offer { id: string; slotId: string; patientId: string; message: string; status: OfferStatus; needs: string[] }
export interface Entry { at: number; who: "Agent" | "Front desk" | "Manager" | "Patient"; what: string }
export interface State { slots: Slot[]; patients: Patient[]; rules: Rules; offers: Offer[]; log: Entry[]; error: string }
export type Action =
  | { type: "draft"; slotId: string; patientId: string }
  | { type: "approve"; offerId: string }
  | { type: "send"; offerId: string; message: string }
  | { type: "reply"; offerId: string; text: string }
  | { type: "expire"; offerId: string }
  | { type: "discard"; offerId: string }
  | { type: "staff"; offerId: string; book: boolean }
  | { type: "rules"; rules: Rules }
  | { type: "add"; name: string; visit: string; smsOk: boolean };

export const VISITS: Record<string, { chair: Chair; minutes: number; value: number }> = {
  "Cleaning": { chair: "hygiene", minutes: 60, value: 180 },
  "Cleaning and X-rays": { chair: "hygiene", minutes: 60, value: 260 },
  "Gum maintenance": { chair: "hygiene", minutes: 60, value: 320 },
  "Filling": { chair: "dentist", minutes: 45, value: 290 },
  "Crown preparation": { chair: "dentist", minutes: 90, value: 1350 },
  "Crown seat": { chair: "dentist", minutes: 30, value: 150 },
};

const person = (id: string, name: string, visit: string, more: Partial<Patient> = {}): Patient => ({
  id, name, visit, ...VISITS[visit]!, office: "either", overdueMonths: 0, waitingDays: 7, smsOk: true, lastTextDays: null, insurance: "verified", ...more,
});

export function initial(): State {
  return {
    slots: [
      { id: "s1", at: "11:00 AM", office: "Harbor St", chair: "hygiene", minutes: 60, cancelledBy: "Jordan P." },
      { id: "s2", at: "1:30 PM", office: "Hillcrest", chair: "dentist", minutes: 90, cancelledBy: "Sam R." },
      { id: "s3", at: "3:15 PM", office: "Harbor St", chair: "dentist", minutes: 45, cancelledBy: "Lee W." },
    ],
    patients: [
      person("p1", "Maya Ortiz", "Cleaning and X-rays", { overdueMonths: 8, waitingDays: 21 }),
      person("p2", "Devon Blake", "Cleaning", { overdueMonths: 5, waitingDays: 30 }),
      person("p3", "Priya Nair", "Gum maintenance", { overdueMonths: 3, waitingDays: 12, insurance: "not verified" }),
      person("p4", "Chris Hale", "Cleaning", { overdueMonths: 14, smsOk: false }),
      person("p5", "Ana Ruiz", "Cleaning", { overdueMonths: 11, lastTextDays: 1 }),
      person("p6", "Theo Grant", "Crown preparation", { waitingDays: 18, office: "Hillcrest" }),
      person("p7", "Nora Kim", "Filling", { waitingDays: 25 }),
      person("p8", "Omar Said", "Crown seat", { waitingDays: 9, office: "Harbor St" }),
      person("p9", "Bea Lowell", "Filling", { waitingDays: 4, insurance: "not verified" }),
    ],
    rules: { minGapDays: 3, managerAbove: 1000, managerForInsurance: true },
    offers: [],
    log: [{ at: 0, who: "Agent", what: "Three cancellations on today's schedule. Waitlist checked; nothing sent." }],
    error: "",
  };
}

export interface Ranked { patient: Patient; blocked: string[]; needs: string[]; why: string; score: number }

const open = (o: Offer) => ["needs manager", "draft", "sent", "with a person"].includes(o.status);

export function rank(s: State, slotId: string): Ranked[] {
  const slot = s.slots.find((x) => x.id === slotId)!;
  return s.patients.map((p) => {
    const blocked: string[] = [];
    if (s.slots.some((x) => x.bookedBy === p.id)) blocked.push("already booked today");
    if (p.chair !== slot.chair) blocked.push(`needs the ${p.chair} chair`);
    if (p.minutes > slot.minutes) blocked.push(`needs ${p.minutes} minutes, the opening is ${slot.minutes}`);
    if (p.office !== "either" && p.office !== slot.office) blocked.push(`only visits ${p.office}`);
    if (!p.smsOk) blocked.push("has not agreed to text messages");
    if (p.lastTextDays !== null && p.lastTextDays < s.rules.minGapDays)
      blocked.push(`texted ${p.lastTextDays === 0 ? "today" : p.lastTextDays + " day(s) ago"}, rule is ${s.rules.minGapDays} days between texts`);
    if (s.offers.some((o) => o.patientId === p.id && o.slotId === slotId && !open(o) && o.status !== "closed")) blocked.push("already asked about this opening");
    if (s.offers.some((o) => o.patientId === p.id && o.slotId !== slotId && open(o))) blocked.push("has an offer open for another time");
    const needs: string[] = [];
    if (p.value > s.rules.managerAbove) needs.push(`visit worth about $${p.value}, above $${s.rules.managerAbove}`);
    if (s.rules.managerForInsurance && p.insurance === "not verified") needs.push("insurance not verified");
    const score = Math.round((p.minutes / slot.minutes) * 50 + Math.min(p.overdueMonths, 12) * 3 + Math.min(p.waitingDays, 30));
    const why = `uses ${p.minutes} of ${slot.minutes} min · ${p.overdueMonths ? `${p.overdueMonths} months overdue` : "not overdue"} · waiting ${p.waitingDays} days`;
    return { patient: p, blocked, needs, why, score };
  }).sort((a, b) => Number(a.blocked.length > 0) - Number(b.blocked.length > 0) || b.score - a.score);
}

export type Reading = "yes" | "no" | "stop" | "unclear";

/** Only a whole-message match books or declines; anything else goes to a person. */
export function readReply(text: string): Reading {
  const t = text.toLowerCase().replace(/[^a-z ]+/g, " ").replace(/\s+/g, " ").trim();
  if (/^(stop|unsubscribe|stop texting me)$/.test(t)) return "stop";
  if (/\d|\?/.test(text)) return "unclear";
  if (/^(y|yes|yes please|yes book it|yes that works|ok yes|sure|sounds good)$/.test(t)) return "yes";
  if (/^(n|no|no thanks|no thank you|cant make it|can t make it|not today)$/.test(t)) return "no";
  return "unclear";
}

export function stats(s: State) {
  const booked = s.slots.filter((x) => x.bookedBy).map((x) => s.patients.find((p) => p.id === x.bookedBy)!);
  return {
    filled: booked.length, open: s.slots.length - booked.length,
    minutes: booked.reduce((n, p) => n + p.minutes, 0), value: booked.reduce((n, p) => n + p.value, 0),
    texts: s.log.filter((e) => e.what.startsWith("Text sent")).length,
  };
}

export function step(prev: State, a: Action): State {
  const s: State = structuredClone(prev);
  s.error = "";
  const say = (who: Entry["who"], what: string) => s.log.push({ at: s.log.length, who, what });
  const fail = (error: string): State => ({ ...prev, error });

  if (a.type === "rules") {
    const { minGapDays, managerAbove } = a.rules;
    if (!Number.isInteger(minGapDays) || minGapDays < 0 || minGapDays > 90) return fail("Days between texts: enter a whole number from 0 to 90.");
    if (!Number.isFinite(managerAbove) || managerAbove < 0) return fail("Manager approval above: enter a dollar amount of 0 or more.");
    s.rules = a.rules;
    // Drafts are checked against the new rules; texts already sent stand.
    for (const o of s.offers.filter((x) => x.status === "draft" || x.status === "needs manager")) o.status = "closed";
    say("Manager", `Rules changed: ${minGapDays} days between texts, approval above $${managerAbove}, unverified insurance ${a.rules.managerForInsurance ? "needs" : "does not need"} approval. Unsent drafts closed.`);
    return s;
  }
  if (a.type === "add") {
    const name = a.name.trim();
    if (!name || name.length > 40) return fail("Name: enter 1 to 40 characters.");
    const v = VISITS[a.visit];
    if (!v) return fail("Visit: choose one from the list.");
    s.patients.push(person(`p${s.patients.length + 1}`, name, a.visit, { waitingDays: 0, smsOk: a.smsOk }));
    say("Front desk", `Added ${name} to the waitlist for: ${a.visit.toLowerCase()}.`);
    return s;
  }
  if (a.type === "draft") {
    const slot = s.slots.find((x) => x.id === a.slotId);
    if (!slot) return fail("Opening: choose one from the list.");
    if (slot.bookedBy) return fail("This opening is already filled.");
    if (s.offers.some((o) => o.slotId === slot.id && open(o))) return fail("One offer at a time: finish the open offer for this time first.");
    const r = rank(s, slot.id).find((x) => x.patient.id === a.patientId);
    if (!r || r.blocked.length) return fail(`Not allowed: ${r ? r.blocked.join("; ") : "unknown patient"}.`);
    const first = r.patient.name.split(" ")[0];
    s.offers.push({
      id: `o${s.offers.length + 1}`, slotId: slot.id, patientId: r.patient.id, needs: r.needs,
      status: r.needs.length ? "needs manager" : "draft",
      message: `Hi ${first}, a time opened today at ${slot.at} at our ${slot.office} office. Reply YES to take it, or NO to keep your place on the list.`,
    });
    say("Agent", `Drafted a text to ${r.patient.name} for ${slot.at}.${r.needs.length ? ` Held for a manager: ${r.needs.join("; ")}.` : ""}`);
    return s;
  }

  const o = s.offers.find((x) => x.id === a.offerId);
  if (!o) return fail("That offer no longer exists.");
  const slot = s.slots.find((x) => x.id === o.slotId)!;
  const p = s.patients.find((x) => x.id === o.patientId)!;
  const book = (who: Entry["who"]) => {
    slot.bookedBy = p.id;
    o.status = "booked";
    say(who, `${p.name} booked into ${slot.at} at ${slot.office}.`);
  };

  if (a.type === "approve") {
    if (o.status !== "needs manager") return fail("This offer is not waiting for a manager.");
    o.status = "draft";
    say("Manager", `Approved the offer to ${p.name}.`);
  } else if (a.type === "send") {
    if (o.status !== "draft") return fail("Only an approved draft can be sent.");
    if (!a.message.includes(slot.at)) return fail(`Message: it must state the time, ${slot.at}.`);
    if (a.message.length > 320) return fail("Message: keep it to 320 characters or fewer.");
    o.message = a.message;
    o.status = "sent";
    p.lastTextDays = 0;
    say("Front desk", `Text sent to ${p.name}: "${o.message}"`);
  } else if (a.type === "discard") {
    if (o.status !== "draft" && o.status !== "needs manager") return fail("Only an unsent draft can be discarded.");
    o.status = "closed";
    say("Front desk", `Discarded the unsent text to ${p.name}.`);
  } else if (a.type === "expire") {
    if (o.status !== "sent") return fail("Only a sent text can time out.");
    o.status = "no answer";
    say("Agent", `No answer from ${p.name} in 30 minutes. The next person can be asked.`);
  } else if (a.type === "reply") {
    if (!a.text.trim()) return fail("Reply: type what the patient wrote.");
    if (["needs manager", "draft", "closed"].includes(o.status)) return fail("Nothing has been sent to this patient yet.");
    const reading = readReply(a.text);
    say("Patient", `${p.name}: "${a.text.trim().slice(0, 160)}"`);
    if (reading === "stop") {
      p.smsOk = false;
      if (open(o)) o.status = "declined";
      say("Agent", `${p.name} will get no more texts.`);
    } else if (slot.bookedBy && slot.bookedBy !== p.id) {
      say("Agent", `${slot.at} is already filled, so nothing was booked. Call ${p.name} about another time.`);
    } else if (o.status === "booked") {
      say("Agent", "Already booked. A second reply changes nothing; a person should read it.");
    } else if (reading === "yes" && o.status === "sent") {
      book("Agent");
    } else if (reading === "no" && o.status === "sent") {
      o.status = "declined";
      say("Agent", `${p.name} keeps their place on the waitlist.`);
    } else if (s.offers.some((x) => x !== o && x.slotId === slot.id && open(x))) {
      say("Agent", `Someone else is being asked about ${slot.at}, so nothing was booked. A person should call ${p.name}.`);
    } else {
      o.status = "with a person";
      say("Agent", "Not a plain yes or no, or it came late. Handed to the front desk; nothing booked.");
    }
  } else if (a.type === "staff") {
    if (o.status !== "with a person") return fail("This offer is not waiting for the front desk.");
    if (a.book) book("Front desk");
    else {
      o.status = "declined";
      say("Front desk", `Closed the offer to ${p.name}; they stay on the waitlist.`);
    }
  }
  return s;
}

export const TOUR: { text: string; target: string; actions: Action[] }[] = [
  { text: "A patient cancelled the 11:00 AM cleaning. The waitlist is already ranked, and each name shows why.", target: "s-who", actions: [] },
  { text: "The agent drafts a text to the best match. Nothing leaves until a person presses Send.", target: "s-offer", actions: [{ type: "draft", slotId: "s1", patientId: "p1" }] },
  { text: "The front desk sends it.", target: "s-offer", actions: [{ type: "send", offerId: "o1", message: "Hi Maya, a time opened today at 11:00 AM at our Harbor St office. Reply YES to take it, or NO to keep your place on the list." }] },
  { text: "No answer in 30 minutes. The next person is drafted and sent.", target: "s-offer", actions: [{ type: "expire", offerId: "o1" }, { type: "draft", slotId: "s1", patientId: "p2" }, { type: "send", offerId: "o2", message: "Hi Devon, a time opened today at 11:00 AM at our Harbor St office. Reply YES to take it, or NO to keep your place on the list." }] },
  { text: "The second patient says yes. A plain yes books the time.", target: "s-results", actions: [{ type: "reply", offerId: "o2", text: "Yes" }] },
  { text: "Then the first one answers yes, late. The time is not booked twice; the front desk is told to call.", target: "s-log", actions: [{ type: "reply", offerId: "o1", text: "Yes please" }] },
  { text: "Next opening: a crown preparation is worth more than the limit, so a manager must approve before it can be sent.", target: "s-offer", actions: [{ type: "draft", slotId: "s2", patientId: "p6" }] },
  { text: "That is the loop. Tap any reply button, change a rule below, or add your own waitlist entry.", target: "s-rules", actions: [] },
];

export const replay = (upTo: number): State => TOUR.slice(0, upTo + 1).flatMap((t) => t.actions).reduce(step, initial());
