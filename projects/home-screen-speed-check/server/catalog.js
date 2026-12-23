const ROWS = ['Trending tonight', 'New this week', 'Crime stories', 'Comedy', 'Late night thrillers', 'Family movie night',
  'Science fiction', 'Documentaries', 'Reality', 'Classic westerns', 'Romance', 'Action', 'Anime', 'Horror', 'Cooking', 'Sports stories']
const FIRST = ['Silent', 'Copper', 'Midnight', 'Paper', 'Northern', 'Hollow', 'Electric', 'Second', 'Glass', 'Wild', 'Quiet', 'Last']
const SECOND = ['Harbor', 'Signal', 'Orchard', 'Frontier', 'Letter', 'Kitchen', 'Summit', 'Tide', 'Motel', 'Lantern', 'Highway']

export const TITLES_PER_ROW = 24

function title(id) {
  return {
    id,
    name: `${FIRST[(id * 7) % FIRST.length]} ${SECOND[(id * 5) % SECOND.length]}`,
    year: 1990 + (id % 35),
    minutes: 42 + ((id * 13) % 90),
  }
}

export function allRows(continueWatching = false) {
  const rows = ROWS.map((name, r) => ({
    id: `r${r}`,
    name,
    titles: Array.from({ length: TITLES_PER_ROW }, (_, i) => title(r * TITLES_PER_ROW + i)),
  }))
  if (continueWatching) {
    rows.unshift({
      id: 'continue',
      name: 'Continue watching',
      titles: Array.from({ length: 8 }, (_, i) => ({ ...title(1000 + i), progress: 15 + ((i * 23) % 70) })),
    })
  }
  return rows
}

export function page(offset, limit, continueWatching) {
  const rows = allRows(continueWatching)
  const from = Math.max(0, Math.trunc(offset) || 0)
  const size = Math.min(rows.length, Math.max(1, Math.trunc(limit) || rows.length))
  return { total: rows.length, offset: from, rows: rows.slice(from, from + size) }
}

export const ART_KB = { full: 24, fit: 8, sharpFull: 36, sharpFit: 12 }

export function artwork(id, { fit = false, sharp = false } = {}) {
  const key = sharp ? (fit ? 'sharpFit' : 'sharpFull') : fit ? 'fit' : 'full'
  const hue = (id * 47) % 360
  const head = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 150 100"><rect width="150" height="100" fill="hsl(${hue} 55% 28%)"/><circle cx="${30 + (id % 90)}" cy="${25 + (id % 40)}" r="${14 + (id % 18)}" fill="hsl(${(hue + 40) % 360} 70% 55%)"/><path d="M0 100L60 ${45 + (id % 30)}L150 100Z" fill="hsl(${hue} 45% 16%)"/><!--`
  const tail = '--></svg>'
  // Padded to the weight a real poster of this kind would have.
  return head + 'x'.repeat(ART_KB[key] * 1024 - head.length - tail.length) + tail
}
