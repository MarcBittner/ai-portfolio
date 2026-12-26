import { describe, expect, it } from "vitest";
import { readPlan, writePlan, type Tables } from "./csv";
import { SAMPLE_CSV, samplePlan } from "./sample";

const read = (over: Partial<Tables>, monday = "2027-01-04") => readPlan({ ...SAMPLE_CSV, ...over }, monday, 52);

describe("the visitor's own data", () => {
  it("comes back the same after writing and reading", () => {
    const plan = samplePlan();
    plan.people[1].leaves = 9;
    plan.commitments[0].name = 'Kit, "large"';
    expect(readPlan(writePlan(plan), plan.monday, plan.targetWeek)).toEqual({ plan, errors: [] });
  });
  it("takes rows pasted from a spreadsheet, in another column order", () => {
    const dates = "Name\tid\tTeam\tdue\tengineer weeks\theld\tcleared\r\nKit\tX\tedge devices\t2027-06-25\t10\tYES\tno\r\n";
    expect(read({ dates }).plan!.commitments).toEqual([{ id: "X", name: "Kit", team: "Edge devices", due: 24, effort: 10, held: true, cleared: false }]);
  });
  it("names the line and the value for each mistake, and gives no plan", () => {
    const starts = "id,team,role,level,place,cleared,start,signed\nA,Edge devices,engineer,mid,Paris,yes,2027-02-30,no\nA,Nowhere,boss,mid,Denver,maybe,2020-01-06,no";
    const { plan, errors } = read({ starts });
    expect(plan).toBeNull();
    for (const part of ["line 2: place “Paris”", "line 2: start “2027-02-30” is not a date", "line 3: id “A” is used twice", "line 3: team “Nowhere”", "line 3: role “boss”", "line 3: cleared", "line 3: start has to be between"])
      expect(errors.some((e) => e.includes(part)), part).toBe(true);
  });
  it("refuses empty tables, missing columns, too many rows and a plan that does not begin on a Monday", () => {
    expect(read({ people: " " }).errors[0]).toContain("People today: this is empty");
    expect(read({ teams: "team\nA" }).errors[0]).toContain("upkeep is missing");
    expect(read({ teams: `team,upkeep\n${Array.from({ length: 9 }, (_, i) => `T${i},1`).join("\n")}` }).errors[0]).toContain("at most 8");
    expect(read({}, "2027-01-05").errors[0]).toContain("Monday");
    expect(read({ dates: "x".repeat(70_000) }).errors[0]).toContain("longer than");
  });
  it("refuses a teams table with no team in it, which the page could not show", () => {
    const { plan, errors } = read({ teams: "team,upkeep" });
    expect(plan).toBeNull();
    expect(errors[0]).toContain("at least one team");
  });
  it("refuses an amount that is no number", () => {
    const dates = "id,name,team,due,engineer_weeks,cleared,held\nX,Kit,Edge devices,2027-06-25,-3,no,no\nY,Kit,Edge devices,2027-06-25,1e9,no,no\nZ,Kit,Edge devices,2027-06-25,,no,no";
    expect(read({ dates }).errors).toHaveLength(3);
  });
});
