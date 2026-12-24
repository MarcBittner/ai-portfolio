import { Refused } from "./requests";

export const DEMO_DEFAULT = "IVA.KOVAC";

// SPCS ingress sets Sf-Context-Current-User. Trust it only behind that ingress.
export function currentUser(headers: Headers, mode: string | undefined) {
  if (mode !== "snowflake") return headers.get("x-demo-user") || DEMO_DEFAULT;
  const user = headers.get("sf-context-current-user");
  if (!user) throw new Refused("Snowflake sent no user. Open the app through its service endpoint.", 403);
  return user;
}
