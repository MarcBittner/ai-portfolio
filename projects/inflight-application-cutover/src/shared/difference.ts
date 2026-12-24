import type { OldApplication } from "./model";

const show = (value: unknown): string => {
  if (value === 0 || value === "" || value === null || value === undefined) return "not given";
  if (typeof value === "object") return "given";
  return typeof value === "boolean" ? (value ? "yes" : "no") : String(value);
};

const FIELDS = { legal_name: "Legal name", tax_id: "Tax ID", entity_type: "Kind of company", address: "Address", status: "Status" } as const;
const PERSON = {
  full_name: "name", title: "title", date_of_birth: "date of birth", home_address: "home address",
  is_owner: "owner", is_signer: "signer", ownership_percent: "share",
} as const;

/** What a customer changed between two saved revisions, in words. */
export function difference(before: OldApplication, after: OldApplication): string[] {
  const lines: string[] = [];
  const compare = (label: string, one: unknown, other: unknown, unit = "") => {
    if (JSON.stringify(one) === JSON.stringify(other)) return;
    const [from, to] = [show(one), show(other)];
    lines.push(from === to ? `${label} changed` : `${label}: ${from}${from === "not given" ? "" : unit} to ${to}${to === "not given" ? "" : unit}`);
  };
  for (const key of Object.keys(FIELDS) as (keyof typeof FIELDS)[]) compare(FIELDS[key], before[key], after[key]);
  for (const person of after.people) {
    const earlier = before.people.find((each) => each.id === person.id);
    if (!earlier) {
      lines.push(`${person.full_name} was added`);
      continue;
    }
    for (const key of Object.keys(PERSON) as (keyof typeof PERSON)[])
      compare(`${person.full_name}, ${PERSON[key]}`, earlier[key], person[key], key === "ownership_percent" ? "%" : "");
    compare(`${person.full_name}, identity check`, earlier.check?.status, person.check?.status);
  }
  for (const person of before.people) if (!after.people.some((each) => each.id === person.id)) lines.push(`${person.full_name} was removed`);
  compare("Agreement signature", before.agreement, after.agreement);
  return lines;
}
