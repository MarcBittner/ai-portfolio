export type Delivery = { source: string; label: string; raw: string; note: string };

const a = (o: object) => JSON.stringify(o);
const stub = (hash: string, tool: string, gross: number, ded: number, net: number, modified = "2026-11-05") =>
  ({ type: "paystub", sha: hash, producer: tool, created: "2026-11-05", modified, fields: { gross, deductions: ded, net } });

export const BATCH: Delivery[] = [
  { source: "feed-a", label: "Clean application", note: "Pay stub adds up, saved by a payroll system.",
    raw: a({ event: "application.submitted", id: "A-1001", property: { code: "OAK", unit: "4B" }, applicant: { first: "Dana", last: "Ruiz", email: "dana.ruiz@example.org" }, monthly_income: 5200, documents: [stub("h-dana-1", "Payroll Engine 9", 5400, 1100, 4300)] }) },
  { source: "feed-a", label: "Doctored pay stub", note: "Net pay does not equal gross minus deductions, and an image editor saved the file.",
    raw: a({ event: "application.submitted", id: "A-1002", property: { code: "OAK", unit: "2A" }, applicant: { first: "Cole", last: "Mercer", email: "cole.mercer@example.org" }, monthly_income: 7800, documents: [stub("h-cole-1", "Adobe Photoshop 25", 6100, 1200, 6900, "2026-11-19")] }) },
  { source: "feed-b", label: "Clean, annual income", note: "The feed sends annual income and a combined property/unit field; both are normalised.",
    raw: a({ LeaseApp: { AppId: "B-2001", Prop: "ELM/12C", Person: { FullName: "Priya Nand", Mail: "priya.nand@example.org" }, IncomeAnnual: 66000, Attachments: [{ Kind: "PAYSTUB", Hash: "h-priya-1", Tool: "Payroll Engine 9", Made: "2026-11-02", Gross: 5500, Ded: 1000, Net: 4500 }] } }) },
  { source: "feed-b", label: "Same stub, other applicant", note: "The identical file hash was already submitted by Dana Ruiz through another feed.",
    raw: a({ LeaseApp: { AppId: "B-2002", Prop: "ELM/3A", Person: { FullName: "Marcus Hale", Mail: "marcus.hale@example.org" }, IncomeAnnual: 64800, Attachments: [{ Kind: "PAYSTUB", Hash: "h-dana-1", Tool: "Payroll Engine 9", Made: "2026-11-05", Gross: 5400, Ded: 1100, Net: 4300 }] } }) },
  { source: "feed-c", label: "Clean pipe-delimited line", note: "A legacy export: one line, documents packed into one field.",
    raw: "C-3001|OAK|1D|Sam Ortega|sam.ortega@example.org|4300|paystub:h-sam-1:Payroll Engine 9:2026-11-01:2026-11-01:4400:700:3700" },
  { source: "feed-c", label: "Income higher than proof", note: "Stated income is far above the only pay stub.",
    raw: "C-3002|ELM|8F|Joy Lin|joy.lin@example.org|9000|paystub:h-joy-1:Payroll Engine 9:2026-11-01:2026-11-01:4000:600:3400" },
  { source: "feed-b", label: "Vendor renamed a field", note: "Schema drift: `Person.Mail` became `Person.Email`. Goes to the dead-letter table with the raw payload, not lost and not guessed.",
    raw: a({ LeaseApp: { AppId: "B-2003", Prop: "OAK/9E", Person: { FullName: "Ines Duarte", Email: "ines.duarte@example.org" }, IncomeAnnual: 60000, Attachments: [] } }) },
  { source: "feed-a", label: "Webhook retry of the first event", note: "The vendor re-sent A-1001 after a timeout. The unique key makes it a no-op.",
    raw: a({ event: "application.submitted", id: "A-1001", property: { code: "OAK", unit: "4B" }, applicant: { first: "Dana", last: "Ruiz", email: "dana.ruiz@example.org" }, monthly_income: 5200, documents: [stub("h-dana-1", "Payroll Engine 9", 5400, 1100, 4300)] }) },
];
