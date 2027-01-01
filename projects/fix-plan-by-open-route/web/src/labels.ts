import type { Checked } from "./engine/check";

export const addHours = (extra: number, team: string) => `Add ${extra} ${team} ${extra === 1 ? "hour" : "hours"}`;
export const recheck = (x: Checked) => `${x.state === "open" ? "Finish" : "Scan again for"} ${x.ticket.id} and check again`;
