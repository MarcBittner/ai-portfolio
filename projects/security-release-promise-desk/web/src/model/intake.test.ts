import { describe, expect, it } from "vitest";
import { parseCsv, readPlan, toText, type Texts } from "./intake";
import { SAMPLE } from "./sample";

const errors = (over: Partial<Texts>) => {
  const r = readPlan({ ...SAMPLE, ...over });
  return "errors" in r ? r.errors : [];
};
const swap = (box: keyof Texts, from: string, to: string) => {
  expect(SAMPLE[box]).toContain(from);
  return errors({ [box]: SAMPLE[box].replace(from, to) });
};

describe("reading a plan", () => {
  it("reads the sample", () => {
    const r = readPlan(SAMPLE);
    if ("errors" in r) throw new Error(r.errors.join("\n"));
    expect([r.plan.people.length, r.plan.work.length]).toEqual([11, 13]);
    expect(r.plan.work[1]).toMatchObject({ id: "PKI-18", importDays: 8, fixed: true, delivery: "air-gapped" });
    expect(r.plan.rules).toMatchObject({ soakDays: 5, floor: 25, holidays: ["2027-01-18", "2027-02-15"] });
  });

  it("writes a plan back out as text that reads the same", () => {
    const r = readPlan(SAMPLE);
    if ("errors" in r) throw new Error("sample");
    expect(readPlan(toText(r.plan))).toEqual(r);
  });

  it("reads quotes, commas in quotes, Windows line ends, tabs from a spreadsheet", () => {
    expect(parseCsv('a,"b, ""c"""\r\nd,e\r\n')).toEqual([{ line: 1, cells: ["a", 'b, "c"'] }, { line: 2, cells: ["d", "e"] }]);
    const tabs = readPlan({ ...SAMPLE, people: SAMPLE.people.replaceAll(",", "\t") });
    expect("plan" in tabs).toBe(true);
  });

  it("names the box, the line and the problem", () => {
    expect(swap("work", "K8S-12,Operator survives a full region outage,Secrets,kubernetes,reliability,Secrets engineer 2,5", "K8S-12,Operator survives a full region outage,Secrets,kubernetes,reliability,Nobody,five")).toEqual([
      'Work, line 8: "days left" must be a whole number from 0 to 60, not "five".',
      'Work, line 8: the owner "Nobody" is not in the People box.',
    ]);
    expect(swap("work", "2027-02-10,no", "2027-02-30,no")[0]).toContain('"2027-02-30" is not a date');
    expect(swap("work", "PKI-22,Automatic", "PKI-18,Automatic")[0]).toContain('"PKI-18" is there twice');
    expect(swap("work", "air-gapped,8", "airgapped,8")[0]).toContain("cloud, self-hosted or air-gapped");
    expect(swap("work", "Certs,pki,feature,Certs senior", "Certs,signing,feature,Certs senior")[0]).toContain("does not write signing");
    expect(swap("people", "2027-02-15,\nSecrets senior 1", "2027-02-16,\nSecrets senior 1")[0]).toContain("is not a Monday");
    expect(swap("rules", "today,2027-01-11", "today,2027-01-10")[0]).toContain("not a working day");
    expect(swap("rules", "service: secret reads,99.99", "service: secret reads,100")[0]).toContain("between 90 and 99.999");
    expect(swap("rules", "coaching days,3,,", "coachng days,3,,")[0]).toContain('"coachng days" is not a rule');
  });

  it("finds a missing column and an empty box", () => {
    expect(errors({ people: "" })[0]).toBe("People: the box is empty.");
    expect(errors({ work: SAMPLE.work.replace("days left", "effort") })[0]).toBe('Work: the column "days left" is missing.');
  });

  it("finds work that waits for itself in a circle", () => {
    const work = SAMPLE.work.replace("secret reads,,Every", "secret reads,SEC-37,Every").replace("secret reads,,Payments", "secret reads,SEC-41,Payments");
    expect(errors({ work })[0]).toContain("wait for each other");
  });
});
