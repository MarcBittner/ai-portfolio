import { refused } from "../lib/askreal";

describe("the headline the model writes", () => {
  const rule = "239 offensive linemen of 300 pounds or more are reported for the portal. Ben Buxa of North Dakota is first on the list.";
  const buxa = { name: "Ben Buxa", school: "North Dakota", facts: "Started 14 games in 2025, listed at 6'3\" and 310 pounds." };
  const smith = { name: "Braden Smith", school: "Iowa State", facts: "Started 14 games in 2025 at Tarleton State, listed at 6'4\" and 310 pounds." };
  const smiths = "200 or more offensive linemen who started 6 games or more in 2025 are reported for the portal. Braden Smith of Iowa State is first on the list.";

  // Written by the model from this prompt on December 28, 2026.
  it.each([
    "239 offensive linemen of at least 300 pounds are reported for the portal, and North Dakota's Ben Buxa is first with 14 starts there in 2025.",
    "Of 239 offensive linemen weighing 300 pounds or more reported for the portal, Ben Buxa of North Dakota is first, with 14 starts in 2025.",
    "Ben Buxa of North Dakota, who started 14 games in 2025, heads 239 offensive linemen of 300 pounds or more reported for the portal.",
  ])("lets a true one through: %s", (text) => expect(refused(text, rule, buxa, true)).toBeNull());
  it("lets the school of the season and a date in full through", () => {
    expect(refused("At least 200 offensive linemen with 6 or more 2025 starts are reported for the portal. Iowa State's Braden Smith is first, with 14 starts at Tarleton State in 2025.", smiths, smith, true)).toBeNull();
    expect(refused("Of 2,067 wide receivers reported for the portal, Jamari Person of Liberty is first, reported December 27, 2026.", "2,067 wide receivers are reported for the portal. Jamari Person of Liberty is first on the list.", { name: "Jamari Person", school: "Liberty", facts: "Reported for the portal Dec 27, 2026." }, true)).toBeNull();
  });
  it.each([
    ["a copy of the count line", rule],
    ["a number nobody gave", "Ben Buxa of North Dakota, with 15 starts in 2025, heads 239 offensive linemen reported for the portal."],
    ["a number with the wrong thing", "Ben Buxa of North Dakota, with 300 starts in 2025, heads 239 offensive linemen reported for the portal."],
    ["a name nobody gave", "Ben Buxa of North Dakota, ahead of Sully Burns, heads 239 offensive linemen reported for the portal."],
    ["starts without their year", "Ben Buxa of North Dakota, with 14 starts, heads 239 offensive linemen reported for the portal."],
    ["a claim to be ahead of all", "Ben Buxa of North Dakota has the most of 239 offensive linemen reported for the portal, 14 starts in 2025."],
    ["a grade", "Ben Buxa of North Dakota is the best of 239 offensive linemen reported for the portal."],
    ["an entry that is only a report", "Ben Buxa of North Dakota is first of 239 offensive linemen in the portal."],
    ["no count", "Ben Buxa of North Dakota is first, with 14 starts in 2025."],
    ["no words", " "],
  ])("refuses %s", (_what, text) => expect(refused(text, rule, buxa, true)).not.toBeNull());
  it("refuses starts under the wrong school", () => {
    expect(refused("Iowa State's Braden Smith is first of at least 200 offensive linemen reported for the portal, with 14 starts in 2025.", smiths, smith, true)).toMatch(/Tarleton State/);
  });
});
