import { XMLParser, XMLValidator } from 'fast-xml-parser'
import { type Cond, parseCondition, parseFeed, Unreadable } from './formula'
import { type EntryPoint, loadScript, message, watch } from './script'
import type { SourceFile } from './types'

export interface Transition { to: string; when: Cond | null; text: string }
export interface State { id: string; name: string; status: string | null; error: string | null; transitions: Transition[] }
export interface Workflow { file: string; name: string; states: State[] }
export interface RequiredField { file: string; id: string; label: string }
export interface Script { file: string; contexts: string[]; run: EntryPoint }
export interface Feed { file: string; filter: Cond }
export interface Connector { file: string; name: string; source: string; context: string; mappings: { extract?: string; generate: string; hardCodedValue?: string }[] }
export interface Role { file: string; id: string; name: string; permissions: Map<string, string> }

export interface Setup {
  fields: Set<string>
  required: RequiredField[]
  workflows: Workflow[]
  scripts: Script[]
  feeds: Feed[]
  connectors: Connector[]
  roles: Role[]
  unreadable: Map<string, string>
  /** The channel context of the order being replayed; scripts read it through N/runtime. */
  context: string
}

type Node = Record<string, unknown>
const LISTS = new Set(['workflowstate', 'workflowtransition', 'workflowactions', 'scriptdeployment', 'permission'])
const xml = new XMLParser({
  ignoreAttributes: false, attributeNamePrefix: '@', parseTagValue: false, parseAttributeValue: false,
  isArray: (name) => LISTS.has(name),
})

const list = (n: unknown): Node[] => (Array.isArray(n) ? n : n && typeof n === 'object' ? [n as Node] : [])
const child = (n: unknown, key: string): Node => ((n as Node | undefined)?.[key] ?? {}) as Node
const str = (n: unknown): string => (typeof n === 'string' ? n : typeof n === 'object' && n ? str((n as Node)['#text'] ?? '') : '').trim()
const lastId = (ref: string) => ref.replace(/^\[scriptid=|\]$/g, '').split('.').pop()!

function parseXml(text: string): { root: string; body: Node } {
  const valid = XMLValidator.validate(text)
  if (valid !== true) throw new Unreadable(`This is not well-formed XML: ${valid.err.msg} (line ${valid.err.line}).`)
  const doc = xml.parse(text) as Node
  const root = Object.keys(doc).find((k) => !k.startsWith('?')) ?? ''
  return { root, body: child(doc, root) }
}

/** SuiteCloud objects are matched by script id, everything else by file name. */
export function fileKey(file: SourceFile): string {
  const base = file.name.split(/[\\/]/).pop()!.trim().toLowerCase()
  const id = /\.xml$/.test(base) && /<[a-z]+\s+scriptid="([\w]+)"/i.exec(file.text)?.[1]
  return id ? `${id.toLowerCase()}.xml` : base
}

function condition(node: unknown): { when: Cond | null; text: string } {
  const text = str(child(node, 'formula')) || str((node as Node | undefined)?.formula)
  const type = str((node as Node | undefined)?.type)
  if (type === 'VISUAL_BUILDER' && (text || (node as Node).parameters))
    throw new Unreadable('The workflow uses the visual condition builder. Export it with type FORMULA.')
  return text ? { when: parseCondition(text), text } : { when: null, text: '' }
}

/** The channels orders come through; a workflow that starts in only some of them would need its own replay. */
const CHANNELS = ['USERINTERFACE', 'WEBSERVICES', 'RESTWEBSERVICES']

function readWorkflow(file: string, body: Node): Workflow | null {
  if (str(body.isinactive) === 'T' || str(body.releasestatus) !== 'RELEASED') return null
  if (!str(body.recordtypes).split('|').includes('SALESORDER') || str(body.initoncreate) === 'F') return null
  if (condition(body.initcondition).when || str(body.initsavedsearchcondition)) throw new Unreadable('The workflow has its own start condition, which is not simulated.')
  const contexts = str(body.initcontexts).split('|').filter(Boolean)
  if (contexts.length && CHANNELS.some((c) => !contexts.includes(c))) throw new Unreadable('The workflow starts only for some channels, which is not simulated.')
  const states = list(child(body, 'workflowstates').workflowstate).map((s): State => {
    const state: State = { id: str(s['@scriptid']), name: str(s.name) || str(s['@scriptid']), status: null, error: null, transitions: [] }
    for (const group of list(s.workflowactions)) {
      const trigger = str(group['@triggertype'])
      for (const [tag, action] of Object.entries(group)) {
        if (tag.startsWith('@') || tag === '#text' || tag === 'addbuttonaction' || tag === 'sendemailaction' || trigger === 'BEFORELOAD') continue
        const known = tag === 'setfieldvalueaction' && !Array.isArray(action) && (trigger === 'ONENTRY' || !trigger)
        const a = action as Node
        const field = known ? lastId(str(a.field)).toUpperCase() : ''
        if (!known || !field.endsWith('ORDERSTATUS') || condition(a.initcondition).when || str(a.initsavedsearchcondition))
          throw new Unreadable(`State "${state.name}" has the action ${tag}, which is not simulated in this form.`)
        state.status = str(a.valueselect) || str(a.valuetext)
      }
    }
    for (const t of list(child(s, 'workflowtransitions').workflowtransition)) {
      if (str(t.buttonaction)) continue
      if (str(t.waitdelay) || str(t.initsavedsearchcondition))
        throw new Unreadable(`State "${state.name}" has a transition with a delay or a saved search, which is not simulated.`)
      state.transitions.push({ to: lastId(str(t.tostate)), ...condition(t.initcondition) })
    }
    return state
  })
  if (!states.length) throw new Unreadable('The workflow has no states.')
  for (const s of states) for (const t of s.transitions)
    if (!states.some((x) => x.id === t.to)) throw new Unreadable(`State "${s.name}" leads to "${t.to}", which does not exist.`)
  return { file, name: str(body.name), states }
}

