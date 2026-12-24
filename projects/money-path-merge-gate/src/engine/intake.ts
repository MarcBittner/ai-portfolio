export const CHAIN_ID = 25;

export interface SignedOrder { account: string; nonce: number; chainId: number; expiresAt: number }
export type IntakeRule = (order: SignedOrder, now: number, seen: ReadonlySet<string>) => string | null;

export const strictIntake: IntakeRule = (o, now, seen) => {
  if (o.chainId !== CHAIN_ID) return "signed for another chain";
  if (o.expiresAt <= now) return "signature expired";
  if (seen.has(`${o.account}:${o.nonce}`)) return "nonce already used";
  return null;
};

export const retryIntake: IntakeRule = (o, now) => {
  if (o.chainId !== CHAIN_ID) return "signed for another chain";
  if (o.expiresAt <= now) return "signature expired";
  return null;
};
