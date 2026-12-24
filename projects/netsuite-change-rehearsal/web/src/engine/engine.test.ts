import { describe, expect, it } from 'vitest'
import { sample } from '../sample'
import { parseOrders } from './csv'
import { diffLines, merge3 } from './diff'
import { evaluate, parseCondition, parseFeed } from './formula'
import { releaseNote } from './note'
import { rehearse } from './rehearse'
import { rehearseInWorker, type WorkerLike } from './run'
import type { Input, Report } from './types'

const only = (input: Input, ...ids: string[]) => ({ ...input, changes: input.changes.filter((c) => ids.includes(c.id)) })
const verdict = (r: Report, id: string) => r.verdicts.find((v) => v.id === id)!
const setFile = (input: Input, id: string, name: string, edit: (t: string) => string) => {
  const c = input.changes.find((x) => x.id === id)!
  c.files = c.files.map((f) => (f.name === name ? { name, text: edit(f.text) } : f))
  return input
}
const correct = (input: Input, ...ids: string[]) => {
  for (const id of ids) {
    const v = verdict(rehearse(input), id)
    input.changes.find((c) => c.id === id)!.files = v.correction!.files
  }
  return input
}
const WF = 'customworkflow_so_approval.xml'
const ids = (r: Report, id: string, kind: string) =>
  verdict(r, id).findings.filter((f) => f.kind === kind).flatMap((f) => f.orders.map((o) => o.id.replace('SO-41', '')))

describe('conditions', () => {
  const test = (text: string, rec: Record<string, string>) => evaluate(parseCondition(text), rec)
  it('follows AND before OR, brackets and NOT', () => {
    expect(test('{a} = 1 OR {a} = 2 AND {b} = 9', { a: '1', b: '0' })).toBe(true)
    expect(test('({a} = 1 OR {a} = 2) AND {b} = 9', { a: '1', b: '0' })).toBe(false)
    expect(test("NOT ({a} IN (1, 2)) AND {b} BETWEEN 1 AND 3", { a: '3', b: '3' })).toBe(true)
  })
  it('treats a blank as unknown, so <> does not match it and NOT does not rescue it', () => {
    expect(test("{kind} <> 'SAMPLE'", { kind: '' })).toBe(null)
    expect(test("NOT ({kind} = 'SAMPLE')", { kind: '' })).toBe(null)
    expect(test("{kind} IS NULL OR {kind} <> 'SAMPLE'", { kind: '' })).toBe(true)
    expect(test("{a} NOT IN (1, {kind})", { a: '2', kind: '' })).toBe(null)
  })
  it('refuses what it cannot read', () => {
    expect(() => test('{nope} = 1', { a: '1' })).toThrow(/nope/)
    expect(() => parseCondition('{a} + 1 > 2')).toThrow(/cannot read/i)
    expect(() => parseCondition('{a} >')).toThrow()
    expect(() => parseFeed('SELECT id FROM transaction WHERE id IN (SELECT id FROM x)')).toThrow(/cannot read/i)
    expect(() => parseFeed('SELECT id FROM transaction GROUP BY id')).toThrow(/cannot read/i)
  })
  it('counts the ON part of a join as a filter', () => {
    const feed = parseFeed("SELECT t.id FROM transaction t JOIN transactionline tl ON tl.transaction = t.id AND tl.location = 12 WHERE t.status = 'SalesOrd:B'")
    const rec = { id: '1', transaction: '1', status: 'SalesOrd:B', location: '14' }
    expect(evaluate(feed, rec)).toBe(false)
    expect(evaluate(feed, { ...rec, location: '12' })).toBe(true)
  })
})

