import { alike, chips, fromParams, refused, room, ruleSay, toParams, type Found } from "../lib/askreal";
import { fitsName, nameSpots, parseReal, type Person } from "../lib/rnl";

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
  // Each allowance: a true sentence that passes, and its false neighbour that does not.
  const holloman = { name: "Harper Holloman", school: "West Virginia", facts: "Started 13 games in 2025 at Western Kentucky, listed at 6'2\" and 255 pounds." };
  const georgia = "4 linebackers of 225 pounds or more from the state of Georgia who started 9 games or more in 2025 are reported for the portal. Harper Holloman of West Virginia is first on the list.";
  const lavelle = { name: "Ben Lavelle", school: "Dayton", facts: "Listed at 6'2\" and 185 pounds. No starts in 2025 on record." };
  const ohio = "1 punter from the state of Ohio is reported for the portal. He is Ben Lavelle of Dayton.";
  const howard = { name: "Hayward Howard Jr.", school: "Texas", facts: "2 Tackles in 2026, listed at 6'2\" and 182 pounds." };
  const sec = "6 cornerbacks in the SEC with 3 or more years left are reported for the portal. Hayward Howard Jr. of Texas is first on the list.";
  const wing = { name: "Joe Post", school: "Duke", facts: "Played 12 games this season, 7.2 points per game." };
  const duke = "2 forwards at Duke. Joe Post of Duke is first on the list.";
  it.each([
    ["a small count in words", georgia, holloman, "Four linebackers of 225 pounds or more from the state of Georgia with at least 9 starts in 2025 are reported for the portal, and Harper Holloman of West Virginia is first.", "Five linebackers of 225 pounds or more from the state of Georgia with at least 9 starts in 2025 are reported for the portal, and Harper Holloman of West Virginia is first."],
    ["the starts asked for without his school of then", georgia, holloman, "Harper Holloman of West Virginia is first of 4 linebackers from the state of Georgia reported for the portal who started 9 games or more in 2025.", "Harper Holloman of West Virginia is first of 4 linebackers from the state of Georgia reported for the portal, with 13 starts in 2025."],
    ["starts in words", georgia, { ...holloman, facts: "Started 9 games in 2025." }, "Harper Holloman of West Virginia, with nine starts in 2025, heads 4 linebackers from the state of Georgia reported for the portal.", "Harper Holloman of West Virginia, with four starts in 2025, heads 4 linebackers from the state of Georgia reported for the portal."],
    ["the only one", ohio, lavelle, "Ben Lavelle of Dayton is the only punter from the state of Ohio reported for the portal.", "Ben Lavelle of Dayton is the only punter reported for the portal."],
    ["only before the count", georgia, holloman, "Only 4 linebackers from the state of Georgia are reported for the portal, and Harper Holloman of West Virginia is first.", "Harper Holloman of West Virginia is the only one of 4 linebackers from the state of Georgia reported for the portal."],
    ["a single one", ohio, lavelle, "A single punter from the state of Ohio is reported for the portal: Ben Lavelle of Dayton.", "A single punter from the state of Ohio is reported for the portal: Ben Lavelle of Texas."],
    ["years left without \"or more\"", sec, howard, "Hayward Howard Jr. of Texas is first of 6 SEC cornerbacks with at least 3 years left reported for the portal.", "Hayward Howard Jr. of Texas is first of 6 SEC cornerbacks with at least 2 years left reported for the portal."],
    ["a height and a weight side by side", ohio, lavelle, "The 1 punter from the state of Ohio reported for the portal is Ben Lavelle of Dayton, listed at 6 feet 2 and 185 pounds.", "The 1 punter from the state of Ohio reported for the portal is Ben Lavelle of Dayton, listed at 6 feet 1 and 2 pounds."],
    ["games he played in", duke, wing, "Joe Post of Duke, with 12 games this season, is first of 2 forwards there.", "Joe Post of Duke, with 12 starts this season, is first of 2 forwards there."],
    ["the name of a conference", rule.replace("are reported", "in the Big Ten are reported"), buxa, "Ben Buxa of North Dakota is first of 239 Big Ten offensive linemen of 300 pounds or more reported for the portal.", "Ben Buxa of North Dakota is first of 239 offensive linemen of 300 pounds or more reported for the portal, with ten starts in 2025."],
  ])("allows %s, and no more than that", (_what, line, first, yes, no) => {
    expect(refused(yes, line, first, true)).toBeNull();
    expect(refused(no, line, first, true)).not.toBeNull();
  });
  it("leaves a few letters of room and no more", () => {
    const long = (n: number) => `${"Ben Buxa of North Dakota is first of 239 offensive linemen reported for the portal".padEnd(n - 1, " x")}.`;
    expect(refused(long(room(rule) + 8), rule, buxa, true)).toBeNull();
    expect(refused(long(room(rule) + 9), rule, buxa, true)).toMatch(/too long/);
  });
  it("gives a headline when one player matches", () => {
    const row = { id: "fb:1", name: "Ben Lavelle", sport: "football", status: "portal", status_date: "2026-12-10", team_name: "Dayton", pos: "P", cls: "SR", weight: 185, height: 74, facts: {}, moves: 0 } as never;
    const f = { pos: ["P"], state: ["OH"], status: ["portal"] };
    const s = ruleSay({ f, notes: [], unused: [] }, f, { rows: [row], total: 1, more: false, starts: {}, was: {} }, "football", "unsigned");
    expect(s.answer).toMatch(/^1 punter from the state of Ohio .*\. He is Ben Lavelle of Dayton\.$/);
    expect(s.picks).toHaveLength(1);
  });
  it("refuses starts under the wrong school", () => {
    expect(refused("Iowa State's Braden Smith is first of at least 200 offensive linemen reported for the portal, with 14 starts in 2025.", smiths, smith, true)).toMatch(/Tarleton State/);
  });
});

