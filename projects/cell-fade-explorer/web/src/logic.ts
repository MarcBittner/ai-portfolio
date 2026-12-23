export type Window = { start: number; end: number } | null

/** Plotly relayout event to a time window. undefined means the x axis did not change. */
export function windowFromRelayout(event: Record<string, unknown>): Window | undefined {
  if (event['xaxis.autorange']) return null
  const range = event['xaxis.range'] as unknown[] | undefined
  const start = Number(event['xaxis.range[0]'] ?? range?.[0])
  const end = Number(event['xaxis.range[1]'] ?? range?.[1])
  if (!Number.isFinite(start) || !Number.isFinite(end) || end <= start) return undefined
  return { start: Math.max(0, start), end }
}

export const SUDDEN_DIP_MV = 50

export function dipVerdict(dipMv: number, shownMv: number): 'none' | 'drawn' | 'hidden' {
  if (dipMv < SUDDEN_DIP_MV) return 'none'
  return shownMv < dipMv * 0.8 ? 'hidden' : 'drawn'
}

export function status(cell: { dropoutCycles: number[]; kneeCycle: number | null }): 'Dropout' | 'Knee' | 'Steady' {
  if (cell.dropoutCycles.length) return 'Dropout'
  return cell.kneeCycle === null ? 'Steady' : 'Knee'
}
