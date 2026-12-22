export function seatSummary({ capacity, seats_booked: booked }) {
  if (booked > capacity) return { tone: 'over', text: `Oversold by ${booked - capacity}` }
  if (booked === capacity) return { tone: 'full', text: 'Full' }
  const left = capacity - booked
  return { tone: 'open', text: `${left} ${left === 1 ? 'seat' : 'seats'} left` }
}

export const waiting = (session) => session.bookings.filter((b) => b.status === 'waitlisted')
export const booked = (session) => session.bookings.filter((b) => b.status === 'booked')
