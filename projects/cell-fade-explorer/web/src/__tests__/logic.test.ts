import { dipVerdict, status, windowFromRelayout } from '../logic'

test('reads both shapes of a zoom event and ignores y-only changes', () => {
  expect(windowFromRelayout({ 'xaxis.range[0]': -5, 'xaxis.range[1]': 20 })).toEqual({ start: 0, end: 20 })
  expect(windowFromRelayout({ 'xaxis.range': [3, 9] })).toEqual({ start: 3, end: 9 })
  expect(windowFromRelayout({ 'xaxis.autorange': true })).toBeNull()
  expect(windowFromRelayout({ 'yaxis.range[0]': 1 })).toBeUndefined()
})

test('says whether a sudden dip is drawn or hidden', () => {
  expect(dipVerdict(400, 0)).toBe('hidden')
  expect(dipVerdict(400, 400)).toBe('drawn')
  expect(dipVerdict(6, 0)).toBe('none')
})

test('a dropout outranks a knee', () => {
  expect(status({ dropoutCycles: [1], kneeCycle: 2 })).toBe('Dropout')
  expect(status({ dropoutCycles: [], kneeCycle: 2 })).toBe('Knee')
  expect(status({ dropoutCycles: [], kneeCycle: null })).toBe('Steady')
})
