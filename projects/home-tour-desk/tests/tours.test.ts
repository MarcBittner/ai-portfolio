import { describe, expect, it } from "vitest";
import { AgentCalendar } from "../src/server/calendar";
import { HOMES } from "../src/server/homes";
import { BookingError, TourBook, tourDays } from "../src/server/tours";

const home = HOMES[0];
const sameAgent = HOMES.find((h) => h.id !== home.id && h.agent === home.agent)!;
const request = (homeId = home.id, time = "10:00") => ({ homeId, day: tourDays()[0], time, name: "Sam", email: "sam@example.com" });

function desk() {
  let clock = 0;
  const calendar = new AgentCalendar(() => clock);
  return { calendar, book: new TourBook(calendar), later: (ms: number) => (clock += ms) };
}

describe("booking", () => {
  it("gives a time to one of two buyers who ask at once, and offers others to the second", async () => {
    const { book } = desk();
    const [a, b] = await Promise.allSettled([book.book(request(), "a"), book.book(request(sameAgent.id), "b")]);
    expect(a.status).toBe("fulfilled");
    expect(b.status).toBe("rejected");
    const err = (b as PromiseRejectedResult).reason as BookingError;
    expect(err.status).toBe(409);
    expect(err.openSlots).toHaveLength(3);
    expect(book.tours).toHaveLength(1);
  });

  it("returns the same tour when a request is sent twice", async () => {
    const { book } = desk();
    const first = await book.book(request(), "k");
    const again = await book.book(request(), "k");
    expect(again).toEqual({ tour: first.tour, repeated: true });
    expect(book.tours).toHaveLength(1);
  });

  it("keeps the slot when the calendar is down, then confirms after it recovers", async () => {
    const { calendar, book } = desk();
    calendar.setMode("down");
    const { tour } = await book.book(request(), "k");
    expect(tour.status).toBe("waiting for calendar");
    await expect(book.book(request(), "other")).rejects.toMatchObject({ status: 409 });
    calendar.setMode("healthy");
    expect(await book.retryWaiting()).toEqual([tour]);
    expect(tour.status).toBe("confirmed");
    expect(calendar.entries.size).toBe(1);
  });

  it("stops calling a failing calendar for a while", async () => {
    const { calendar, book, later } = desk();
    calendar.setMode("down");
    for (const time of ["10:00", "11:00", "13:00"]) await book.book(request(home.id, time), time);
    expect(calendar.breakerOpen).toBe(true);
    const { tour } = await book.book(request(home.id, "14:00"), "4");
    expect(tour.attempts).toBe(0);
    later(5000);
    expect(calendar.breakerOpen).toBe(false);
  });

  it("refuses bad input", async () => {
    const { book } = desk();
    await expect(book.book({ ...request(), email: "nope" }, "a")).rejects.toMatchObject({ status: 400 });
    await expect(book.book({ ...request(), name: " " }, "b")).rejects.toMatchObject({ status: 400 });
    await expect(book.book({ ...request(), time: "03:00" }, "c")).rejects.toMatchObject({ status: 400 });
    await expect(book.book({ ...request(), homeId: "H-0" }, "d")).rejects.toMatchObject({ status: 404 });
  });
});