function readConnector(file: string, text: string): Connector {
  let data: Partial<Connector> & { connector?: unknown }
  try {
    data = JSON.parse(text)
  } catch (e) {
    throw new Unreadable(`This is not valid JSON: ${message(e)}`)
  }
  const { connector, source, context, mappings } = data ?? {}
  if (typeof connector !== 'string' || typeof source !== 'string' || typeof context !== 'string' || !Array.isArray(mappings))
    throw new Unreadable('A connector file needs connector, source, context and mappings.')
  if (mappings.some((m) => typeof m?.generate !== 'string' || (m.extract === undefined && m.hardCodedValue === undefined)))
    throw new Unreadable('Each mapping needs generate, and extract or hardCodedValue.')
  return { file, name: connector, source, context, mappings }
}

export function buildSetup(files: Map<string, string>, hung: string[]): Setup {
  const setup: Setup = {
    fields: new Set(), required: [], workflows: [], scripts: [], feeds: [], connectors: [], roles: [],
    unreadable: new Map(), context: '',
  }
  const usedScripts = new Set<string>()
  const report = (file: string) => (m: string) => void (setup.unreadable.has(file) || setup.unreadable.set(file, m))

  const readObject = (file: string, text: string) => {
    const { root, body } = parseXml(text)
    if (root === 'manifest' || root === 'deploy') return
    if (root === 'workflow') {
      const w = readWorkflow(file, body)
      if (w) setup.workflows.push(w)
    } else if (root === 'transactionbodycustomfield') {
      const id = str(body['@scriptid']).toLowerCase()
      if (!id) throw new Unreadable('The field has no scriptid.')
      setup.fields.add(id)
      if (str(body.ismandatory) === 'T' && str(body.bodysale) === 'T') setup.required.push({ file, id, label: str(body.label) || id })
    } else if (root === 'customrole') {
      if (str(body.isinactive) === 'T') return
      const permissions = new Map(list(child(body, 'permissions').permission).map((p) => [str(p.permkey), str(p.permlevel)]))
      setup.roles.push({ file, id: str(body['@scriptid']), name: str(body.name) || str(body['@scriptid']), permissions })
    } else if (root === 'usereventscript') {
      const name = str(body.scriptfile).replace(/^\[|\]$/g, '').split('/').pop()!.toLowerCase()
      usedScripts.add(name)
      const code = files.get(name)
      if (code === undefined) throw new Unreadable(`Its script file "${name}" is missing.`)
      if (str(body.isinactive) === 'T') return
      for (const d of list(child(body, 'scriptdeployments').scriptdeployment)) {
        if (str(d.isdeployed) !== 'T' || str(d.status) !== 'RELEASED' || !['SALESORDER', 'TRANSACTION'].includes(str(d.recordtype))) continue
        if (str(d.eventtype) && str(d.eventtype) !== 'CREATE') continue
        if (str(d.allroles) === 'F') throw new Unreadable('The script is deployed to some roles only, which is not simulated.')
        if (hung.includes(name)) return report(name)('The script did not finish, so it may never return.')
        try {
          watch.started(name)
          const run = loadScript(code, () => setup.context, report(name))
          if (run) setup.scripts.push({ file: name, contexts: str(d.executioncontext).split('|').filter(Boolean), run })
        } catch (e) {
          report(name)(message(e))
        }
      }
    } else if (root === 'savedsearch')
      throw new Unreadable('A saved search export is encoded. Give the feed as a SuiteQL .sql file instead.')
    else throw new Unreadable(`Objects of type ${root || 'unknown'} are not simulated.`)
  }

  for (const [file, text] of files) {
    try {
      if (file.endsWith('.xml')) readObject(file, text)
      else if (file.endsWith('.sql')) setup.feeds.push({ file, filter: parseFeed(text) })
      else if (file.endsWith('.json')) setup.connectors.push(readConnector(file, text))
      else if (!file.endsWith('.js')) throw new Unreadable('Only .xml, .js, .sql and .json files can be judged.')
    } catch (e) {
      report(file)(message(e))
    }
  }
  for (const file of files.keys())
    if (file.endsWith('.js') && !usedScripts.has(file)) report(file)('No user event script object deploys this file.')
  const sources = new Set<string>()
  for (const c of setup.connectors) {
    if (sources.has(c.source)) report(c.file)(`Two connector files describe the source ${c.source}.`)
    sources.add(c.source)
  }
  return setup
}
