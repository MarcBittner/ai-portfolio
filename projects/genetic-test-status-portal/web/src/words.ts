const day = new Intl.DateTimeFormat('en-US', { weekday: 'short', month: 'short', day: 'numeric', timeZone: 'UTC' })

export function range(from: string, to: string): string {
  return `${day.format(new Date(from))} to ${day.format(new Date(to))}`
}

export const eventNames: Record<string, string> = {
  KIT_SENT: 'Kit shipped',
  SAMPLE_RECEIVED: 'Sample received',
  ANALYSIS_STARTED: 'Analysis started',
  RESULTS_RELEASED: 'Results released',
  SAMPLE_REJECTED: 'Sample rejected',
}

export const outcomeNames: Record<string, string> = {
  applied: 'Applied',
  duplicate: 'Duplicate, ignored',
  stale: 'Out of date, ignored',
}

const next: Record<string, string> = {
  'Test ordered': 'KIT_SENT',
  'Collection kit sent': 'SAMPLE_RECEIVED',
  'Sample received': 'ANALYSIS_STARTED',
  'Being analyzed': 'RESULTS_RELEASED',
}

export function nextEvent(stage: string): string | null {
  return next[stage] ?? null
}
