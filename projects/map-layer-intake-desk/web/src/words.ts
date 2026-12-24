import { type Check, length, LIMITS, measured, type Score } from './diagnose'
import { farDistance, median } from './geo'
import type { Reading } from './readings'
import { people, type Reviewed } from './workspace'

export const metres = length
export const count = (n: number, one: string, many = `${one}s`): string => `${n.toLocaleString('en-US')} ${n === 1 ? one : many}`
export const readingText = (r: Reading): string => (r.slip ? `${r.name}; ${r.slip}` : r.name)
const names = (rows: { name: string }[]): string => {
  const shown = rows.slice(0, 4).map((r) => r.name)
  if (rows.length > 4) return `${shown.join(', ')} and ${rows.length - 4} more`
  return shown.length > 1 ? `${shown.slice(0, -1).join(', ')} and ${shown.at(-1)}` : shown.join('')
}

/** A slip that all readings share is said once. */
function fitsText(fits: Score[]): string {
  const slip = fits[0].reading.slip
  const shared = fits.every((s) => s.reading.slip === slip)
  const list = fits.map((s) => (shared ? s.reading.name : readingText(s.reading))).join(', or ')
  return `It could be ${list}.` + (shared && slip ? ` In both cases ${slip}.`.replace('both', fits.length === 2 ? 'both' : 'all') : '')
}

/** How far the points move between the file as sent and the reading that fits, in metres. */
export function moved(c: Check): number | null {
  if (!c.asSent || !c.best) return null
  const steps = c.best.at.flatMap((p, i) => {
    const q = c.asSent!.at[i]
    return p && q ? [farDistance(p, q)] : []
  })
  return steps.length ? median(steps) : null
}

export function headline(f: Reviewed): { title: string; text: string } {
  const { check: c, layer } = f
  const best = c.best && readingText(c.best.reading)
  const step = moved(c)
  switch (c.kind) {
    case 'as-labelled':
      return { title: 'The label is right', text: `The numbers are ${best}, as the file says.` }
    case 'mislabelled':
      return {
        title: 'The label is wrong',
        text: `The file says ${layer.label.text}. The numbers are ${best}.`,
      }
    case 'identified':
      if (c.best === c.asSent) return { title: 'Nothing to correct', text: `No label, but the numbers fit ${best}.` }
      return {
        title: step !== null && step < 5000 ? `The points look right but sit ${metres(step)} off` : 'No label, and one reading fits',
        text: `The file says ${layer.label.text}. The numbers are ${best}.`,
      }
    case 'unsettled':
      return {
        title: `${c.fits.length} readings fit, and the file cannot say which`,
        text:
          `${fitsText(c.fits)} ` +
          (measured(c.fits[0])
            ? 'The known positions do not tell them apart.'
            : `Fewer than ${LIMITS.controls} of its sites are already on the map, so nothing can prove one of them.`) +
          ' A site is held only if the choice changes its answer.',
      }
    case 'shifted':
      return {
        title: 'All points are off by the same step',
        text: `The known sites sit ${metres(c.nearest!.shift)} from where they are, all in one direction. No system this desk knows explains it.`,
      }
    case 'scattered': {
      const offs = [...c.nearest!.off.values()]
      return {
        title: 'No correction can repair this file',
        text:
          `${count(offs.length, 'known site')} ${offs.length === 1 ? 'is' : 'are'} ${metres(Math.min(...offs))} to ${metres(Math.max(...offs))} off, each in its own direction. ` +
          'A wrong coordinate system moves all points together. This looks like addresses placed at a street or ZIP code center.',
      }
    }
    case 'nowhere':
      return {
        title: `The points do not land in ${layer.areaName}`,
        text: `${count(c.tried.length, 'reading')} tried. None puts ${LIMITS.share * 100}% of the points there. Check the area, or ask the sender.`,
      }
  }
}

/** What a map would show if the file were loaded without this check. */
export function asSentText(f: Reviewed): string {
  const { check: c, layer, wrong } = f
  const first = layer.rows[0]
  const drawn = c.asSent?.at.filter((p) => p !== null).length ?? 0
  if (drawn * 2 < layer.rows.length)
    return `Nothing can be drawn: ${first.x.toLocaleString('en-US')} is not a longitude.`
  if (c.best === c.asSent && c.best) return 'The dots are where the facilities are.'
  const step = moved(c)
  if (step !== null && step > 5000)
    return `Every dot lands about ${Math.round(step / 1000).toLocaleString('en-US')} km away.`
  if (!c.best) return 'The dots look plausible, but a site near the zone edge can appear on the wrong side.'
  const parts = [
    wrong.missed.length && `${names(wrong.missed)} would not be told to leave (${count(people(wrong.missed), 'person', 'people')})`,
    wrong.needless.length && `${names(wrong.needless)} would be told for nothing`,
  ].filter(Boolean)
  return parts.length ? `${parts.join('. ')}.` : 'The dots are off, but nobody new would be told wrongly.'
}

export function proof(s: Score, f: Reviewed): string {
  const area = `${s.inArea} of ${f.layer.rows.length} points land in ${f.layer.areaName}`
  return measured(s)
    ? `${area}. ${count(s.compared, 'site')} already on the map ${s.compared === 1 ? 'agrees' : 'agree'} with it: common offset ${metres(s.shift)}, scatter ${metres(s.scatter)}.`
    : `${area}. No measurement of the error is possible, so each position counts as give or take ${metres(LIMITS.match)}.`
}

/** The rows of the evidence table: the file as sent, what fits, then the nearest misses. */
export function evidence(c: Check): Score[] {
  const rest = c.tried
    .filter((s) => s !== c.asSent && !c.fits.includes(s) && s.inArea > 0)
    .sort((a, b) => b.inArea - a.inArea || (a.shift || 0) - (b.shift || 0))
  const lead = [c.asSent, ...c.fits].filter((s): s is Score => s !== null)
  return [...new Set([...lead, ...rest])].slice(0, Math.max(4, lead.length))
}

export function note(f: Reviewed): string {
  const h = headline(f)
  const ask =
    f.check.kind === 'scattered'
      ? 'Please send positions measured on site or taken from parcels, not from an address lookup.'
      : f.check.kind === 'unsettled'
        ? `Please tell us the datum and coordinate system the positions were collected in, or send ${LIMITS.controls} sites whose exact position is known.`
        : 'Please send the file again with the name or EPSG number of its coordinate system.'
  return [
    `About your file "${f.title}" with ${count(f.layer.rows.length, 'point')}:`,
    '',
    `${h.title}. ${h.text}`,
    '',
    ask,
    'Please keep the facility IDs as they are, so that we can compare.',
  ].join('\n')
}
