import type { Row } from './csv'
import { Unreadable } from './formula'

export type EntryPoint = (context: unknown) => void

/** Collects what a script asked for that is not simulated, even if the script catches the error. */
export type Report = (message: string) => void

/** Told which script file is about to run, so a hung one can be named from outside. */
export const watch = { started: (_file: string): void => undefined }

const refuse = (report: Report, what: string): never => {
  const message = `The script uses ${what}, which is not simulated here.`
  report(message)
  throw new Unreadable(message)
}

const guarded = (name: string, known: object, report: Report): object =>
  new Proxy(known, {
    get(target, key) {
      if (typeof key === 'symbol' || key in target) return Reflect.get(target, key)
      return refuse(report, `${name}.${key}`)
    },
  })

const quiet = () => undefined

function modules(name: string, context: () => string, report: Report): object {
  const log = { debug: quiet, audit: quiet, error: quiet, emergency: quiet }
  switch (name.replace(/^SuiteScripts\//, '')) {
    case 'N/log':
      return guarded(name, log, report)
    case 'N/error':
      return guarded(name, { create: (o: { name?: unknown; message?: unknown }) => ({ name: String(o?.name ?? ''), message: String(o?.message ?? '') }) }, report)
    case 'N/runtime':
      return guarded(name, {
        get executionContext() { return context() },
        ContextType: guarded('runtime.ContextType', {
          USER_INTERFACE: 'USERINTERFACE', WEBSERVICES: 'WEBSERVICES', REST_WEBSERVICES: 'RESTWEBSERVICES',
          RESTLET: 'RESTLET', CSV_IMPORT: 'CSVIMPORT',
        }, report),
      }, report)
    default:
      return guarded(name, {}, report)
  }
}

/** Loads a user event script and returns its beforeSubmit. `context` is read when the script asks for it. */
export function loadScript(code: string, context: () => string, report: Report): EntryPoint | null {
  let exported: unknown
  const define = (...args: unknown[]) => {
    const factory = args.pop()
    const names = (Array.isArray(args.at(-1)) ? args.pop() : []) as string[]
    exported = typeof factory === 'function' ? factory(...names.map((n) => modules(String(n), context, report))) : factory
  }
  const log = modules('N/log', context, report)
  try {
    new Function('define', 'require', 'log', 'self', 'globalThis', 'postMessage', 'fetch', 'XMLHttpRequest', 'WebSocket', 'importScripts', code)(define, define, log)
  } catch (e) {
    throw new Unreadable(`The script does not load: ${message(e)}`)
  }
  const entry = (exported ?? {}) as Record<string, unknown>
  for (const other of ['afterSubmit', 'beforeLoad'])
    if (entry[other]) throw new Unreadable(`The script has ${other}, and only beforeSubmit is simulated here.`)
  if (typeof entry.beforeSubmit !== 'function') throw new Unreadable('The script returns no beforeSubmit.')
  return entry.beforeSubmit as EntryPoint
}

export const message = (e: unknown): string =>
  String((e as { message?: unknown } | null)?.message ?? e).slice(0, 200)

/** Runs beforeSubmit on one new order. Returns the error text when the script refuses the order. */
export function runScript(entry: EntryPoint, rec: Row, report: Report): string | null {
  const fieldOf = (o: unknown) => String((o as { fieldId?: unknown })?.fieldId ?? o).toLowerCase()
  const newRecord = {
    type: 'salesorder',
    getValue(o: unknown) {
      const field = fieldOf(o)
      if (Object.hasOwn(rec, field)) return rec[field]
      return refuse(report, `field "${field}", missing from the orders,`)
    },
    setValue(o: unknown, value?: unknown) {
      const given = typeof o === 'object' && o !== null ? (o as { value?: unknown }).value : value
      rec[fieldOf(o)] = given === null || given === undefined ? '' : given === true ? 'T' : given === false ? 'F' : String(given)
      return newRecord
    },
  }
  const types = { CREATE: 'create', EDIT: 'edit', DELETE: 'delete', COPY: 'copy', XEDIT: 'xedit' }
  const context = guarded('context', {
    type: 'create',
    newRecord: guarded('newRecord', newRecord, report),
    oldRecord: null,
    UserEventType: guarded('context.UserEventType', types, report),
  }, report)
  try {
    entry(context)
    return null
  } catch (e) {
    return message(e) || 'an error without a message'
  }
}
