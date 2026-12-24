// Reads the ambassador directory as it is copied out of a sheet: tabs, commas or semicolons.
import type { Dept, Person, Program } from './rules'

const COLUMNS = {
  name: ['name', 'ambassador'], dept: ['department', 'function', 'team'], role: ['role', 'title'],
  approved: ['manager approval', 'approved', 'manager approved'], prompting: ['prompting'], coaching: ['peer coaching', 'coaching'],
  trainer: ['train the trainer', 'train-the-trainer', 'trainer'], agreed: ['agreed hours', 'hours agreed'],
  last: ['hours last week', 'last week'], before: ['hours week before', 'week before']
}
type Key = keyof typeof COLUMNS
const HEADS: Record<Key, string> = {
  name: 'Name', dept: 'Department', role: 'Role', approved: 'Manager approval', prompting: 'Prompting', coaching: 'Peer coaching',
  trainer: 'Train the trainer', agreed: 'Agreed hours', last: 'Hours last week', before: 'Hours week before'
}
const YES = ['yes', 'y', 'true', '1', 'x', 'done', 'approved'], NO = ['no', 'n', 'false', '0', '', 'pending', 'open', '-']
export const MAX_ROWS = 1000

function cells(text: string, sep: string): string[][] {
  const rows: string[][] = [[]]
  let cell = '', quoted = false
  for (let i = 0; i < text.length; i++) {
    const c = text[i]
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') { cell += '"'; i++ } else if (c === '"') quoted = false
      else cell += c
    } else if (c === '"' && cell === '') quoted = true
    else if (c === sep) { rows[rows.length - 1].push(cell.trim()); cell = '' }
    else if (c === '\n') { rows[rows.length - 1].push(cell.trim()); cell = ''; rows.push([]) }
    else if (c !== '\r') cell += c
  }
  rows[rows.length - 1].push(cell.trim())
  return rows
}

export interface Directory { people: Person[]; empty: string[]; errors: string[] }
export const COLUMN_NAMES = Object.values(HEADS)

/** A line with only a department stands for one that has no ambassador yet. */
export function read(text: string): Directory {
  const first = text.slice(0, (text + '\n').indexOf('\n'))
  const sep = ['\t', ';', ','].reduce((a, b) => (first.split(b).length > first.split(a).length ? b : a))
  const [head, ...rows] = cells(text, sep)
  const at = {} as Record<Key, number>
  const errors: string[] = []
  for (const k of Object.keys(COLUMNS) as Key[]) at[k] = head.findIndex(h => COLUMNS[k].includes(h.toLowerCase()))
  const missing = (Object.keys(COLUMNS) as Key[]).filter(k => at[k] < 0 && k !== 'role')
  if (missing.length) return { people: [], empty: [], errors: [`The first line needs these column names too: ${missing.map(k => HEADS[k]).join(', ')}.`] }
  const filled = rows.map((r, i) => ({ r, line: i + 2 })).filter(x => x.r.some(c => c !== ''))
  if (!filled.length) return { people: [], empty: [], errors: ['There is no ambassador under the first line.'] }
  if (filled.length > MAX_ROWS) return { people: [], empty: [], errors: [`At most ${MAX_ROWS} ambassadors.`] }
  const people: Person[] = [], empty: string[] = [], seen = new Map<string, number>()
  for (const { r, line } of filled) {
    const get = (k: Key) => (at[k] < 0 ? '' : r[at[k]] ?? '')
    const bad = (what: string) => { errors.push(`Line ${line}: ${what}`) }
    const flag = (k: Key) => {
      const v = get(k).toLowerCase()
      if (!YES.includes(v) && !NO.includes(v)) bad(`${HEADS[k]} is "${get(k).slice(0, 30)}". Use yes or no.`)
      return YES.includes(v)
    }
    const num = (k: Key, max: number) => {
      const n = Number(get(k).replace(',', '.') || (k === 'agreed' ? NaN : 0))
      if (!(n >= 0 && n <= max)) bad(`${HEADS[k]} is "${get(k).slice(0, 30)}". Use a number from 0 to ${max}.`)
      return n
    }
    const name = get('name').slice(0, 80), dept = get('dept').slice(0, 60)
    if (dept && (Object.keys(COLUMNS) as Key[]).every(k => k === 'dept' || get(k) === '')) { empty.push(dept); continue }
    if (!name) bad('the name is empty.')
    if (!dept) bad('the department is empty.')
    const twin = seen.get(name.toLowerCase() + '|' + dept.toLowerCase())
    if (name && twin) bad(`${name} is already on line ${twin}.`)
    seen.set(name.toLowerCase() + '|' + dept.toLowerCase(), line)
    people.push({
      id: `d${line}`, name, dept, role: get('role').slice(0, 60), approved: flag('approved'), prompting: flag('prompting'), coaching: flag('coaching'),
      trainer: flag('trainer'), agreed: num('agreed', 20), hours: [num('last', 60), num('before', 60)]
    })
  }
  return errors.length ? { people: [], empty: [], errors } : { people, empty, errors }
}

export function write(people: Person[], depts: Dept[] = []): string {
  const yes = (b: boolean) => (b ? 'yes' : 'no')
  const here = people.filter(p => !p.lost), bare = depts.filter(d => !here.some(p => p.dept === d.name))
  return [COLUMN_NAMES, ...here.map(p => [
    p.name, p.dept, p.role, yes(p.approved), yes(p.prompting), yes(p.coaching), yes(p.trainer), p.agreed, p.hours[0], p.hours[1]]), ...bare.map(d => ['', d.name, '', '', '', '', '', '', '', ''])].map(r => r.join('\t')).join('\n')
}

/** The departments of the program that a new directory does not name. */
export const missing = (prog: Program, r: Directory) => {
  const named = new Set([...r.people.map(p => p.dept), ...r.empty].map(d => d.toLowerCase()))
  return prog.depts.map(d => d.name).filter(d => !named.has(d.toLowerCase()))
}

/** Puts a new directory into the program. Departments keep what was known about them; new ones wait for their size and their sign-off. */
export function load(prog: Program, people: Person[], empty: string[] = []): Program {
  const known = new Map(prog.depts.map(d => [d.name.toLowerCase(), d]))
  const names = new Map<string, string>()
  for (const d of [...people.map(p => p.dept), ...empty]) if (!names.has(d.toLowerCase())) names.set(d.toLowerCase(), known.get(d.toLowerCase())?.name ?? d)
  return {
    ...prog, spent: 0, noCatchUp: false,
    depts: [...names].map(([k, name]) => known.get(k) ?? { name, people: 0, signOff: 'waiting', question: null, must: false }),
    people: people.map(p => ({ ...p, dept: names.get(p.dept.toLowerCase())! }))
  }
}
