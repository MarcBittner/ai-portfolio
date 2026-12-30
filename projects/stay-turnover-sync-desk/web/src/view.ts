export type Booking = { ref: string; channel: string; arrive: number; depart: number; guests: number };
export type Home = { id: string; name: string; sleeps: number; nightly: number; bookings: Booking[] };
export type Issue = { id: string; kind: string; home: string; ref: string; why: string; fix: { text: string; cost: number; how: string } };
export type Desk = {
  homes: Home[];
  issues: Issue[];
  log: { event_id: string; channel: string; ref: string; version: number; kind: string; outcome: string }[];
  audit: { id: string; ran: boolean; text: string; cost?: number }[];
  spent: number;
  stays: number;
  blocks: number;
  clear: boolean;
};

/** Overlapping stays go on separate lines so both can be read. Bookings arrive sorted by arrival. */
export function lanes(bookings: Booking[]): { booking: Booking; lane: number; clash: boolean }[] {
  const ends: number[] = [];
  return bookings.map((booking) => {
    let lane = ends.findIndex((end) => end <= booking.arrive);
    if (lane < 0) lane = ends.length;
    ends[lane] = booking.depart;
    const clash = bookings.some((o) => o !== booking && o.arrive < booking.depart && booking.arrive < o.depart);
    return { booking, lane, clash };
  });
}
