import type { OldApplication, OldPerson } from "../src/shared/model";
import { PARTNERS } from "../src/shared/partners";

export const [juniper, quayside] = PARTNERS as [(typeof PARTNERS)[0], (typeof PARTNERS)[0]];

export function person(id: string, more: Partial<OldPerson> = {}): OldPerson {
  const name = more.full_name ?? `Person ${id}`;
  return {
    id,
    full_name: name,
    email: `${id}@example.test`,
    title: "Manager",
    date_of_birth: "1980-02-03",
    home_address: "9 Elm Road, Albany, NY 12207",
    is_owner: true,
    is_signer: false,
    ownership_percent: 50,
    check: {
      reference: `chk-${id}`,
      status: "APPROVED",
      checked_name: name,
      checked_date_of_birth: "1980-02-03",
      checked_home_address: "9 Elm Road, Albany, NY 12207",
      finished_on: "2027-01-05",
    },
    ...more,
  };
}

/** Two verified owners at 50%, the first one signs, agreement not signed yet: one thing left on the old form. */
export function oldApp(more: Partial<OldApplication> = {}): OldApplication {
  return {
    id: "ba-1",
    partner: "juniper",
    revision: 4,
    status: "IN_PROGRESS",
    legal_name: "Test Co LLC",
    tax_id: "12-3456789",
    entity_type: "LLC",
    address: "18 Canal Street, Albany, NY 12207",
    people: [person("a", { is_signer: true }), person("b")],
    agreement: null,
    started_on: "2027-01-08",
    last_active_on: "2027-01-11",
    moved_to: "",
    ...more,
  };
}

export const signed = { version: "2026-04", signed_by: "a", signed_on: "2027-01-10", legal_name: "Test Co LLC" };
