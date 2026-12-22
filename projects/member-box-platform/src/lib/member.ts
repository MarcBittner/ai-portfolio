export function memberRoll(memberId: string): number {
  let h = 2166136261;
  for (let i = 0; i < memberId.length; i++) h = Math.imul(h ^ memberId.charCodeAt(i), 16777619);
  h ^= h >>> 13;
  h = Math.imul(h, 0x5bd1e995);
  return ((h ^ (h >>> 15)) >>> 0) / 2 ** 32;
}

export const ADD_ON_RATE = { A: 0.09, B: 0.19 } as const;

export function addsProduct(memberId: string, variant: "A" | "B"): boolean {
  return memberRoll(memberId) < ADD_ON_RATE[variant];
}
