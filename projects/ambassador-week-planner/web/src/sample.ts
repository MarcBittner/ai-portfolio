import type { Person, Program } from './rules'

export const SETTINGS = { ratio: 1, share: 40, seats: 12, sessionHours: 1.5 }
const FIRST = 'Amara Bilal Chiara Dario Elif Femi Greta Hana Idris Joana Kofi Lena Mateo Nadia Omar Priya Quinn Rosa Samir Tara Umar Vera Wanda Yusuf Zoe Anton Beata Cyrus Delia Emre'.split(' ')
const LAST = 'Aldana Brandt Cole Dufour Eklund Farah Gomes Haddad Ivers Jansen Kaya Lindt Moreau Nkosi Ostrov Parekh Rahal Soto Tamm Ueda Varga Wolde Yilmaz Zeman'.split(' ')

// One letter group per ambassador: the agreed hours, then p = approval pending, t = not trained as a trainer,
// c = no peer coaching yet, q = no hours for two weeks, o = above 4 hours for two weeks.
const TEAMS: Record<string, { role: string; people: string }> = {
  Operations: { role: 'Shift planner', people: '4 4 3 4 4 3 4 4 4 3 4 4 3 4 3' },
  Sales: { role: 'Account manager', people: '4 3 4 4 3 4o 4 3 3 4t 4t 4c 3p' },
  'Customer Service': { role: 'Team lead', people: '3 4 4 3 4p 4p 4q 3t' },
  Finance: { role: 'Controller', people: '3 2 2 3 3 2' },
  IT: { role: 'Service owner', people: '4 4 3 4 4' },
  Marketing: { role: 'Campaign manager', people: '4 4 4 3 4' },
  'Human Resources': { role: 'People partner', people: '4 4 4q' },
  Legal: { role: 'Contract specialist', people: '3 4' },
  Claims: { role: 'Claims handler', people: '4 4 3 4 4 4 3 4 4 4' },
  Underwriting: { role: 'Underwriter', people: '4 3 4p 4t 4 3' },
  Actuarial: { role: 'Analyst', people: '4' },
  'Broker Service': { role: 'Desk lead', people: '4 4 4t 4t 3q' },
  Compliance: { role: 'Reviewer', people: '3p 4' }
}

let count = 0
function team(dept: string): Person[] {
  const t = TEAMS[dept]
  return t.people.split(' ').map((code, i) => {
    const n = count++, has = (c: string) => code.includes(c), agreed = +code[0]
    return {
      id: `a${n + 1}`, name: `${FIRST[n % FIRST.length]} ${LAST[(n * 7 + 3) % LAST.length]}`, dept, role: t.role,
      approved: !has('p'), prompting: true, coaching: !has('c'), trainer: !has('t') && !has('c'), agreed,
      hours: has('q') ? [0, 0] : has('o') ? [6, 5.5] : has('p') ? [0.5, 0.5] : [agreed - (i % 3) * 0.5, agreed - ((i + 1) % 3) * 0.5]
    }
  })
}

const dept = (name: string, people: number, signOff: Program['depts'][0]['signOff'] = 'yes', question: Program['depts'][0]['question'] = null) => ({ name, people, signOff, question, must: false })

export function sample(): Program[] {
  count = 0
  const make = (id: string, title: string, hours: number, depts: Program['depts']): Program => ({
    id, title, send: '2027-02-25', windowEnd: '2027-03-11', hours, spent: 0, noCatchUp: false,
    settings: { ...SETTINGS }, depts, people: depts.flatMap(d => team(d.name))
  })
  return [
    make('freight', 'Freight company', 4, [
      dept('Operations', 1400), dept('Sales', 1100), dept('Customer Service', 700), dept('Finance', 600),
      dept('IT', 500, 'yes', { text: 'May I paste customer addresses into a prompt?', days: 6 }),
      dept('Marketing', 400), dept('Human Resources', 300), dept('Legal', 200, 'changed')
    ]),
    make('insurer', 'Insurance company', 4, [
      dept('Claims', 900), dept('Underwriting', 600, 'waiting'), dept('Broker Service', 500),
      dept('Actuarial', 200), dept('Compliance', 200, 'yes', { text: 'Are prompts kept, and for how long?', days: 4 })
    ])
  ]
}
