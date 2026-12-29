import { find, parseFor } from "./askreal";
import { searchReal } from "./real";
import { playerHref, type Ctx } from "./ui";
import type { Portal } from "./nav";

export interface TourStep { path: string; target: string; title: string; problem: string; why: string; next?: string; set?: Partial<Record<"law", string>>; act?: { op: string; input: Record<string, unknown> } }
export interface TourPath { key: string; portal: Portal; name: string; who: string; steps: TourStep[]; set?: Partial<Record<"sport" | "world" | "law", string>> }

const ASK = "best available left tackle over 300 pounds";
type Tackle = { id: string; name: string; moves: number };
let tackle: Tackle | null = null;
/** The player of the paths is one of the five the search has just named: the one who has moved, is listed as a senior, and still has a year on the new clock. */
async function findTackle(): Promise<Tackle | null> {
  if (tackle) return tackle;
  const { f } = await parseFor(ASK, "football");
  const { rows } = await find(f, "football", "signed", 5);
  const moved = rows.filter((r) => r.moves).sort((a, b) => (b.moves ?? 0) - (a.moves ?? 0));
  const pick = moved.find((r) => (r.cls === "SR" || r.cls === "GR") && (r.clock_left ?? 0) > 0) ?? moved[0] ?? rows[0];
  if (pick) return (tackle = { id: pick.id, name: pick.name, moves: pick.moves ?? 0 });
  const any = (await searchReal({ sport: "football", pos: ["OL"], status: ["portal"] }, 1).catch(() => ({ rows: [] }))).rows[0];
  return any ? (tackle = { id: any.id, name: any.name, moves: any.moves ?? 0 }) : null;
}
export async function tours(_c: Ctx): Promise<TourPath[]> {
  const t = await findTackle();
  const tp = t ? playerHref(t.id) : "/coach/search", past = t?.moves === 2 ? "He moved twice" : t?.moves === 1 ? "He moved once" : "He may have moved before";
  return [
    { key: "tackle", portal: "coach", name: "It's January 5 and I need a tackle", who: "A coach on a busy day", set: { sport: "football", world: "real", law: "signed" }, steps: [
      { path: `/coach/search?ask=${encodeURIComponent(ASK)}`, target: "answer", title: "Ask the way you'd ask a colleague", problem: "A coach has minutes, not filters. He wants names, and why.", why: "We assume here that the law was signed on January 4. The answer tells you what it doesn't know, so nobody calls the wrong player." },
      { path: tp, target: "facts", title: "Every fact shows who said it, and when", problem: "A weight without a date is a rumor.", why: "The mark, the source and the date sit on the fact itself, so he decides in seconds." },
      { path: tp, target: "transfer", title: "The free transfer, beside his history", problem: `${past}. Under the new law a coach's first question is whether that costs him a year.`, why: "Moves made before 2026-27 do not count, by the NCAA's reading. The page says so, so nobody skips a player who could play." },
      { path: tp, target: "board", title: "One list for the whole staff", problem: "The line coach finds him, the head coach asks why he's on the list.", why: "The reason is saved with the name. Add him, then open the board." },
    ] },
    { key: "leaving", portal: "player", name: "I might leave, and nobody can know yet", who: "A player before the window opens", steps: [
      { path: "/player", target: "me-page", title: "Your page already exists", problem: "Coaches look at him before he has signed up anywhere.", why: "It was built from the public record. He fixes it, he doesn't start from zero." },
      { path: "/player", target: "me-fix", title: "Fix a fact, and follow the fix", problem: "A wrong weight costs him calls, and he never learns why.", why: "He sees when it's fixed, and so does everyone who saw the wrong one." },
      { path: "/player/privacy", target: "me-soon", title: "Thinking about entering: only you see this", next: "Turn it on", problem: "If his school hears it early, he can lose his place.", why: "A wrong weight is a fix. That leak you can't take back, so this never leaves his side." },
      { path: "/player/privacy?view=school", target: "me-views", title: "What my school sees", act: { op: "me.soon", input: { on: true } }, problem: "He is afraid that signing up gives him away.", why: "It is on now, and his school still gets the same page as yesterday." },
    ] },
    { key: "client", portal: "agency", name: "Who will need my client?", who: "An agent planning the window", steps: [
      { path: "/agency", target: "clients", title: "Clients, confirmed by the player", problem: "Two people call about one player, and a program doesn't know whom to believe.", why: "Each link shows who confirmed it and on which date. The player's own word settles it." },
      { path: "/agency/needs", target: "needs", title: "Teams that will be short", problem: "An agent guesses all autumn which teams will be looking.", why: "Public facts only: who runs out of time, who is behind him, did the coach leave." },
      { path: "/agency/needs", target: "proof", title: "Why this team, and how often we were right", problem: "A guess without a record is a rumor.", why: "The reasons are on the page, and so is last year's test, misses included." },
    ] },
    { key: "signed", portal: "coach", name: "The law was just signed", who: "A program on the day the rules change", set: { law: "unsigned" }, steps: [
      { path: tp, target: "law-box", title: "Turn the switch", next: "Sign the law", set: { law: "unsigned" }, problem: "The rule may change on the busiest day of the year.", why: "Each rule is a dated setting with its source. Signing day is a switch, not a release." },
      { path: tp, target: "law-box", title: "See what changed", set: { law: "signed" }, problem: "A coach wants to know what is different, not to read a law.", why: "Two facts follow new rules: transfers and years left. Everything else stays as it was." },
      { path: "/coach/lists", target: "lists", set: { law: "signed" }, title: "The lists say why they moved", problem: "A list that changes overnight looks like a mistake.", why: "Each list says that the rule changed, so nobody thinks the player did." },
    ] },
    { key: "match", portal: "coach", name: "A record we can't match", who: "The person who checks the data", set: { sport: "football" }, steps: [
      { path: "/coach/review", target: "review-first", title: "The rules refuse", problem: "A roster lists M. Raslow. Two brothers fit, and a wrong link puts a false fact on a page.", why: "Clear cases are linked by rules. This one is not clear, so it waits for a person." },
      { path: "/coach/review", target: "review-ask", title: "AI suggests, with its reasons", problem: "The person who checks has dozens of these on a busy day.", why: "Press Ask AI. It says what speaks for each brother and what it would look up first." },
      { path: "/coach/review", target: "review-decide", title: "A person approves, and it's logged", problem: "Someone will ask later who decided this.", why: "The approval carries a name and a day, and it can be undone." },
    ] },
    { key: "money", portal: "gm", name: "Can we afford him?", who: "A general manager with a cap", steps: [
      { path: "/gm", target: "tiers", title: "The roster by tier, against the budget", problem: "The head coach asks for a tackle. The answer is in three spreadsheets.", why: "One page: who is on the roster, in which tier, what is spent and what runs out in spring." },
      { path: "/gm/plan", target: "plan", title: "Try it before you say it", problem: "An offer made on the phone can't be taken back.", why: "Put a player in, and see the budget and the position change at once." },
      { path: "/gm/pay-ranges", target: "ranges", title: "A range, never a price on one man", problem: "Everyone says every player is worth $500,000.", why: "Ranges by position and tier, with how many contracts stand behind them. A small group shows no range." },
    ] },
  ];
}
