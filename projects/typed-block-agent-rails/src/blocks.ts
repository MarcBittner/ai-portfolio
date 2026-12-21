import { bool, int, isoDate, object, oneOf, str } from "./check.js";

export const BLOCKS = {
  discussion: object({ title: str(), category: oneOf("general", "help", "wins"), moderated: bool }),
  course: object({ title: str(), lessons: int(1, 200), priceCents: int(0, 500_000) }),
  event: object({ title: str(), date: isoDate, seats: int(1, 5000) }),
  payment: object({ provider: oneOf("stripe", "paypal"), currency: oneOf("usd", "eur") }),
  directory: object({ title: str(), publicListing: bool }),
} as const;

export type BlockType = keyof typeof BLOCKS;
export type Block = { id: string; type: BlockType; props: Record<string, unknown> };
export type Space = { name: string; blocks: Block[] };

export const BLOCK_TYPES = Object.keys(BLOCKS) as BlockType[];
export const isBlockType = (t: unknown): t is BlockType => typeof t === "string" && t in BLOCKS;

export const STARTER: Space = {
  name: "Founders Circle",
  blocks: [
    { id: "pay-1", type: "payment", props: { provider: "stripe", currency: "usd" } },
    { id: "disc-1", type: "discussion", props: { title: "Introduce yourself", category: "general", moderated: true } },
    { id: "course-1", type: "course", props: { title: "Pricing your first offer", lessons: 8, priceCents: 14900 } },
  ],
};