describe('the sample release, counted by hand from orders.csv', () => {
  it('today 38 of 40 orders reach the warehouse, the two over $25,000 wait', () => {
    const r = rehearse(sample())
    expect(r.today).toMatchObject({ arrived: 40, entered: 40, approved: 38, sent: 38, stopped: 0 })
  })
  it('advises CR-124 alone, and all five together would leave 2 orders', () => {
    const r = rehearse(sample())
    expect(r.release).toEqual(['CR-124'])
    expect(r.verdicts.map((v) => v.kind)).toEqual(['hold', 'hold', 'release', 'wait', 'hold'])
    expect(r.all).toMatchObject({ sent: 2, stopped: 33, stoppedValue: 96108.5 })
    expect(r.advice).toMatchObject({ sent: 38, stopped: 0 })
    expect(r.tried).toBe(32)
  })
  it('CR-118 stops 8 orders nobody asked to stop, worth $69,690, without an error', () => {
    const r = rehearse(sample())
    expect(ids(r, 'CR-118', 'stopped')).toEqual(['03', '05', '13', '14', '24', '27', '31', '36'])
    const orders = verdict(r, 'CR-118').findings[0].orders
    expect(orders.reduce((s, o) => s + o.total, 0)).toBe(69690)
    expect(orders.every((o) => !o.loud && o.stage === 'approved')).toBe(true)
  })
  it('CR-121 rejects the 32 connector orders and passes the typed ones', () => {
    const f = verdict(rehearse(sample()), 'CR-121').findings[0]
    expect(f.orders).toHaveLength(32)
    expect(f.orders.every((o) => o.loud && o.stage === 'enters')).toBe(true)
  })
  it('CR-126 is safe alone but undoes CR-124: 10 western orders worth $44,846.50 sit unseen', () => {
    const alone = rehearse(only(sample(), 'CR-126'))
    expect(alone.release).toEqual(['CR-126'])
    const r = rehearse(only(sample(), 'CR-124', 'CR-126'))
    const v = verdict(r, 'CR-126')
    expect(v.findings.map((f) => f.kind).sort()).toEqual(['overwritten', 'stopped'])
    expect(ids(r, 'CR-126', 'stopped')).toHaveLength(10)
    const total = v.findings.flatMap((f) => f.orders).reduce((s, o) => s + o.total, 0)
    expect(total).toBe(44846.5)
  })
  it('CR-129 gives one role both sides of a payment', () => {
    const v = verdict(rehearse(sample()), 'CR-129')
    expect(v.findings.map((f) => f.kind)).toEqual(['duties'])
    expect(v.findings[0].text).toMatch(/AP clerk/)
  })
})

describe('corrections', () => {
  it('each proposed correction makes its change safe, and then all five may go', () => {
    const input = correct(sample(), 'CR-118', 'CR-121', 'CR-126', 'CR-129')
    const r = rehearse(input)
    expect(r.release).toHaveLength(5)
    expect(r.all).toMatchObject({ entered: 40, sent: 31, stopped: 0 })
  })
  it('the credit hold correction keeps the $25,000 rule', () => {
    const input = correct(sample(), 'CR-118')
    const text = input.changes[0].files[0].text
    expect(text).toContain('({total} <= 25000) AND NOT ({customer.daysoverdue} > 0 AND {total} > 5000)')
  })
  it('turning AND into OR looks right but lets 2 orders over $25,000 through', () => {
    const input = setFile(sample(), 'CR-118', WF, (t) => t.replace('= 0 AND', '= 0 OR'))
    const r = rehearse(input)
    expect(verdict(r, 'CR-118').kind).toBe('hold')
    expect(ids(r, 'CR-118', 'loosened')).toEqual(['11', '33'])
  })
  it('the merged feed holds both edits', () => {
    const input = correct(sample(), 'CR-126')
    const feed = input.changes[3].files[0].text
    expect(feed).toContain('IN (12, 14)')
    expect(feed).toContain("<> 'SAMPLE'")
  })
  it('offers nothing when the correction would not pass', () => {
    const input = sample()
    input.changes[0].then = "{orderstatus} = 'Z'"
    const v = verdict(rehearse(input), 'CR-118')
    expect(v.correction).toBeUndefined()
    expect(v.findings[0].kind).toBe('stopped')
    expect(v.findings[0].orders).toHaveLength(11)
  })
  it('notices a change that breaks nothing and does nothing', () => {
    const input = setFile(only(sample(), 'CR-126'), 'CR-126', 'warehouse_feed.sql', (t) => t.replace('SAMPLE', 'SAMPLES'))
    expect(ids(rehearse(input), 'CR-126', 'missed')).toEqual(['10', '19', '28', '38'])
  })
})

