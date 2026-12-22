import type { NextApiRequest, NextApiResponse } from "next";
import { addsProduct } from "../../../lib/member";

const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));

export default async function handler(req: NextApiRequest, res: NextApiResponse) {
  const variant = req.headers["x-experiment-variant"] === "B" ? "B" : "A";
  const member = String(req.headers["x-member-id"] ?? "");
  // B calls a (simulated) recommendation service; without a cache that call is slow.
  if (variant === "B") await wait(req.query.cache === "1" ? 10 : 300);
  else await wait(10);
  const added = addsProduct(member, variant);
  if (added) res.setHeader("x-conversion", "1");
  res.status(200).json({ variant, added });
}
