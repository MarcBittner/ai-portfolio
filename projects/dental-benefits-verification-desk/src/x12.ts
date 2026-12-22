/** A readable subset of X12 270 (inquiry) and 271 (response): enough for dental benefits, not a certified 5010 translator. */

export type Inquiry = { trace: string; payerId: string; payerName: string; npi: string; memberId: string; lastName: string; firstName: string; dob: string; serviceDate: string };

export type Category = "preventive" | "basic" | "major";
export const SERVICE_TYPES: Record<string, Category> = { "41": "preventive", "25": "basic", "36": "major" };

export type Sourced<T> = { value: T; segment: number };

export type Benefits = {
  active: Sourced<boolean> | null;
  annualMax: Sourced<number> | null;
  annualRemaining: Sourced<number> | null;
  deductible: Sourced<number> | null;
  deductibleRemaining: Sourced<number> | null;
  /** Share the PLAN pays, in percent. The 271 carries the patient's share. */
  planPays: Partial<Record<Category, Sourced<number>>>;
  visitsPerYear: Partial<Record<Category, Sourced<number>>>;
  messages: Sourced<string>[];
  rejections: Sourced<string>[];
};

export function build270(q: Inquiry): string {
  const body = [
    "ST*270*0001*005010X279A1",
    `BHT*0022*13*${q.trace}`,
    "HL*1**20*1",
    `NM1*PR*2*${q.payerName}*****PI*${q.payerId}`,
    "HL*2*1*21*1",
    `NM1*1P*2*DENTAL PRACTICE*****XX*${q.npi}`,
    "HL*3*2*22*0",
    `NM1*IL*1*${q.lastName}*${q.firstName}****MI*${q.memberId}`,
    `DMG*D8*${q.dob.replaceAll("-", "")}`,
    `DTP*291*D8*${q.serviceDate.replaceAll("-", "")}`,
    "EQ*35",
  ];
  body.push(`SE*${body.length + 1}*0001`);
  return body.join("~\n") + "~";
}

export const segments = (raw: string) => raw.split("~").map((s) => s.trim()).filter(Boolean);

const money = (s: string | undefined) => (s && /^\d+(\.\d{1,2})?$/.test(s) ? Number(s) : null);

export function parse271(raw: string): Benefits {
  const out: Benefits = { active: null, annualMax: null, annualRemaining: null, deductible: null, deductibleRemaining: null, planPays: {}, visitsPerYear: {}, messages: [], rejections: [] };
  let lastCategory: Category | undefined;
  segments(raw).forEach((line, segment) => {
    const e = line.split("*");
    if (e[0] === "AAA") out.rejections.push({ value: e[3] ?? "unknown", segment });
    if (e[0] === "MSG" && e[1]) out.messages.push({ value: e.slice(1).join("*"), segment });
    if (e[0] === "HSD" && e[1] === "VS" && lastCategory) {
      const n = money(e[2]);
      if (n !== null) out.visitsPerYear[lastCategory] = { value: n, segment };
    }
    if (e[0] !== "EB") return;
    const [, code, , service, , , period, amount, percent] = e;
    lastCategory = SERVICE_TYPES[service ?? ""];
    const value = money(amount);
    if (code === "1") out.active = { value: true, segment };
    if (code === "6") out.active = { value: false, segment };
    if (code === "F" && value !== null && period === "23") out.annualMax = { value, segment };
    if (code === "F" && value !== null && period === "29") out.annualRemaining = { value, segment };
    if (code === "C" && value !== null && period === "23") out.deductible = { value, segment };
    if (code === "C" && value !== null && period === "29") out.deductibleRemaining = { value, segment };
    if (code === "A" && lastCategory && percent !== undefined && /^(0?\.\d+|0|1|\.\d+)$/.test(percent)) {
      out.planPays[lastCategory] = { value: Math.round((1 - Number(percent)) * 100), segment };
    }
  });
  return out;
}