describe('advice follows its inputs', () => {
  it('picks the change that is worth more when two clash', () => {
    const input = sample()
    input.changes[3].worth = 7000
    const r = rehearse(input)
    expect(r.release).toEqual(['CR-126'])
    expect(verdict(r, 'CR-124').kind).toBe('wait')
  })
  it('holds the credit rule when Finance cannot approve the busiest day', () => {
    const input = correct(sample(), 'CR-118')
    expect(rehearse(input).release).toContain('CR-118')
    input.capacity = 1
    const v = verdict(rehearse(input), 'CR-118')
    expect(v.kind).toBe('hold')
    expect(v.findings[0].kind).toBe('capacity')
    expect(v.findings[0].text).toMatch(/2026-03-04.*2 /)
  })
  it('names the one change behind a clash, not the whole release', () => {
    const r = rehearse(correct(sample(), 'CR-118', 'CR-121'))
    expect(r.release).toEqual(['CR-118', 'CR-121', 'CR-124'])
    expect(verdict(r, 'CR-126').clash).toEqual(['CR-124'])
  })
  it('finds a change that is only safe with another', () => {
    const input = sample()
    const west = input.changes[2]
    const feed = west.files.filter((f) => f.name === 'warehouse_feed.sql')
    west.files = west.files.filter((f) => f.name !== 'warehouse_feed.sql')
    input.changes = [west, { ...west, id: 'CR-125', who: '', then: '', files: feed, worth: 0 }]
    const r = rehearse(input)
    expect(r.release).toEqual(['CR-124', 'CR-125'])
    expect(verdict(r, 'CR-124').needs).toEqual(['CR-125'])
    expect(verdict(r, 'CR-125').needs).toEqual([])
  })
  it('a condition that drops blanks stops the orders without a kind', () => {
    const input = only(sample(), 'CR-126')
    input.orders = input.orders.replace('2026-03-06,STANDARD,\nSO-4104', '2026-03-06,,\nSO-4104')
    expect(ids(rehearse(input), 'CR-126', 'stopped')).toEqual(['03'])
  })
})

describe('what it cannot judge is held, never passed', () => {
  const broken = (name: string, text: string) => {
    const input = only(sample(), 'CR-124')
    input.changes[0].files = [...input.changes[0].files.filter((f) => f.name !== name), { name, text }]
    return verdict(rehearse(input), 'CR-124')
  }
  it.each([
    ['broken XML', 'customscript_so_route.xml', '<usereventscript><a></usereventscript>'],
    ['a saved search export', 'customsearch_x.xml', '<savedsearch scriptid="customsearch_x"><definition>H4sI</definition></savedsearch>'],
    ['a script that calls a search', 'so_route.js', "define(['N/search'], (s) => ({ beforeSubmit() { try { s.lookupFields({}) } catch (e) {} } }))"],
    ['a script that works after submit', 'so_route.js', 'define([], () => ({ afterSubmit() {} }))'],
    ['a script with a typing error', 'so_route.js', 'define([], () => ({ beforeSubmit( {} }))'],
    ['a script that reads a field the orders lack', 'so_route.js', "define([], () => ({ beforeSubmit(c) { c.newRecord.getValue('custbody_x') } }))"],
    ['a file of an unknown kind', 'notes.txt', 'hello'],
  ])('%s', (_label, name, text) => {
    const v = broken(name, text)
    expect(v.kind).toBe('hold')
    expect(v.findings.every((f) => f.kind === 'unreadable')).toBe(true)
  })
  const wf = (edit: (t: string) => string) => verdict(rehearse(setFile(only(sample(), 'CR-118'), 'CR-118', WF, edit)), 'CR-118')
  it.each([
    ['a start condition from the visual builder', '<initoncreate>', '<initcondition><formula></formula><parameters><parameter/></parameters><type>VISUAL_BUILDER</type></initcondition><initoncreate>'],
    ['a start condition from a saved search', '<initoncreate>', '<initsavedsearchcondition>[scriptid=customsearch_x]</initsavedsearchcondition><initoncreate>'],
    ['a workflow that skips a channel', '<initoncreate>', '<initcontexts>USERINTERFACE</initcontexts><initoncreate>'],
    ['a transition that waits for days', '<tostate>', '<waitdelay>2</waitdelay><waitunit>DAY</waitunit><tostate>'],
    ['a transition with a saved search', '<tostate>', '<initsavedsearchcondition>[scriptid=customsearch_x]</initsavedsearchcondition><tostate>'],
  ])('%s', (_label, at, text) => {
    expect(wf((t) => t.replace(at, text)).findings.map((f) => f.kind)).toEqual(['unreadable'])
  })
  it('a script that runs for some roles only', () => {
    const input = setFile(only(sample(), 'CR-124'), 'CR-124', 'customscript_so_route.xml', (t) => t.replace('<allroles>T', '<allroles>F'))
    expect(verdict(rehearse(input), 'CR-124').findings[0].text).toMatch(/roles/)
  })
  it('a script deployed for edits only does not run on a new order', () => {
    const input = setFile(only(sample(), 'CR-124'), 'CR-124', 'customscript_so_route.xml', (t) => t.replace('<isdeployed>', '<eventtype>EDIT</eventtype><isdeployed>'))
    expect(verdict(rehearse(input), 'CR-124').findings[0].kind).toBe('missed')
  })
  it('a rule on a field the connector maps from a column the orders lack', () => {
    const input = only(sample(), 'CR-126')
    input.orders = input.orders.replace('custbody_order_kind', 'other')
    input.changes[0].who = ''
    input.changes[0].then = ''
    expect(verdict(rehearse(input), 'CR-126').findings.map((f) => f.kind)).toEqual(['unreadable'])
  })
  it('a script marked as not finishing', () => {
    const input = { ...only(sample(), 'CR-124'), hung: ['so_route.js'] }
    expect(verdict(rehearse(input), 'CR-124').findings[0].text).toMatch(/did not finish/)
  })
  it('a change without files', () => {
    const input = only(sample(), 'CR-129')
    input.changes[0].files = []
    expect(verdict(rehearse(input), 'CR-129')).toMatchObject({ kind: 'hold', findings: [{ kind: 'unreadable' }] })
  })
  it('an unreadable production file leaves nothing to release', () => {
    const input = sample()
    input.production[0].text = '<workflow'
    const r = rehearse(input)
    expect(r.problems).toHaveLength(1)
    expect(r.release).toEqual([])
  })
})

