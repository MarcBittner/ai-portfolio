import type { Catalog } from "../src/core/policy.ts";
import type { Caller } from "../src/core/ports.ts";

export const KEY = "k".repeat(64);
export const marina: Caller = { id: "harborline", name: "Harborline Marina Software", platformId: 2, merchantIds: null, twin: "twin_harborline" };
export const oneMerchant: Caller = { ...marina, id: "pier9", merchantIds: [21], twin: "twin_pier9" };

const cols = (spec: string, unreadable: string[] = []) =>
  Object.fromEntries(
    spec.split(" ").map((s) => {
      const [name, type = "text"] = s.split(":") as [string, string?];
      return [name, { type: type === "int" ? "integer" : type, readable: !unreadable.includes(name) }];
    }),
  );
const fk = (...pairs: string[]) => pairs.map((p) => ({ column: p.split(">")[0]!, table: p.split(">")[1]! }));

export const catalog: Catalog = {
  tables: {
    platforms: { columns: cols("id:int name tax_id", ["tax_id"]), foreignKeys: [] },
    merchants: { columns: cols("id:int platform_id:int legal_name category state tax_id opened_on:date", ["tax_id"]), foreignKeys: fk("platform_id>platforms") },
    payers: { columns: cols("id:int merchant_id:int full_name email phone"), foreignKeys: fk("merchant_id>merchants") },
    payments: {
      columns: cols("id:int platform_id:int merchant_id:int payer_id:int amount_cents:int method status card_last4 memo created_at:timestamptz"),
      foreignKeys: fk("platform_id>platforms", "merchant_id>merchants", "payer_id>payers"),
    },
    payouts: {
      columns: cols("id:int platform_id:int merchant_id:int amount_cents:int status failure_reason bank_account account_holder arrival_on:date", ["bank_account"]),
      foreignKeys: fk("platform_id>platforms", "merchant_id>merchants"),
    },
    ach_returns: { columns: cols("id:int payment_id:int code returned_at:timestamptz"), foreignKeys: fk("payment_id>payments", "code>return_codes") },
    return_codes: { columns: cols("code meaning can_retry:boolean"), foreignKeys: [] },
    webhook_secrets: { columns: cols("id:int platform_id:int secret", ["id", "platform_id", "secret"]), foreignKeys: fk("platform_id>platforms") },
  },
};
