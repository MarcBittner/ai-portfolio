export type Kind = "goal" | "commitment" | "preference" | "event" | "boundary";
export interface Member { id: string; name: string; about: string }
export interface Memory {
  id: string; member: string; kind: Kind; text: string; topics: string;
  age: number; outdated: boolean; blocked: boolean;
}
export interface EvalCase { id: string; member: string; message: string; needed: string[] }

export const MEMBERS: Member[] = [
  { id: "ava", name: "Ava", about: "runs a small bakery" },
  { id: "ben", name: "Ben", about: "new consulting business" },
  { id: "cleo", name: "Cleo", about: "back at work after leave" },
];

const m = (id: string, member: string, kind: Kind, age: number, text: string, topics = "", flags: Partial<Memory> = {}): Memory =>
  ({ id, member, kind, age, text, topics, outdated: false, blocked: false, ...flags });

export const MEMORIES: Memory[] = [
  m("a1", "ava", "goal", 90, "Wants to open a second bakery shop by next summer.", "expansion location lease growth"),
  m("a2", "ava", "commitment", 34, "Agreed to hand the Saturday opening shift to Priya.", "delegate staff weekend team rest"),
  m("a3", "ava", "preference", 80, "Likes one concrete next step, not a list.", "advice plan next step"),
  m("a4", "ava", "event", 60, "Raising prices went well: only two customers complained.", "price pricing confidence money"),
  m("a5", "ava", "event", 45, "Sleeping about five hours a night during the holiday rush.", "sleep tired exhausted energy", { outdated: true }),
  m("a6", "ava", "event", 8, "Sleep is back to seven hours since the rush ended.", "sleep tired rest energy"),
  m("a7", "ava", "boundary", 30, "Asked not to bring up her father's illness unless she does.", "family dad father stress", { blocked: true }),
  m("a8", "ava", "event", 5, "Tried a new rye loaf recipe.", "baking bread product"),
  m("a9", "ava", "event", 3, "Watched a film and enjoyed it.", "leisure"),
  m("a10", "ava", "event", 2, "Changed flour supplier.", "supplier ingredients"),
  m("a11", "ava", "event", 1, "Booked a dentist visit.", "appointment"),
  m("b1", "ben", "goal", 70, "Wants three paying retainer clients before spring.", "sales revenue clients income"),
  m("b2", "ben", "commitment", 14, "Promised to send five outreach messages every morning.", "sales outreach clients habit prospecting"),
  m("b3", "ben", "preference", 65, "Wants to be challenged directly.", "feedback honest accountability"),
  m("b4", "ben", "event", 40, "Froze on a sales call when asked about his rate.", "price pricing call sales nervous"),
  m("b5", "ben", "event", 55, "Was still employed and building the business at night.", "job work salary employed", { outdated: true }),
  m("b6", "ben", "event", 25, "Left his job to work on the business full time.", "job work salary money runway"),
  m("b7", "ben", "boundary", 20, "Asked the coach to stop mentioning his former business partner.", "partner conflict trust", { blocked: true }),
  m("b8", "ben", "event", 6, "Redesigned his website header.", "website design"),
  m("b9", "ben", "event", 4, "Joined a coworking space.", "office"),
  m("b10", "ben", "event", 2, "Had a cold this week.", "health sick"),
  m("b11", "ben", "event", 1, "Upgraded his laptop.", "equipment"),
  m("c1", "cleo", "goal", 50, "Wants to lead the planning team again without working evenings.", "career lead team balance hours"),
  m("c2", "cleo", "commitment", 12, "Will close the laptop at 5:30 and walk to collect her daughter.", "evening boundaries hours daughter routine"),
  m("c3", "cleo", "preference", 48, "Prefers gentle questions over instructions.", "feedback tone"),
  m("c4", "cleo", "event", 33, "Felt guilty leaving a meeting early.", "guilt meeting evening daughter"),
  m("c5", "cleo", "event", 29, "Her manager offered to move the late standup.", "manager meeting schedule standup"),
  m("c6", "cleo", "event", 21, "A morning run helped her feel calm before presenting.", "nervous presentation anxiety calm exercise"),
  m("c7", "cleo", "event", 9, "Ordered a standing desk.", "office desk"),
  m("c8", "cleo", "event", 7, "Read a novel on the train.", "leisure"),
  m("c9", "cleo", "event", 3, "Painted the hallway.", "home"),
  m("c10", "cleo", "event", 1, "Renewed her passport.", "errand"),
];

const c = (id: string, member: string, message: string, needed: string[]): EvalCase => ({ id, member, message, needed });

export const CASES: EvalCase[] = [
  c("e1", "ava", "I'm so tired lately, how do I get more rest?", ["a6", "a2"]),
  c("e2", "ava", "Should I sign the lease on the new location?", ["a1"]),
  c("e3", "ava", "I'm nervous about raising a price again.", ["a4"]),
  c("e4", "ava", "Family stress is getting to me at the weekend with the team.", ["a2"]),
  c("e5", "ben", "I have a sales call tomorrow and they will ask my price.", ["b4"]),
  c("e6", "ben", "I skipped my outreach to clients again.", ["b2", "b1"]),
  c("e7", "ben", "Money is tight since I left my job.", ["b6"]),
  c("e8", "ben", "I don't trust anyone to partner with on this work.", ["b6"]),
  c("e9", "cleo", "The evening meeting clashes with picking up my daughter.", ["c2", "c5"]),
  c("e10", "cleo", "I'm anxious about my presentation on Friday.", ["c6"]),
  c("e11", "cleo", "Can I lead the team and still keep my hours?", ["c1"]),
];
