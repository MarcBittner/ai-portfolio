import { describe, expect, it } from "vitest";
import { cover, duties, nightDuties, nightWindow, replay } from "./replay.ts";
import type { Duty, Job } from "./replay.ts";
import { MINUTE, toUtc } from "./time.ts";
import type { Shift } from "./types.ts";

const MONDAY = "2026-11-02";
const at = (hhmm: string, day = 0) => {
  const [h, m] = hhmm.split(":").map(Number);
  return toUtc(MONDAY, day * 1440 + h * 60 + m, "America/New_York");
};
const job = (opened: string, severity: number, minutes: number, usOnly = false): Job => ({ opened: at(opened), severity, minutes, usOnly });
const desk = (from: string, to: string, us = true): Duty => ({ from: at(from), to: at(to), us, onCall: false });
/** Minutes each job waited, worked out by hand in the tests below. */
const waits = (jobs: Job[], staff: Duty[], stretch = 1) => [...replay(jobs, staff, stretch, 10)].map((p, i) => (p - jobs[i].opened) / MINUTE);

const every = new Array(7).fill(true);
const pune: Shift = { name: "Pune", site: "Pune", us: false, zone: "Asia/Kolkata", start: 510, hours: 8, days: every, heads: 3, rate: 21 };
const day: Shift = { name: "Day", site: "US", us: true, zone: "America/New_York", start: 420, hours: 8, days: every, heads: 1, rate: 60 };
const evening: Shift = { ...day, name: "Evening", start: 900 };

describe("the queue", () => {
  it("works one alert at a time, oldest first within a severity", () => {
    // 07:00-07:30, then 07:30-08:00, then 08:00.
    expect(waits([job("07:00", 1, 30), job("07:10", 1, 30), job("07:15", 1, 30)], [desk("07:00", "15:00")])).toEqual([0, 20, 45]);
  });

  it("takes a later High before an earlier Medium", () => {
    expect(waits([job("07:00", 1, 30), job("07:05", 2, 10), job("07:10", 1, 10)], [desk("07:00", "15:00")])).toEqual([0, 35, 20]);
  });

  it("stretches handling by the time analysts are away from the queue", () => {
    // 50 minutes on the queue per hour: 30 minutes of work take 36.
    expect(waits([job("07:00", 1, 30), job("07:00", 1, 30)], [desk("07:00", "15:00")], 60 / 50)[1]).toBeCloseTo(36);
  });

  it("lets a Critical interrupt a Medium, which is then finished", () => {
    // Medium 07:00 for 60 min, Critical at 07:10 for 20: the next alert starts at 08:20, 60 minutes after 07:20.
    expect(waits([job("07:00", 2, 60), job("07:10", 0, 20), job("07:20", 2, 5)], [desk("07:00", "15:00")])).toEqual([0, 0, 60]);
  });

  it("does not interrupt a High", () => {
    expect(waits([job("07:00", 1, 40), job("07:10", 0, 20)], [desk("07:00", "15:00")])).toEqual([0, 30]);
  });

  it("starts nothing after the shift ends and picks up again with the next shift", () => {
    expect(waits([job("07:50", 1, 30), job("07:55", 1, 5)], [desk("07:00", "08:00"), desk("09:00", "10:00")])).toEqual([0, 65]);
  });

  it("reports an alert that nobody ever takes", () => {
    expect(waits([job("12:00", 1, 5)], [desk("07:00", "08:00")])).toEqual([Infinity]);
  });
});

describe("who may touch what", () => {
  it("keeps a US-only alert waiting while an analyst outside the US is free", () => {
    expect(waits([job("05:00", 1, 10, true), job("05:05", 1, 10)], [desk("04:00", "06:00", false), desk("07:00", "15:00")])).toEqual([120, 0]);
  });

  it("gives an open alert to the other site first, so the US analyst stays free", () => {
    const staff = [desk("07:00", "15:00"), desk("07:00", "15:00", false)];
    expect(waits([job("07:00", 1, 30), job("07:01", 1, 30, true)], staff)).toEqual([0, 0]);
  });

  it("uses on call for US-only Critical and High alone, ten minutes later", () => {
    const staff = [...nightDuties({ start: 23 * 60, hours: 8 }, true, MONDAY), desk("07:00", "15:00")];
    const jobs = [job("01:00", 1, 10, true), job("02:00", 1, 10), job("03:00", 2, 10, true)];
    // The open High waits for the desk at 07:00 and goes first; the Medium follows at 07:10.
    expect(waits(jobs, staff)).toEqual([10, 300, 250]);
  });
});

describe("clocks", () => {
  it("opens a hole at 06:00 Eastern when US clocks go back and Pune's do not", () => {
    const shifts = [pune, day, evening];
    // 08:30 in Pune is 23:00 the evening before in October and 22:00 from 1 November.
    const before = cover(duties(shifts, "2026-10-19"), "2026-10-19");
    const after = cover(duties(shifts, MONDAY), MONDAY);
    expect(before.flat().filter((c) => c.us + c.other === 0)).toHaveLength(0);
    expect(after.map((hours) => hours.map((c, h) => (c.us + c.other ? -1 : h)).filter((h) => h >= 0))).toEqual(new Array(7).fill([6]));
    expect(after[0][22]).toEqual({ us: 1, other: 3 });
  });

  it("closes the hole when Pune starts one hour later", () => {
    const moved = cover(duties([{ ...pune, start: 570 }, day, evening], MONDAY), MONDAY);
    expect(moved.flat().filter((c) => c.us + c.other === 0)).toHaveLength(0);
  });

  it("finds the stretch without US analysts, also across midnight", () => {
    expect(nightWindow([pune, day, evening], MONDAY)).toEqual({ start: 23 * 60, hours: 8 });
    expect(nightWindow([day, evening, { ...day, start: 23 * 60 }], MONDAY)).toBeNull();
    expect(nightWindow([pune], MONDAY)).toEqual({ start: 0, hours: 24 });
  });
});
