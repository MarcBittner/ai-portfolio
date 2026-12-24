import type { Copy, Delivery, Phase, Row, View } from "../shared/types.js";
import { STANDARD, fill, standardCopy } from "./ai.js";
import { DUE, LATE_EVENTS, LISTED_AT, MORNING_EVENTS, RETRY_AT, SEND_AT, listedMembers, type Event } from "./data.js";
import { SandboxProvider, ProviderTimeout, type Message } from "./provider.js";
import { clock, plan, type Member, type Verdict } from "./rules.js";

export class Conflict extends Error {}

const ET = "America/New_York";
const usd = (cents: number) => `$${(cents / 100).toFixed(2)}`;

export const zeroCounts = (): Record<string, number> =>
  ({ send_requests: 0, provider_timeouts: 0, accepted_with_receipt: 0, confirmed_by_lookup: 0, held_at_send: 0 });

export class Campaign {
  provider = new SandboxProvider();
  private members: Member[] = [];
  private events: Event[] = [];
  private verdicts = new Map<string, Verdict>();
  private delivery = new Map<string, Delivery>();
  private notes = new Map<string, string>();
  private phase: Phase = "queued";
  private now = SEND_AT;
  private copy = standardCopy("No AI model has been asked yet.");
  private blind: View["blindResend"] = null;
  private message = "";
  private metrics = zeroCounts();

  constructor(private readonly totals = zeroCounts()) {
    this.reset();
  }

  reset(): View {
    this.provider = new SandboxProvider();
    this.members = listedMembers();
    this.events = [];
    this.apply(MORNING_EVENTS);
    this.verdicts.clear();
    this.delivery.clear();
    this.notes.clear();
    this.phase = "queued";
    this.now = SEND_AT;
    this.copy = standardCopy("No AI model has been asked yet.");
    this.blind = null;
    this.message = "";
    this.metrics = zeroCounts();
    return this.view();
  }

  recheck(): View {
    this.requireQueued("A send has already started, so the recheck now happens inside the retry.");
    this.judge(this.members);
    this.message = "Checked against balances, STOP replies and local time as they are now. Nothing has been sent yet.";
    return this.view();
  }

  requireQueued(why: string): void {
    if (this.phase !== "queued") throw new Conflict(why);
  }

  setCopy(copy: Copy): View {
    this.requireQueued("The wording is locked once a send has started: a retry must send the same text.");
    this.copy = copy;
    this.message = copy.source === "model" ? "The AI model's wording is in place. It is shown below." : copy.checked;
    return this.view();
  }

  send(): View {
    this.requireQueued(this.phase === "unconfirmed"
      ? "The last send has no answer yet. A plain send could text people twice. Press Retry safely."
      : "This campaign is already sent. Press Reset sample data to run it again.");
    // Judged here again, whatever the screen showed: the list may be older than the last recheck.
    this.judge(this.members);
    const batch = this.batch(this.members.filter((m) => this.verdicts.get(m.id)!.send));
    this.count("send_requests");
    this.count("held_at_send", this.members.length - batch.length);
    const sending = this.members.filter((m) => this.verdicts.get(m.id)!.send);
    try {
      this.count("accepted_with_receipt", this.provider.sendBatch(batch));
    } catch (error) {
      if (!(error instanceof ProviderTimeout)) throw error;
      this.phase = "unconfirmed";
      this.count("provider_timeouts");
      for (const m of sending) this.delivery.set(m.id, "unknown");
      this.message = `The SMS provider timed out. We sent ${batch.length} texts and got no receipt, so we do not know which went out. (This stand-in provider loses its first answer on purpose.)`;
      this.apply(LATE_EVENTS);
      this.now = RETRY_AT;
      throw error;
    }
    for (const m of sending) this.delivery.set(m.id, "accepted");
    this.phase = "done";
    this.message = `The provider accepted ${batch.length} texts.`;
    return this.view();
  }

