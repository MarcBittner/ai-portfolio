import { describe, expect, it, vi } from "vitest";
import { answered, callerHungUp, declined, isDialable, startTransfer, tick } from "./transfer";

const T0 = 1_700_000_000_000;
const HOUR = 3_600_000;

function fakeLine() {
  return { dial: vi.fn(), hangUp: vi.fn(), say: vi.fn(), resumeAssistant: vi.fn() };
}

function ringing() {
  return startTransfer("call-1", "+441632960001", T0, fakeLine());
}

describe("starting a transfer", () => {
  it("tells the caller and dials the desk", () => {
    const line = fakeLine();
    const transfer = startTransfer("call-1", "+441632960001", T0, line);
    expect(line.say).toHaveBeenCalledWith("One moment, I am connecting you.");
    expect(line.dial).toHaveBeenCalledWith("+441632960001");
    expect(transfer).toEqual({
      callId: "call-1", number: "+441632960001", state: "ringing",
      startedAt: T0, attempts: 1, reassured: false, endedAt: null,
    });
  });

  it("does not dial a number that cannot be dialled", () => {
    const line = fakeLine();
    const transfer = startTransfer("call-1", "reception", T0, line);
    expect(transfer).toMatchObject({ state: "failed", attempts: 0, reassured: false, endedAt: T0 });
    expect(line.dial).not.toHaveBeenCalled();
    expect(line.say).toHaveBeenCalledWith("I cannot reach that team right now.");
  });

  it("knows the shape of a phone number", () => {
    expect(isDialable("+12345678")).toBe(true);
    expect(isDialable("+1234567")).toBe(false);
    expect(isDialable("+123456789012345")).toBe(true);
    expect(isDialable("+1234567890123456")).toBe(false);
    expect(isDialable("441632960001")).toBe(false);
  });
});

describe("while the desk rings", () => {
  it("leaves the call alone at the start", () => {
    const line = fakeLine();
    const transfer = ringing();
    expect(tick(transfer, T0 + 1_000, line)).toBe(transfer);
    expect(line.say).not.toHaveBeenCalled();
  });

  it("reassures the caller", () => {
    const line = fakeLine();
    const later = tick(ringing(), T0 + 15_000, line);
    expect(later.reassured).toBe(true);
    expect(later.state).toBe("ringing");
    expect(line.say).toHaveBeenCalledWith("Still trying, thank you for waiting.");
    expect(tick(later, T0 + 16_000, line)).toBe(later);
    expect(line.say).toHaveBeenCalledTimes(1);
  });

  it("gives the caller back to the assistant when nobody answers", () => {
    const line = fakeLine();
    const later = tick(ringing(), T0 + HOUR, line);
    expect(later).toMatchObject({ state: "returned", endedAt: T0 + HOUR });
    expect(line.hangUp).toHaveBeenCalledWith("+441632960001");
    expect(line.say).toHaveBeenCalledWith("Nobody picked up. I am back with you.");
    expect(line.resumeAssistant).toHaveBeenCalledTimes(1);
    expect(tick(later, T0 + HOUR + 1, line)).toBe(later);
  });
});

describe("how a transfer ends", () => {
  it("connects when the desk answers", () => {
    const connected = answered(ringing(), T0 + 4_000);
    expect(connected).toMatchObject({ state: "connected", endedAt: T0 + 4_000 });
    expect(answered(connected, T0 + 9_000)).toBe(connected);
  });

  it("dials again when the desk declines, three times at most", () => {
    const line = fakeLine();
    const second = declined({ ...ringing(), reassured: true }, T0 + 5_000, line);
    expect(second).toMatchObject({ state: "ringing", attempts: 2, startedAt: T0 + 5_000, reassured: false });
    const third = declined(second, T0 + 6_000, line);
    expect(third.attempts).toBe(3);
    expect(line.dial).toHaveBeenCalledTimes(2);
    const last = declined(third, T0 + 7_000, line);
    expect(last).toMatchObject({ state: "failed", endedAt: T0 + 7_000 });
    expect(line.dial).toHaveBeenCalledTimes(2);
    expect(line.say).toHaveBeenCalledWith("Nobody is free. I am back with you.");
    expect(line.resumeAssistant).toHaveBeenCalledTimes(1);
    expect(declined(last, T0 + 8_000, line)).toBe(last);
  });

  it("stops ringing when the caller hangs up", () => {
    const line = fakeLine();
    const ended = callerHungUp(ringing(), T0 + 2_000, line);
    expect(ended).toMatchObject({ state: "failed", endedAt: T0 + 2_000 });
    expect(line.hangUp).toHaveBeenCalledTimes(1);
    expect(callerHungUp(ended, T0 + 3_000, line)).toBe(ended);
    expect(line.hangUp).toHaveBeenCalledTimes(1);
  });
});
