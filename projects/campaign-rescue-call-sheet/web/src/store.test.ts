import { expect, it } from "vitest";
import { fresh, load, save } from "./store";

const box = (value: string | null = null) => ({ value, getItem() { return this.value; }, setItem(_: string, v: string) { this.value = v; } });

it("brings the reader's sheet back after a reload", () => {
  const storage = box();
  const mine = fresh(new Date(2027, 0, 6));
  mine.portfolio.campaigns[0].approvalDays = 6;
  mine.selected = "c4";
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

it("opens on a call whose first deadline, two days after it, has not passed", () => {
  const call = (day: number) => fresh(new Date(2027, 0, day)).portfolio.callDate;
  expect([4, 5, 6].map(call)).toEqual(["2027-01-04", "2027-01-04", "2027-01-04"]);
  expect([7, 8, 9, 10, 11].map(call)).toEqual(Array(5).fill("2027-01-11"));
});

it("moves an untouched sample to the current call, and leaves edited work on its date", () => {
  const old = fresh(new Date(2027, 0, 4));
  const later = new Date(2027, 0, 19);
  expect(load(box(JSON.stringify(old)), later)).toEqual(fresh(later));
  old.portfolio.campaigns[0].approvalDays = 6;
  expect(load(box(JSON.stringify(old)), later)).toEqual(old);
});
