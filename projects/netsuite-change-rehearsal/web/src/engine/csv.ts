export type Row = Record<string, string>

export const MAX_ORDERS = 1000
const NEEDED = ['tranid', 'source', 'trandate', 'entity', 'total', 'shipstate']

function cells(text: string): string[][] {
  const rows: string[][] = []
  let row: string[] = []
  let cell = ''
  let quoted = false
  const endRow = () => {
    row.push(cell.trim())
    if (row.some((c) => c !== '')) rows.push(row)
    row = []
    cell = ''
  }
  for (let i = 0; i < text.length; i++) {
    const ch = text[i]
    if (quoted) {
      if (ch === '"' && text[i + 1] === '"') cell += text[++i]
      else if (ch === '"') quoted = false
      else cell += ch
    } else if (ch === '"') quoted = true
    else if (ch === ',') {
      row.push(cell.trim())
      cell = ''
    } else if (ch === '\n') endRow()
    else if (ch !== '\r') cell += ch
  }
  if (quoted) throw new Error('Orders: a quoted cell is never closed.')
  endRow()
  return rows
}

export function parseOrders(text: string): { columns: string[]; rows: Row[] } {
  const [head, ...body] = cells(text.replace(/^\uFEFF/, ''))
  if (!head) throw new Error('Orders: the list is empty.')
  const columns = head.map((h) => h.toLowerCase())
  const missing = NEEDED.filter((n) => !columns.includes(n))
  if (missing.length) throw new Error(`Orders: the first row has no column ${missing.join(', ')}.`)
  if (new Set(columns).size < columns.length) throw new Error('Orders: two columns have the same name.')
  if (!body.length) throw new Error('Orders: there is a header but no order.')
  if (body.length > MAX_ORDERS) throw new Error(`Orders: ${body.length} rows, the limit is ${MAX_ORDERS}.`)
  const seen = new Set<string>()
  const rows = body.map((line, i) => {
    const at = `Orders, row ${i + 2}`
    if (line.length > columns.length) throw new Error(`${at}: ${line.length} cells for ${columns.length} columns.`)
    const row: Row = Object.fromEntries(columns.map((c, n) => [c, line[n] ?? '']))
    if (!row.tranid) throw new Error(`${at}: tranid is blank.`)
    if (seen.has(row.tranid)) throw new Error(`${at}: ${row.tranid} appears twice.`)
    seen.add(row.tranid)
    if (!/^\d+(\.\d+)?$/.test(row.total)) throw new Error(`${at}: total "${row.total}" is not a plain number.`)
    if (!/^\d{4}-\d\d-\d\d$/.test(row.trandate)) throw new Error(`${at}: trandate must look like 2026-03-02.`)
    return row
  })
  return { columns, rows }
}
