export const TILE = 150
export const GAP = 10

export function visibleRange(scrollLeft, width, count, spare = 1) {
  const step = TILE + GAP
  const start = Math.max(0, Math.floor(scrollLeft / step) - spare)
  const end = Math.min(count, Math.ceil((scrollLeft + width) / step) + spare)
  return [start, Math.max(start, end)]
}

export function move(rows, at, key) {
  let { row, col } = at
  if (key === 'ArrowLeft') col -= 1
  else if (key === 'ArrowRight') col += 1
  else if (key === 'ArrowUp') row -= 1
  else if (key === 'ArrowDown') row += 1
  row = Math.min(rows.length - 1, Math.max(0, row))
  col = Math.min(rows[row].titles.length - 1, Math.max(0, col))
  return { row, col }
}
