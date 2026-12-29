import type { Ui } from "./ui";

/** Every rule is a dated row with its source, so a new date is an entry and not a release. */
export const LAW = {
  name: "Protect College Sports Act",
  checked: "2026-12-29",
  statusLine: "Passed by Congress on December 20. Not signed when we last looked, December 29, 7:23 AM Pacific.",
  rules: [
    { key: "transfer", signed: "One free transfer between four-year schools. The next one costs a year of games, except when the sport is dropped, the head coach leaves, the player was harassed or assaulted, or he moves for a graduate degree.", unsigned: "Any number of transfers. A player who is in good standing can play at once.", source: "S. 4668, section 112", url: "https://www.congress.gov/119/bills/s4668/BILLS-119s4668enr.htm" },
    { key: "clock", signed: "Five calendar years to play. They start with the school year after his 19th birthday, or when he first enrolls full time, whichever comes first.", unsigned: "Four seasons of games within five years.", source: "S. 4668, section 113", url: "https://www.congress.gov/119/bills/s4668/BILLS-119s4668enr.htm" },
    { key: "old", signed: "A move made in 2026-27 uses the one free transfer. Earlier moves do not count. That is the NCAA's reading; the law itself does not say so.", unsigned: "", source: "NCAA, as ESPN reported on December 28, 2026", url: "https://www.espn.com/college-football/story/_/id/50896663/transfer-portal-protect-college-sports-act-affects" },
  ],
} as const;

export const WINDOWS = {
  football: { open: "2027-01-04", close: "2027-02-08", text: "January 4 to February 8, 2027", source: "NCAA Division I Board of Directors, December 28, 2026", url: "https://www.ncaa.org/news/di-board-of-directors-takes-first-steps-toward-implementing-pcsa/" },
  basketball: { open: "2027-04-06", close: "2027-04-20", text: "April 6 to 20, 2027", note: "The window opens the day after the final." },
} as const;

export interface RuleFact { value: string; note: string; tone: "good" | "plain" | "warn" | "unknown" }

/** The two rules in one sentence each, for the reader who wants to check. */
export const RULE_TEXT = (law: Ui["law"]) => LAW.rules.slice(0, 2).map((r) => ({ key: r.key, text: r[law], source: r.source, url: r.url }));

/** What a past of `moves` transfers means under today's rule or the new one. Never says that somebody may play. */
export function transferFact(moves: number | null, law: Ui["law"], cls?: string | null, movingNow = false): RuleFact {
  const past = moves == null ? "Earlier moves: unknown" : moves === 0 ? "No move seen on a roster" : moves === 1 ? "Moved once" : moves === 2 ? "Moved twice" : `Moved ${moves} times`;
  if (law === "unsigned") return { value: "No limit today", note: `${past}. ${movingNow ? "He is changing schools in 2026-27. If the new law is signed, this move uses his one free transfer." : "If the new law is signed, he gets one free transfer, and a move made in 2026-27 uses it."}`, tone: "plain" };
  if (movingNow) return { value: "Used by this move", note: `${past}. He is changing schools in 2026-27, and by the NCAA's word that uses his one free transfer.${cls === "GR" ? " A move for a graduate degree still costs him no year of games." : ""}`, tone: cls === "GR" ? "good" : "warn" };
  if (cls === "GR") return { value: "Not used", note: `${past}${moves ? ", before the law, and that does not count, by the NCAA's reading" : ""}. A move for a graduate degree costs him no year of games, even after the free one is used.`, tone: "good" };
  return { value: "Not used", note: `${past}${moves ? `, before the law. ${moves === 1 ? "That move does" : "Those moves do"} not count, by the NCAA's reading` : ""}. Enrolling at a new school now uses it.`, tone: "good" };
}
export function clockFact(clock: number | null, cls: string | null, law: Ui["law"], sport: "football" | "basketball" = "football", quiet: string[] = []): RuleFact {
  if (clock == null) return { value: "Unknown", note: "His first college season is not in the rosters we have.", tone: "unknown" };
  const after = `${clock} ${clock === 1 ? "year" : "years"} left`;
  if (law === "signed") return { value: after, note: `Five calendar years from his first season on a roster${sport === "basketball" ? ", this season included" : ""}. They start earlier if he turned 19 before the year he enrolled; we have no birth dates. The school decides.`, tone: clock === 0 ? "warn" : "plain" };
  const seasons = cls === "FR" ? 3 : cls === "SO" ? 2 : cls === "JR" ? 1 : cls === "SR" || cls === "GR" ? 0 : null;
  if (seasons == null) return { value: "Unknown", note: "No class on the roster.", tone: "unknown" };
  const s = Math.max(seasons, 0);
  return { value: s === 0 ? `Listed as a ${cls === "GR" ? "graduate" : "senior"}` : `${s} more`, note: `${s === 0 ? (quiet.length ? `But he played four games or fewer in ${quiet.join(" and ")}, and such a season may not count. So he may have one left.` : "By class, his seasons are used up. A season he sat out can add one.") : `Worked out from his class on the roster (${cls}). A season he sat out can add one.`} The school decides.`, tone: s === 0 ? "warn" : "plain" };
}

/** Football lets a player keep a season in which he played four games or fewer. Whether it was kept is the school's to say, so these are named and not counted. */
export const quietSeasons = (sport: "football" | "basketball", seasons: { season: number; label: string; gp: number | null; gs: number | null }[]) =>
  sport === "football" ? seasons.slice(1).filter((s) => s.gs != null && s.gp != null && s.gp <= 4).map((s) => s.label).reverse() : [];

/** A date before the window opens is somebody's report that he will enter. The school can file the entry only once the window is open. */
export const REPORTED_BEFORE_WINDOW = (sport: "football" | "basketball", date: string | null | undefined) => sport === "football" && !!date && date >= "2026-08-01" && date.slice(0, 10) < WINDOWS.football.open;
/** The class of 2022 has a portal window of its own, December 29 to January 12, for those not playing now (NCAA, December 28, 2026). */
export const startedIn2022 = (labels: string[]) => labels.some((l) => l.startsWith("2022")) && !labels.some((l) => /^20(1\d|20|21)/.test(l));
export const REPORTED = { badge: "Reported for the portal", none: "Reported for the portal, no new school recorded", note: "The football window opens January 4, 2027. Until then these are reports that a player will enter, not proof that his school has filed him." } as const;
