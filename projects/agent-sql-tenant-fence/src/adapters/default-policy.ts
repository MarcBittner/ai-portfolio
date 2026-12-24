import type { Policy } from "../core/policy.ts";

/** payouts.account_holder is left out on purpose: it stands for a column a migration added and nobody classified. */
export const defaultPolicy: Policy = {
  tables: {
    platforms: { scope: { kind: "own", platform: "id", merchant: null }, columns: { id: "show", name: "show", tax_id: "hide" } },
    merchants: {
      scope: { kind: "own", platform: "platform_id", merchant: "id" },
      columns: { id: "show", platform_id: "show", legal_name: "show", category: "show", state: "show", tax_id: "hide", opened_on: "show" },
    },
    payers: {
      scope: { kind: "via", column: "merchant_id", table: "merchants" },
      columns: { id: "show", merchant_id: "show", full_name: "token", email: "token", phone: "hide" },
    },
    payments: {
      scope: { kind: "own", platform: "platform_id", merchant: "merchant_id" },
      columns: {
        id: "show", platform_id: "show", merchant_id: "show", payer_id: "show", amount_cents: "show", method: "show",
        status: "show", card_last4: "show", memo: "scrub", created_at: "show",
      },
    },
    payouts: {
      scope: { kind: "own", platform: "platform_id", merchant: "merchant_id" },
      columns: {
        id: "show", platform_id: "show", merchant_id: "show", amount_cents: "show", status: "show",
        failure_reason: "show", bank_account: "hide", arrival_on: "show",
      },
    },
    ach_returns: {
      scope: { kind: "via", column: "payment_id", table: "payments" },
      columns: { id: "show", payment_id: "show", code: "show", returned_at: "show" },
    },
    return_codes: { scope: { kind: "shared" }, columns: { code: "show", meaning: "show", can_retry: "show" } },
  },
};