describe('scripts', () => {
  const withScript = (body: string, contexts?: string) => {
    const input = only(sample(), 'CR-124')
    const c = input.changes[0]
    Object.assign(c, { who: '', then: '' })
    c.files = c.files.map((f) =>
      f.name === 'so_route.js'
        ? { ...f, text: body }
        : contexts && f.name === 'customscript_so_route.xml'
          ? { ...f, text: f.text.replace(/<executioncontext>.*</, `<executioncontext>${contexts}<`) }
          : f,
    )
    return rehearse(input)
  }
  const refuse =
    "define(['N/error'], (error) => ({ beforeSubmit() { throw error.create({ name: 'NO', message: 'PO number missing' }) } }))"
  it('an error raised by the script rejects the order and is quoted', () => {
    const f = verdict(withScript(refuse), 'CR-124').findings[0]
    expect(f.orders).toHaveLength(38)
    expect(f.orders[0].why).toContain('PO number missing')
  })
  it('runs only in the contexts it is deployed to', () => {
    expect(verdict(withScript(refuse, 'USERINTERFACE'), 'CR-124').findings[0].orders).toHaveLength(6)
  })
})

describe('text tools', () => {
  it('merges edits in different lines and refuses edits of the same line', () => {
    expect(merge3('a\nb\nc\nd', 'A\nb\nc\nd', 'a\nb\nc\nd\ne')).toBe('A\nb\nc\nd\ne')
    expect(merge3('a\nb', 'x\nb', 'y\nb')).toBe(null)
    expect(merge3('a\nb', 'x\nb', 'x\nb')).toBe('x\nb')
  })
  it('marks added and removed lines', () => {
    expect(diffLines('a\nb', 'a\nc').map((l) => l.mark + l.text)).toEqual([' a', '-b', '+c'])
  })
  it('reads quoted CSV cells and names the bad row', () => {
    const head = 'tranid,source,trandate,entity,total,shipstate\n'
    expect(parseOrders(head + 'A,WEB,2026-01-01,"Fern, Inc ""B""",5,CA\n').rows[0].entity).toBe('Fern, Inc "B"')
    expect(() => parseOrders('a,b\n1,2')).toThrow(/tranid/)
    expect(() => parseOrders(head + 'A,WEB,2026-01-01,x,lots,CA')).toThrow(/row 2.*total/i)
    expect(() => parseOrders(head + 'A,WEB,2026-01-01,x,5,CA\nA,WEB,2026-01-01,x,5,CA')).toThrow(/twice/)
    expect(() => parseOrders('')).toThrow()
  })
  it('refuses orders from a channel no connector file describes', () => {
    const input = sample()
    input.orders = input.orders.replace('SO-4101,WEB', 'SO-4101,FAX')
    expect(rehearse(input).problems[0]).toMatch(/FAX/)
  })
})

