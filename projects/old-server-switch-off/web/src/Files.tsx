import { useEffect, useRef, useState } from 'react'
import { decode, redact, type Case, type Sample } from './api'
import { COMMANDS } from './words'

export function Files({ sample, state, errors, use, close }: {
  sample: Sample
  state: Case
  errors: Record<string, string>
  use: (c: Case) => Promise<string>
  close: () => void
}) {
  const [draft, setDraft] = useState(state)
  const [later, setLater] = useState(false)
  const [note, setNote] = useState('')
  const top = useRef<HTMLHeadingElement>(null)
  useEffect(() => top.current?.focus(), [])
  const set = later ? draft.later : draft.files

  function put(source: string, text: string) {
    const { [source]: _, ...rest } = set
    const files = text.trim() ? { ...rest, [source]: redact(text) } : rest
    setDraft({ ...draft, [later ? 'later' : 'files']: files })
  }

  async function pick(source: string, file?: File) {
    if (!file) return
    if (file.size > 3_000_000) return setNote(`${file.name} is over 3 MB.`)
    put(source, decode(new Uint8Array(await file.arrayBuffer())))
    setNote(`${file.name} is read. Press "Check these files".`)
  }

  async function send() {
    if (Object.keys(draft.later).length && !draft.later_on) return setNote('Say on which day the later files were made.')
    const same = JSON.stringify(draft.files) === JSON.stringify(state.files)
    const wrong = await use({ ...draft, marks: same ? draft.marks : {}, later_on: Object.keys(draft.later).length ? draft.later_on : null })
    if (wrong) setNote(wrong)
    else close()
  }

  const text = (label: string, value: string, change: (v: string) => void) =>
    <label>{label}<input value={value} spellCheck={false} onChange={e => change(e.target.value)} /></label>

  return (
    <section className="files" aria-label="Your own files">
      <h2 ref={top} tabIndex={-1}>Use your own files</h2>
      <p>Every box takes a file or pasted text. A box you leave empty counts as unknown, never as fine.</p>
      <div className="servers">
        {text('Old server', draft.old.name, name => setDraft({ ...draft, old: { ...draft.old, name } }))}
        {text('Its address', draft.old.ip, ip => setDraft({ ...draft, old: { ...draft.old, ip } }))}
        {text('Domain', draft.domain, domain => setDraft({ ...draft, domain }))}
        {text('New server', draft.new.name, name => setDraft({ ...draft, new: { ...draft.new, name } }))}
        {text('Its address now', draft.new.ip, ip => setDraft({ ...draft, new: { ...draft.new, ip } }))}
      </div>
      <div className="filters" role="group" aria-label="Which files">
        <button aria-pressed={!later} onClick={() => setLater(false)}>Before the work</button>
        <button aria-pressed={later} onClick={() => setLater(true)}>After the work</button>
        <button onClick={() => setDraft({ ...draft, files: {}, later: {}, later_on: null, marks: {} })}>Empty all boxes</button>
      </div>
      {later && <label className="made">These files were made on
        <input type="date" value={draft.later_on ?? ''} onChange={e => setDraft({ ...draft, later_on: e.target.value || null })} /></label>}
      <div className="slots">
        {Object.entries(sample.sources).map(([source, name]) => (
          <div key={`${source}${later}`}>
            <h3 id={`h-${source}`}>{name}</h3>
            <code>{COMMANDS[source]!.replaceAll('DC01', draft.old.name).replace('corp.example', draft.domain)}</code>
            <textarea aria-labelledby={`h-${source}`} rows={4} spellCheck={false} value={set[source] ?? ''}
              onChange={e => put(source, e.target.value)} />
            <input type="file" aria-labelledby={`h-${source}`}
              onChange={e => { const file = e.target.files?.[0]; e.target.value = ''; void pick(source, file) }} />
            {errors[source] && set[source] && <p className="error">{errors[source]}</p>}
          </div>
        ))}
      </div>
      <p role="status">{note}</p>
      <div className="tools">
        <button className="primary" onClick={() => void send()}>Check these files</button>
        <button onClick={close}>Close</button>
      </div>
    </section>
  )
}
