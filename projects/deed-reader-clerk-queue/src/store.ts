import { check, repairParcel, THRESHOLD } from "./check";
import { Chat, parseModel, SYSTEM } from "./llm";
import { readWithRules } from "./rules";
import { ROLL } from "./samples";
import { Field, LABEL, Parcel, Transfer, Values } from "./types";

export class Refused extends Error {
  constructor(message: string, readonly status = 422) {
    super(message);
  }
}

export class Office {
  roll: Parcel[] = ROLL.map((p) => ({ ...p }));
  transfers: Transfer[] = [];
  private seq = 0;

  constructor(private chat: Chat) {}

  async read(title: string, text: string, useModel: boolean, visitor: string): Promise<Transfer> {
    const rules = readWithRules(text);
    let model: Values | null = null;
    let reader = "Read by rules (no model call).";
    if (useModel) {
      try {
        const r = await this.chat(SYSTEM, text, visitor);
        model = parseModel(r.text);
        reader = `Read by rules and by a model (${r.tier}${r.label ? `: ${r.label}` : ""}); code compared the two.`;
      } catch (e) {
        reader = `No usable model answer (${(e as Error).message}). Read by rules only.`;
      }
    }
    const t: Transfer = { id: `T-${++this.seq}`, title, text, reader, decision: null, ...check(text, rules, model, this.roll) };
    this.transfers.unshift(t);
    this.transfers.length = Math.min(this.transfers.length, 30);
    return t;
  }

  decide(id: string, action: "approve" | "return", values: Values, confirmed: Field[], note: string): Transfer {
    const t = this.transfers.find((x) => x.id === id);
    if (!t) throw new Refused("That transfer is no longer in the queue.", 404);
    if (t.decision) throw new Refused("Already decided.", 409);
    if (action === "return") {
      t.decision = { action: "returned", note: note || "Returned to the filer.", changed: [] };
      return t;
    }
    const changed: Field[] = [];
    const final: Values = {};
    for (const f of t.fields) {
      const typed = values[f.field]?.trim();
      if (typed && typed !== f.value) changed.push(f.field);
      final[f.field] = typed || f.value || undefined;
      if (f.confidence < THRESHOLD && !changed.includes(f.field) && !confirmed.includes(f.field))
        throw new Refused(`Check "${LABEL[f.field]}" first: correct it or tick it as confirmed.`);
    }
    const record = this.roll.find((p) => p.parcelId === final.parcelId);
    if (!record) {
      const hint = final.parcelId ? repairParcel(final.parcelId) : "";
      throw new Refused(`No parcel "${final.parcelId ?? ""}" on the tax roll${hint && hint !== final.parcelId ? `. Did you mean ${hint}?` : "."}`);
    }
    if (!final.grantee) throw new Refused("A new owner is required.");
    record.owner = t.flags.length ? `${record.owner} and ${final.grantee} (shared interest)` : final.grantee;
    t.decision = { action: "approved", note: note || `Tax roll updated for parcel ${record.parcelId}.`, changed };
    return t;
  }

  stats() {
    const waiting = this.transfers.filter((t) => !t.decision);
    return {
      read: this.transfers.length,
      ready: waiting.filter((t) => t.status === "ready").length,
      review: waiting.filter((t) => t.status === "review").length,
      approved: this.transfers.filter((t) => t.decision?.action === "approved").length,
      returned: this.transfers.filter((t) => t.decision?.action === "returned").length,
    };
  }

  reset() {
    this.roll = ROLL.map((p) => ({ ...p }));
    this.transfers = [];
  }
}