const TEAMS = [["fb:1", "Michigan"], ["fb:2", "Michigan State"], ["fb:3", "Texas"], ["fb:4", "Virginia"], ["fb:5", "Virginia Tech"], ["fb:6", "Miami"], ["fb:7", "Georgia"], ["fb:8", "Ohio State"]].map(([id, name]) => ({ id, name, conference: "SEC" }));
const read = (q: string) => parseReal(q, "football", TEAMS);

describe("a school and a state with one name", () => {
  it.each([["players leaving Michigan", "fb:1"], ["linebackers from Georgia", "fb:7"], ["corners at Texas", "fb:3"], ["quarterbacks from ohio state", "fb:8"], ["safeties from Michigan State", "fb:2"], ["Virginia Tech receivers", "fb:5"]])("reads the school in: %s", (q, team) => {
    expect(read(q).f.team).toBe(team);
    expect(read(q).f.state).toBeUndefined();
  });
  it("offers the state only where one has the name", () => {
    expect(read("players leaving Michigan").instead).toMatchObject({ state: "MI" });
    expect(read("players from Miami").instead).toBeUndefined();
  });
  it.each([["safeties with home state Texas", ["TX"]], ["linebackers in Georgia", ["GA"]], ["Texas natives", ["TX"]], ["linebackers from Texas or Michigan", ["MI", "TX"]], ["tackles from West Virginia", ["WV"]]])("reads the state in: %s", (q, state) => {
    expect(read(q).f.state?.sort()).toEqual(state);
    expect(read(q).f.team).toBeUndefined();
  });
  it("keeps a school beside a home state", () => expect(read("players from Texas at Michigan").f).toMatchObject({ team: "fb:1", state: ["TX"] }));
});

describe("words that mean something", () => {
  it.each(["tight end who started", "defensive tackle with starting experience", "experienced quarterback", "a corner who played a lot", "tackle who can play right away", "veteran guard"])("asks for six starts: %s", (q) => {
    expect(read(q)).toMatchObject({ f: { starts: 6 }, unused: [] });
  });
  it("takes a number of starts from the question", () => expect(read("guards who started at least 10 games").f.starts).toBe(10));
  it("orders by size", () => {
    expect(read("tall receiver").f.sort).toBe("tallest");
    expect(read("big defensive tackle").f.sort).toBe("heaviest");
    expect(read("long snappers").f).toEqual({ pos: ["LS"] });
    expect(parseReal("big men", "basketball").f).toEqual({ pos: ["F", "C"] });
  });
  it.each([["fast cornerback", "fast"], ["five star quarterback", "five star"], ["left-footed punter", "left-footed"], ["great kicker", "great"], ["young safety", "young"], ["quarterbacks not from Texas", "not from texas"], ["linebackers with the most tackles", "tackles"]])("says what it leaves out of: %s", (q, word) => {
    expect(read(q).notes.join(" ")).toContain(word);
    expect(read(q).f.team).toBeUndefined();
  });
  it("asks for no 2025 starts of a freshman", () => expect(read("freshman corner who started").f).toEqual({ pos: ["CB"], cls: ["FR"] }));
  it("reads the roster", () => expect(read("Miami wide receivers on the roster")).toMatchObject({ f: { team: "fb:6", pos: ["WR"], status: ["rostered"] }, unused: [] }));
});

