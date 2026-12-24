export type VerificationState = "asking" | "verified" | "locked" | "expired";

export interface Challenge {
  callId: string;
  code: string;
  state: VerificationState;
  sentAt: number;
  wrongTries: number;
}

export const CODE_LENGTH = 6;
export const MAX_WRONG_TRIES = 3;
export const CODE_LIFETIME_MS = 120_000;
export const RESEND_WAIT_MS = 30_000;

export function newChallenge(callId: string, code: string, now: number): Challenge {
  if (!isCode(code)) throw new Error("A code has six digits");
  return { callId, code, state: "asking", sentAt: now, wrongTries: 0 };
}

export function isCode(text: string): boolean {
  if (text.length !== CODE_LENGTH) return false;
  for (const char of text) {
    if (char < "0" || char > "9") return false;
  }
  return true;
}

export function spokenToDigits(words: string): string {
  const digits: Record<string, string> = {
    zero: "0", oh: "0", one: "1", two: "2", three: "3", four: "4",
    five: "5", six: "6", seven: "7", eight: "8", nine: "9",
  };
  return words
    .toLowerCase()
    .split(/[\s,-]+/)
    .map((word) => digits[word] ?? word.replace(/\D/g, ""))
    .join("");
}

export function answer(challenge: Challenge, heard: string, now: number): Challenge {
  if (challenge.state !== "asking") return challenge;
  if (now - challenge.sentAt >= CODE_LIFETIME_MS) return { ...challenge, state: "expired" };
  if (spokenToDigits(heard) === challenge.code) return { ...challenge, state: "verified" };
  const wrongTries = challenge.wrongTries + 1;
  if (wrongTries >= MAX_WRONG_TRIES) return { ...challenge, wrongTries, state: "locked" };
  return { ...challenge, wrongTries };
}

export function canResend(challenge: Challenge, now: number): boolean {
  if (challenge.state === "locked" || challenge.state === "verified") return false;
  return now - challenge.sentAt >= RESEND_WAIT_MS;
}

export function resend(challenge: Challenge, code: string, now: number): Challenge {
  if (!canResend(challenge, now)) return challenge;
  return { ...newChallenge(challenge.callId, code, now), wrongTries: challenge.wrongTries };
}
