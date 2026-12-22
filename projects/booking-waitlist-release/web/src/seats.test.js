import { expect, test } from 'vitest'
import { seatSummary } from './seats.js'

test('a class holding more seats than it has is reported as oversold', () => {
  expect(seatSummary({ capacity: 8, seats_booked: 10 })).toEqual({ tone: 'over', text: 'Oversold by 2' })
})

test('full and open classes read differently, with a singular seat', () => {
  expect(seatSummary({ capacity: 4, seats_booked: 4 }).text).toBe('Full')
  expect(seatSummary({ capacity: 8, seats_booked: 7 }).text).toBe('1 seat left')
})