describe('release note', () => {
  it('says what goes, what waits and how to undo it', () => {
    const input = sample()
    const note = releaseNote(input, rehearse(input))
    expect(note).toContain('1. CR-124 Ship western orders from Reno')
    expect(note).toMatch(/put back today's version of warehouse_feed\.sql/)
    expect(note).toMatch(/remove customscript_so_route\.xml, so_route\.js/)
    expect(note).toMatch(/CR-118 Hold orders from past-due customers\n.*8 orders would stop by mistake/)
  })
  it('tells the partner which files were corrected here', () => {
    const input = correct(sample(), 'CR-118')
    const note = releaseNote(input, rehearse(input))
    expect(note).toMatch(/CR-118.*\n.*Only with these edits/)
    expect(note).toContain('+             <formula><![CDATA[({total} <= 25000) AND NOT')
  })
})

describe('release note, when changes share a file', () => {
  const all = () => correct(sample(), 'CR-118', 'CR-121', 'CR-126', 'CR-129')
  it('undoes CR-126 to the feed of CR-124, not to a feed without Reno', () => {
    const input = all()
    const note = releaseNote(input, rehearse(input))
    expect(note).toMatch(/4\. CR-126[\s\S]*?To undo: put back CR-124's version of warehouse_feed\.sql\./)
    expect(note).toMatch(/3\. CR-124.*\n   To undo: first undo CR-126, then .*put back today's version of warehouse_feed\.sql/)
  })
  it('shows a connector edit against the file of today, not as a new file', () => {
    const input = all()
    const note = releaseNote(input, rehearse(input))
    expect(note).toContain('web_store.json (not in what you sent; edit the version of today)')
    expect(note).toContain('custbody_sales_channel", "hardCodedValue": "Web store"')
    expect(note).not.toContain('"connector": "Web store"')
  })
  it('names a change that must go along', () => {
    const input = sample()
    const west = input.changes[2]
    const feed = west.files.filter((f) => f.name === 'warehouse_feed.sql')
    west.files = west.files.filter((f) => f.name !== 'warehouse_feed.sql')
    input.changes = [west, { ...west, id: 'CR-125', who: '', then: '', files: feed, received: feed, worth: 0 }]
    expect(releaseNote(input, rehearse(input))).toContain('Only safe together with CR-125.')
  })
})

describe('orders held on purpose', () => {
  it('counts 7 once all five are corrected: 3 past due and 4 samples', () => {
    const r = rehearse(correct(sample(), 'CR-118', 'CR-121', 'CR-126', 'CR-129'))
    expect(r.advice).toMatchObject({ sent: 31, asked: 7, stopped: 0 })
    expect(r.today.asked).toBe(0)
  })
})

describe('a script that never returns', () => {
  const fake = (hang: (input: Input) => boolean) => {
    const seen: Input[] = []
    const make = (): WorkerLike => {
      const w: WorkerLike = {
        onmessage: null,
        onerror: null,
        terminate() {},
        postMessage(input) {
          seen.push(input)
          queueMicrotask(() => {
            w.onmessage?.({ data: { started: 'so_route.js' } })
            if (!hang(input)) w.onmessage?.({ data: { report: rehearse(input) } })
          })
        },
      }
      return w
    }
    return { make, seen }
  }
  it('is cut off, named, and the rest is still judged', async () => {
    const { make, seen } = fake((i) => !i.hung?.length)
    const r = await rehearseInWorker(sample(), make, 10).result
    expect(seen).toHaveLength(2)
    expect(verdict(r, 'CR-124').findings[0].text).toMatch(/did not finish/)
    expect(r.release).toEqual(['CR-126'])
  })
  it('gives up with a plain message when that does not help', async () => {
    const { make } = fake(() => true)
    await expect(rehearseInWorker(sample(), make, 10).result).rejects.toThrow(/took too long/)
  })
})
