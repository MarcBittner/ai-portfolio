export const POS_WORD: Record<string, [string, string]> = {
  QB: ["quarterback", "quarterbacks"], RB: ["running back", "running backs"], WR: ["wide receiver", "wide receivers"], TE: ["tight end", "tight ends"],
  OL: ["offensive lineman", "offensive linemen"], DL: ["defensive lineman", "defensive linemen"], LB: ["linebacker", "linebackers"], CB: ["cornerback", "cornerbacks"],
  S: ["safety", "safeties"], K: ["kicker", "kickers"], P: ["punter", "punters"], LS: ["long snapper", "long snappers"], ATH: ["athlete", "athletes"], PG: ["point guard", "point guards"], SG: ["shooting guard", "shooting guards"], CG: ["combo guard", "combo guards"], SF: ["small forward", "small forwards"], PF: ["power forward", "power forwards"], G: ["guard", "guards"], F: ["forward", "forwards"], C: ["center", "centers"],
};
export const posWord = (p: string, many = false) => POS_WORD[p]?.[many ? 1 : 0] ?? p;
export const CLASS_WORD: Record<string, string> = { FR: "Freshman", SO: "Sophomore", JR: "Junior", SR: "Senior", GR: "Graduate" };
export const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);
/** The reasons worth reading: the coach change and the team-wide count are said once per team, and "0 of 10" speaks against a need. */
export function reasonsFor(reasons: string[], onTeamPage = false): string[] {
  const weak = /^(0 of|The players below senior)/, shared = /^The head coach changed|^New head coach since|^The team took \d+ transfers in all|, all positions\.$/;
  const good = reasons.filter((r) => !weak.test(r) && !(onTeamPage && shared.test(r)));
  return good.length ? good : reasons.filter((r) => !weak.test(r)).slice(0, 1);
}
