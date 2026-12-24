import { buildEstate } from "./estate";
import type { Config } from "./rules";

/** Builds an estate from short text: "ana:User:Sales" boxes and "ana>shop:FullAccess:32" links (32 days used). */
export function estate(boxes: string, links: string, extra: { members?: string; permissions?: string } = {}) {
  const at = (s: string) => (s.includes("@") ? s : `${s}@a.example`);
  const mailboxes = ["Address,DisplayName,Type,Department,SizeGB,LargestItemMB,Wave"];
  for (const b of boxes.split(/\s+/).filter(Boolean)) {
    const [name, type = "User", dept = "Any", wave = ""] = b.split(":");
    mailboxes.push(`${at(name)},${name},${type},${dept},1,1,${wave}`);
  }
  const permissions = ["Mailbox,Trustee,AccessRights,IsInherited,Deny"], usage = ["Mailbox,Delegate,DaysUsed"];
  for (const l of links.split(/\s+/).filter(Boolean)) {
    const [pair, rights, days] = l.split(":");
    const [who, box] = pair.split(">").map(at);
    for (const r of rights.split("+")) permissions.push(`${box},${who},${r === "Calendar" ? "Calendar:Editor" : r},False,False`);
    if (days) usage.push(`${box},${who},${days}`);
  }
  if (extra.permissions) permissions.push(extra.permissions);
  return buildEstate({ mailboxes: mailboxes.join("\n"), permissions: permissions.join("\n"), usage: usage.join("\n"), ...(extra.members ? { members: extra.members } : {}) });
}

export const config = (over: Partial<Config> = {}): Config => ({
  path: "separate", pilot: 2, later: 2, weekends: 2, blackouts: [], together: [], done: {}, next: 1, notBefore: {}, ...over,
});
export const a = (s: string) => `${s}@a.example`;
