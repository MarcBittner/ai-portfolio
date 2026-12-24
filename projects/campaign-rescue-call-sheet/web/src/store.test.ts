import { expect, it } from "vitest";
import { fresh, load, save } from "./store";

const box = (value: string | null = null) => ({ value, getItem() { return this.value; }, setItem(_: string, v: string) { this.value = v; } });

it("brings the reader's sheet back after a reload", () => {
  const storage = box();
  const mine = fresh(new Date(2027, 0, 6));
  mine.portfolio.campaigns[0].approvalDays = 6;
  expect(mine.portfolio.callDate).toBe("2027-01-04");
  save(storage, mine);
  expect(load(storage)).toEqual(mine);
});

it("falls back to the sample when the saved sheet is damaged", () => {
  const broken = fresh() as any;
  broken.portfolio.campaigns[0].target = "many";
  for (const value of [null, "{", "{}", '{"portfolio":{}}', JSON.stringify(broken)]) expect(load(box(value))).toEqual(fresh());
});

it("drops only the approval when that part is damaged", () => {
  const mine = fresh();
  mine.portfolio.campaigns[0].approvalDays = 9;
  const back = load(box(JSON.stringify({ ...mine, approved: { portfolio: mine.portfolio, choices: {} } })));
  expect(back.approved).toBeNull();
  expect(back.portfolio.campaigns[0].approvalDays).toBe(9);
});
