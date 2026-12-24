import { AgentCalendar } from "./calendar";
import { HOMES } from "./homes";

export const TIMES = ["10:00", "11:00", "13:00", "14:00", "15:00", "16:00"];

export interface Tour {
  id: string;
  homeId: string;
  street: string;
  agent: string;
  day: string;
  time: string;
  name: string;
  email: string;
  status: "confirmed" | "waiting for calendar";
  attempts: number;
  note: string;
}

export class BookingError extends Error {
  constructor(
    public status: 400 | 404 | 409,
    message: string,
    public openSlots: { day: string; time: string }[] = [],
  ) {
    super(message);
  }
}

export function tourDays(now: Date = new Date()): string[] {
  return [1, 2, 3].map((ahead) => new Date(now.getTime() + ahead * 86_400_000).toISOString().slice(0, 10));
}

export interface BookingRequest {
  homeId: string;
  day: string;
  time: string;
  name: string;
  email: string;
}

export class TourBook {
  readonly tours: Tour[] = [];
  /** agent|day|time: an agent cannot be in two homes at once. */
  private taken = new Map<string, string>();
  private keys = new Map<string, string>();
  private inFlight = new Set<string>();

  constructor(readonly calendar: AgentCalendar) {}

  private slot(agent: string, day: string, time: string) {
    return `${agent}|${day}|${time}`;
  }

  openSlots(homeId: string) {
    const home = HOMES.find((h) => h.id === homeId);
    if (!home) throw new BookingError(404, "That home is not listed.");
    return tourDays().map((day) => ({ day, times: TIMES.filter((time) => !this.taken.has(this.slot(home.agent, day, time))) }));
  }

  private alternatives(homeId: string) {
    return this.openSlots(homeId)
      .flatMap((d) => d.times.map((time) => ({ day: d.day, time })))
      .slice(0, 3);
  }

  async book(input: BookingRequest, key: string): Promise<{ tour: Tour; repeated: boolean }> {
    const earlier = this.tours.find((t) => t.id === this.keys.get(key));
    if (earlier) return { tour: earlier, repeated: true };

    const home = HOMES.find((h) => h.id === input.homeId);
    if (!home) throw new BookingError(404, "That home is not listed.");
    const name = input.name.trim();
    if (!name || name.length > 60) throw new BookingError(400, "Enter your name (up to 60 characters).");
    if (input.email.length > 80 || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(input.email)) throw new BookingError(400, "Enter a valid email address.");
    if (!tourDays().includes(input.day) || !TIMES.includes(input.time)) throw new BookingError(400, "Pick one of the offered times.");
    if (this.tours.length >= 100) throw new BookingError(409, "This sample desk is full. Press Reset sample data.");

    // Claimed before the first await, so two requests cannot both pass the check.
    const slot = this.slot(home.agent, input.day, input.time);
    if (this.taken.has(slot)) {
      throw new BookingError(409, `${home.agent} is already booked at ${input.time} on ${input.day}.`, this.alternatives(home.id));
    }
    const tour: Tour = {
      id: `T-${1001 + this.tours.length}`,
      homeId: home.id,
      street: home.street,
      agent: home.agent,
      day: input.day,
      time: input.time,
      name,
      email: input.email,
      status: "waiting for calendar",
      attempts: 0,
      note: "",
    };
    this.taken.set(slot, tour.id);
    this.keys.set(key, tour.id);
    this.tours.push(tour);
    await this.sync(tour);
    return { tour, repeated: false };
  }

  private async sync(tour: Tour) {
    if (tour.status === "confirmed" || this.inFlight.has(tour.id)) return false;
    this.inFlight.add(tour.id);
    try {
      const skipped = this.calendar.breakerOpen;
      const result = await this.calendar.add(tour.id);
      if (!skipped) tour.attempts += 1;
      tour.note = result.reason;
      if (result.ok) tour.status = "confirmed";
      return result.ok;
    } finally {
      this.inFlight.delete(tour.id);
    }
  }

  waiting() {
    return this.tours.filter((t) => t.status !== "confirmed");
  }

  /** One tour at a time, stopping at the first failure so a sick calendar is not flooded. */
  async retryWaiting(): Promise<Tour[]> {
    const done: Tour[] = [];
    if (this.calendar.breakerOpen) return done;
    for (const tour of this.waiting()) {
      if (!(await this.sync(tour))) break;
      done.push(tour);
    }
    return done;
  }
}
