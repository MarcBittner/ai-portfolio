import { STEPS } from './quickstart'

// Developers reaching each quickstart step, per platform. Invented.
const DATA = {
  'Node.js': { now: [640, 602, 571, 441, 429, 388], before: [590, 548, 502, 356, 341, 297], minutes: 11 },
  'React Native': { now: [512, 430, 301, 262, 251, 214], before: [455, 371, 238, 201, 190, 155], minutes: 27 },
  Swift: { now: [188, 161, 118, 101, 96, 79], before: [151, 126, 86, 72, 69, 55], minutes: 34 },
  Kotlin: { now: [214, 187, 139, 117, 112, 95], before: [176, 150, 101, 84, 80, 66], minutes: 31 },
  Bare: { now: [97, 80, 66, 41, 38, 30], before: [88, 70, 55, 33, 30, 22], minutes: 22 },
}
export const PLATFORMS = Object.keys(DATA)
export const TARGET = 0.6

const counts = (platform: string, window: 'now' | 'before') =>
  platform === 'All platforms'
    ? STEPS.map((_, i) => Object.values(DATA).reduce((n, d) => n + d[window][i], 0))
    : DATA[platform as keyof typeof DATA][window]

export function lostAt(platform: string, step: number): number {
  const c = counts(platform, 'now')
  return step === 0 ? 0 : c[step - 1] - c[step]
}

export function funnel(platform: string) {
  const now = counts(platform, 'now')
  const before = counts(platform, 'before')
  const losses = now.map((n, i) => (i === 0 ? 0 : now[i - 1] - n))
  const worst = losses.indexOf(Math.max(...losses))
  return {
    platform,
    target: TARGET,
    activation: now[5] / now[0],
    previousActivation: before[5] / before[0],
    started: now[0],
    activated: now[5],
    medianMinutes: platform === 'All platforms' ? null : DATA[platform as keyof typeof DATA].minutes,
    worst,
    steps: STEPS.map((step, i) => ({ step, reached: now[i], lost: losses[i], share: now[i] / now[0] })),
    platforms: PLATFORMS.map((p) => {
      const c = counts(p, 'now')
      const b = counts(p, 'before')
      return { platform: p, started: c[0], activation: c[5] / c[0], previous: b[5] / b[0] }
    }),
  }
}