  retry(): View {
    if (this.phase !== "unconfirmed") throw new Conflict("There is no unanswered send to retry. The sample may have started again: press Recheck against live data.");
    const unknown = this.members.filter((m) => this.delivery.get(m.id) === "unknown");
    const receipts = new Set(unknown.filter((m) => this.provider.lookup(this.key(m))).map((m) => m.id));
    const rest = unknown.filter((m) => !receipts.has(m.id));
    this.blind ??= this.blindResend(unknown, receipts);

    for (const m of unknown.filter((u) => receipts.has(u.id))) {
      this.delivery.set(m.id, "accepted");
      const since = LATE_EVENTS.find((e) => e.id === m.id);
      this.notes.set(m.id, since
        ? `${since.what} after the text went out. It cannot be recalled.`
        : "The provider already had it. Not sent again.");
    }
    const current = plan(this.members, this.now);
    const stillOwed = rest.filter((m) => {
      const verdict = current[this.members.indexOf(m)];
      this.verdicts.set(m.id, verdict);
      this.delivery.set(m.id, "none");
      if (!verdict.send) this.notes.set(m.id, `${verdict.detail} during the outage. Not sent.`);
      return verdict.send;
    });
    this.count("send_requests");
    this.count("confirmed_by_lookup", receipts.size);
    this.count("held_at_send", rest.length - stillOwed.length);
    try {
      this.count("accepted_with_receipt", this.provider.sendBatch(this.batch(stillOwed)));
    } catch (error) {
      if (!(error instanceof ProviderTimeout)) throw error;
      // Back to unknown, or the next retry would skip these members and never text them.
      this.count("provider_timeouts");
      for (const m of stillOwed) this.delivery.set(m.id, "unknown");
      this.message = `The provider timed out again. ${stillOwed.length} texts still have no receipt. Press Retry safely once more.`;
      throw error;
    }
    for (const m of stillOwed) {
      this.delivery.set(m.id, "accepted");
      this.notes.set(m.id, "The provider did not have it. Sent on retry.");
    }
    this.phase = "done";
    this.message = `Of the ${unknown.length} unknown texts, the provider already had ${receipts.size}. ${stillOwed.length} were sent now and ${rest.length - stillOwed.length} held.`;
    return this.view();
  }

  view(): View {
    const checked = this.verdicts.size > 0;
    const judged = plan(this.members, this.now);
    const listed = listedMembers();
    const rows: Row[] = this.members.map((m, i) => ({
      id: m.id,
      phone: m.phone,
      city: m.city,
      localTime: clock(this.now, m.zone),
      listedCents: listed[i].balanceCents,
      nowCents: checked ? m.balanceCents : null,
      textsThisWeek: m.textsThisWeek,
      verdict: this.verdicts.get(m.id) ?? null,
      delivery: this.delivery.get(m.id) ?? "none",
      why: this.why(m, listed[i].balanceCents),
    }));
    const verdicts = [...this.verdicts.values()];
    const phones = this.provider.deliveries.map((d) => d.to);
    const sample = this.members[Math.max(0, judged.findIndex((v) => v.send))];
    return {
      phase: this.phase,
      checked,
      listedAt: clock(LISTED_AT, ET),
      now: clock(this.now, ET),
      rows,
      copy: { ...this.copy, preview: fill(this.copy.template, sample.balanceCents, DUE), previewFor: sample.id },
      counts: {
        listed: rows.length,
        send: verdicts.filter((v) => v.send).length,
        hold: verdicts.filter((v) => !v.send).length,
        wrongIfSentAsListed: judged.filter((v, i) => !v.send || v.amountCents !== listed[i].balanceCents).length,
        amountCorrected: judged.filter((v, i) => v.send && v.amountCents !== listed[i].balanceCents).length,
        accepted: rows.filter((r) => r.delivery === "accepted").length,
        secondTexts: phones.length - new Set(phones).size,
      },
      blindResend: this.blind,
      events: this.events.map(({ at, id, what }) => ({ at: clock(new Date(at), ET), id, what })),
      metrics: { ...this.metrics },
      message: this.message,
    };
  }

  private why(m: Member, listedCents: number): string {
    const verdict = this.verdicts.get(m.id);
    if (!verdict) return "Not rechecked yet";
    if (this.delivery.get(m.id) === "unknown") {
      const since = LATE_EVENTS.find((e) => e.id === m.id);
      return `No receipt.${since ? ` Since then: ${since.what}.` : ""}`;
    }
    const note = this.notes.get(m.id);
    if (note) return note;
    return verdict.send && verdict.amountCents !== listedCents
      ? `Owes, but the text must say ${usd(verdict.amountCents)}, not ${usd(listedCents)}` : verdict.detail;
  }

  /** What sending the same list again, with no lookup, keys or recheck, would have done. */
  private blindResend(unknown: Member[], receipts: Set<string>): View["blindResend"] {
    return {
      texts: unknown.length,
      secondTexts: receipts.size,
      alreadyRepaid: unknown.filter((m) => receipts.has(m.id) && m.balanceCents <= 0).length,
      toOptedOut: unknown.filter((m) => m.optedOut).length,
    };
  }

  private judge(members: Member[]): void {
    plan(members, this.now).forEach((v, i) => this.verdicts.set(members[i].id, v));
  }

  // Keyed by phone, not profile, so two profiles can never make two texts.
  private key(m: Member): string {
    return `repayment-due-1214:${m.phone}`;
  }

  private batch(members: Member[]): Message[] {
    return members.map((m) => ({
      key: this.key(m), to: m.phone, body: fill(this.copy.template || STANDARD, m.balanceCents, DUE),
    }));
  }

  private apply(events: Event[]): void {
    for (const event of events) {
      Object.assign(this.members.find((m) => m.id === event.id)!, event.change);
      this.events.push(event);
    }
  }

  private count(name: string, by = 1): void {
    this.metrics[name] += by;
    this.totals[name] += by;
  }
}