describe("names", () => {
  const spots = (q: string) => nameSpots(q, read(q));
  it("compares without accents, dots and suffixes", () => {
    expect(fitsName("André O'Neill Jr.", "andre oneill")).toBe(true);
    expect(fitsName("CJ Young", "Young")).toBe(true);
    expect(fitsName("Young Smith", "Young")).toBe(false);
    expect(fitsName("Max Youngblood", "Young")).toBe(false);
  });
  it("looks where a name can stand", () => {
    expect(spots("Bryce Underwood").whole).toBe("Bryce Underwood");
    expect(spots("Is Bryce Underwood in the portal?").inside).toContain("Bryce Underwood");
    expect(spots("someone like joshua bates").like).toContain("joshua bates");
    expect(spots("Young").whole).toBe("Young");
  });
  it.each(["young safety who is long", "best available left tackle over 300 pounds", "kickers", "white helmet kicker"])("finds no name in: %s", (q) => {
    const s = spots(q);
    expect([...s.like, ...s.inside]).toEqual([]);
    if (q !== "white helmet kicker") expect(s.whole).toBe("");
  });
  const him: Person = { id: "fb:9", sport: "football", name: "Joshua Bates", last: "Bates", pos: "OL", cls: "SR", height: 75, weight: 310, team_id: "fb:1" };
  it("takes position, size and years from the player named, and says so", () => {
    const p = alike(him, read("someone"));
    expect(p.f).toEqual({ pos: ["OL"], height_min: 73, height_max: 77, weight_min: 295, weight_max: 325, like: "fb:9" });
    expect(p.notes[0]).toMatch(/does not say that they play alike/);
    expect(chips(p.f, "football", [], p.likeName).map((c) => c.label)).toEqual(["Offensive linemen", "295 to 325 pounds", "6'1\" to 6'5\"", "Same years left as Joshua Bates"]);
  });
  it("lets the question change what alike means", () => expect(alike(him, read("someone but taller")).f).toMatchObject({ height_min: 76, weight_min: 295 }));
  it("keeps a name and a likeness in an address", () => {
    const f = { who: "Jon O'Neill", like: "fb:9", starts: 6 };
    expect(fromParams(Object.fromEntries(toParams(f)))).toEqual(f);
    expect(fromParams({ who: "<b>x</b>", like: "1 or 1" })).toEqual({});
  });
  it("says who the player is and never that he will leave", () => {
    const row = { id: "fb:9", name: "A B", sport: "football", status: "rostered", team_name: "Duke", pos: "OL", cls: "SR", weight: 300, height: 75, facts: {}, moves: 0 } as never;
    const found: Found = { rows: [row], total: 1, more: false, starts: {}, was: {} };
    const s = ruleSay({ f: { who: "A B" }, notes: [], unused: [], who: { text: "A B", how: "full", other: [] } }, { who: "A B" }, found, "football", "unsigned");
    expect(s.answer).toBe("A B is an offensive lineman at Duke. He is on the roster, not in the portal.");
    expect(s.cant.join(" ")).toMatch(/Nobody calls a player on a roster/);
  });
});

describe("a double name at the start of a sentence", () => {
  const rule = "95 quarterbacks with 2 or more years left are reported for the portal. Jaron-Keawe Sagapolutele of California is first on the list.";
  const first = { name: "Jaron-Keawe Sagapolutele", school: "California", facts: "Started 13 games in 2025, listed at 6'3\" and 225 pounds." };
  it("passes when it is his", () => expect(refused("95 quarterbacks with 2 or more years left are reported for the portal. Jaron-Keawe Sagapolutele of California is first, with 13 starts in 2025.", rule, first, true)).toBeNull());
  it("fails when half of it is somebody else's", () => expect(refused("95 quarterbacks with 2 or more years left are reported for the portal. Jaron-Malik Sagapolutele of California is first, with 13 starts in 2025.", rule, first, true)).not.toBeNull());
});
