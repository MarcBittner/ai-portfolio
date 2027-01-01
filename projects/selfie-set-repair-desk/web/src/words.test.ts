import { describe, expect, it } from "vitest";
import { BRIEF, judge, type PhotoSet } from "./rules";
import samples from "./samples.json";
import { askText, headline, labelSheet, ordinal, why, worth } from "./words";

const set = (id: string) => (samples as unknown as PhotoSet[]).find((s) => s.id === id)!;
const v = (id: string) => judge(set(id), BRIEF);

describe("words", () => {
  it("says what is wrong, what to ask and what it is worth", () => {
    expect(headline(v("2041"))).toBe("Not complete yet. Ask for 1 photo.");
    expect(why(set("2041"), v("2041"), BRIEF)).toBe(
      "By tray and typed date this set looks complete. But the files prove only 9 months between the oldest and the newest old photo. The brief wants 12.");
    expect(askText(v("2041").asks[0], v("2041"), BRIEF)).toBe("The original file of photo 7, or another photo taken on or before 15 Nov 2025.");
    expect(worth(v("2041"), BRIEF)).toBe("Then 10 photos are paid: $7.00 if the answer comes before 31 Dec 2026, $5.00 after.");
  });
  it("tells a closed set from when it can come back", () => expect(why(set("2043"), v("2043"), BRIEF)).toContain("Invite this person again from 11 May 2027."));
  it("writes ordinals", () => expect([1, 2, 3, 11, 12, 18, 21].map(ordinal)).toEqual(["1st", "2nd", "3rd", "11th", "12th", "18th", "21st"]));
});

describe("the label sheet", () => {
  it("has a row for each photo, with the corrected label and the age", () => {
    const rows = labelSheet(set("2042"), v("2042"), BRIEF).trim().split("\r\n");
    expect(rows).toHaveLength(16);
    expect(rows).toContain("2042,10,DSC_1533.jpg,old,,2021-07-11,camera,37,0.70"); // born 2 July 1984
  });
  it("gives a chat copy an upper limit, not a day", () => {
    expect(labelSheet(set("2044"), v("2044"), BRIEF)).toContain("old,,until 2018-03-11,chat copy,at most 38,0.70"); // born 23 Nov 1979
  });
  it("adds up to the amount on the button, also when a photo is worth a broken cent", () => {
    const b = { ...BRIEF, centsEach: 33 }, s = set("2042"), w = judge(s, b); // 33 x 1.4 = 46.2, paid as 46
    const sum = labelSheet(s, w, b).trim().split("\r\n").slice(1).reduce((n, r) => n + Math.round(100 * Number(r.split(",").pop())), 0);
    expect([w.cents, sum]).toEqual([506, 506]); // 11 photos
  });
  it("does not let a file name run as a formula", () => {
    const s = structuredClone(set("2044"));
    s.photos[0].file = '=HYPERLINK("http://x","a")';
    expect(labelSheet(s, judge(s, BRIEF), BRIEF)).toContain(`"'=HYPERLINK(""http://x"",""a"")"`);
  });
});
