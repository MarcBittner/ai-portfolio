import { randomBytes } from "node:crypto";
import type { Scope, View } from "./reports.ts";

interface Share { scope: Scope; view: View; createdAt: string }
const shares = new Map<string, Share>();

export function createShare(scope: Scope, view: View, hideRevenue: boolean) {
  if (shares.size >= 500) shares.delete(shares.keys().next().value!);
  const token = randomBytes(9).toString("base64url");
  shares.set(token, { scope, view: { ...view, hideRevenue }, createdAt: new Date().toISOString() });
  return token;
}

export function getShare(token: string): Share | undefined {
  return shares.get(token);
}
