export type TransferState = "ringing" | "connected" | "returned" | "failed";

export interface Line {
  dial(number: string): void;
  hangUp(number: string): void;
  say(text: string): void;
  resumeAssistant(): void;
}

export interface Transfer {
  callId: string;
  number: string;
  state: TransferState;
  startedAt: number;
  attempts: number;
  reassured: boolean;
  endedAt: number | null;
}

export const TRANSFER_TIMEOUT_MS = 20_000;
export const REASSURE_AFTER_MS = 8_000;
export const MAX_ATTEMPTS = 3;

export function startTransfer(callId: string, number: string, now: number, line: Line): Transfer {
  if (!isDialable(number)) {
    line.say("I cannot reach that team right now.");
    return { callId, number, state: "failed", startedAt: now, attempts: 0, reassured: false, endedAt: now };
  }
  line.say("One moment, I am connecting you.");
  line.dial(number);
  return { callId, number, state: "ringing", startedAt: now, attempts: 1, reassured: false, endedAt: null };
}

export function isDialable(number: string): boolean {
  return number.startsWith("+") && number.length >= 9 && number.length <= 16;
}

export function tick(transfer: Transfer, now: number, line: Line): Transfer {
  if (transfer.state !== "ringing") return transfer;
  const waited = now - transfer.startedAt;
  if (waited >= TRANSFER_TIMEOUT_MS) {
    line.hangUp(transfer.number);
    line.say("Nobody picked up. I am back with you.");
    line.resumeAssistant();
    return { ...transfer, state: "returned", endedAt: now };
  }
  if (waited >= REASSURE_AFTER_MS && !transfer.reassured) {
    line.say("Still trying, thank you for waiting.");
    return { ...transfer, reassured: true };
  }
  return transfer;
}

export function answered(transfer: Transfer, now: number): Transfer {
  if (transfer.state !== "ringing") return transfer;
  return { ...transfer, state: "connected", endedAt: now };
}

export function declined(transfer: Transfer, now: number, line: Line): Transfer {
  if (transfer.state !== "ringing") return transfer;
  if (transfer.attempts >= MAX_ATTEMPTS) {
    line.say("Nobody is free. I am back with you.");
    line.resumeAssistant();
    return { ...transfer, state: "failed", endedAt: now };
  }
  line.dial(transfer.number);
  return { ...transfer, attempts: transfer.attempts + 1, startedAt: now, reassured: false };
}

export function callerHungUp(transfer: Transfer, now: number, line: Line): Transfer {
  if (transfer.state === "ringing") {
    line.hangUp(transfer.number);
    return { ...transfer, state: "failed", endedAt: now };
  }
  return transfer;
}
