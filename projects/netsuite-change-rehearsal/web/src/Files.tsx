import { type ChangeEvent, useEffect, useState } from 'react'
import { diffLines } from './engine/diff'
import { fileKey } from './engine/setup'
import type { SourceFile } from './engine/types'
import { MAX_TEXT } from './state'

export function Diff({ before, after }: { before: string; after: string }) {
  const lines = diffLines(before, after)
  const near = lines.map((_, i) => lines.slice(Math.max(0, i - 2), i + 3).some((l) => l.mark !== ' '))
  const shown = lines.map((l, i) => ({ ...l, i })).filter((_, i) => near[i])
  if (!shown.length) return <p className="quiet">No difference.</p>
  return (
    <pre className="diff" tabIndex={0}>
      {shown.map((l, n) => (
        <span key={l.i} className={l.mark === '+' ? 'add' : l.mark === '-' ? 'del' : ''}>
          {n > 0 && shown[n - 1].i !== l.i - 1 ? '   …\n' : ''}
          {`${l.mark} ${l.text}\n`}
        </span>
      ))}
    </pre>
  )
}

interface Props {
  files: SourceFile[]
  baseline?: Map<string, string>
  save: string
  onChange: (files: SourceFile[]) => void
}

export function Files({ files, baseline, save, onChange }: Props) {
  const [open, setOpen] = useState(files[0]?.name ?? '')
  const [note, setNote] = useState('')
  const file = files.find((f) => f.name === open) ?? files[0]
  const [draft, setDraft] = useState(file?.text ?? '')
  const [newName, setNewName] = useState('')
  useEffect(() => setDraft(file?.text ?? ''), [file?.name, file?.text])

  const add = (incoming: SourceFile[]) => {
    const all = new Map(files.map((f) => [fileKey(f), f]))
    for (const f of incoming) all.set(fileKey(f), f)
    onChange([...all.values()])
    setOpen(incoming.at(-1)!.name)
  }
  const upload = async (e: ChangeEvent<HTMLInputElement>) => {
    const picked = [...(e.target.files ?? [])]
    e.target.value = ''
    if (!picked.length) return
    const large = picked.find((f) => f.size > MAX_TEXT)
    if (large) return setNote(`${large.name} is larger than ${MAX_TEXT / 1000} KB and was not read.`)
    add(await Promise.all(picked.map(async (f) => ({ name: f.name, text: await f.text() }))))
    setNote(`Read ${picked.map((f) => f.name).join(', ')} in this browser.`)
  }
  const create = () => {
    const name = newName.trim()
    if (!/^[\w.-]+\.(xml|js|sql|json)$/i.test(name)) return setNote('Give a file name that ends in .xml, .js, .sql or .json.')
    if (files.some((f) => f.name === name)) return setNote(`${name} is already here.`)
    onChange([...files, { name, text: baseline?.get(name.toLowerCase()) ?? '' }])
    setOpen(name)
    setNewName('')
    setNote(baseline?.has(name.toLowerCase()) ? `${name} starts from today's production version.` : `${name} is empty. Paste its text and save.`)
  }
  const before = file && baseline?.get(fileKey(file))

  return (
    <div className="files">
      <div className="chips" role="group" aria-label="Files">
        {files.map((f) => (
          <button key={f.name} type="button" className={f === file ? 'chip on' : 'chip'} aria-pressed={f === file} onClick={() => setOpen(f.name)}>
            {f.name}
          </button>
        ))}
      </div>
      {file ? (
        <>
          {baseline && (
            <>
              <h4>{before === undefined ? 'New file, not in production today' : 'Against production today'}</h4>
              {before !== undefined && <Diff before={before} after={file.text} />}
            </>
          )}
          <label>
            Text of {file.name}
            <textarea className="code" rows={14} spellCheck={false} maxLength={MAX_TEXT} value={draft} onChange={(e) => setDraft(e.target.value)} />
          </label>
          <div className="row">
            <button type="button" disabled={draft === file.text} onClick={() => onChange(files.map((f) => (f === file ? { ...f, text: draft } : f)))}>
              {save}
            </button>
            <button type="button" className="plain" onClick={() => onChange(files.filter((f) => f !== file))}>
              Remove this file
            </button>
          </div>
        </>
      ) : (
        <p>No files yet. Upload the partner's files, or name one and paste its text.</p>
      )}
      <div className="row add">
        <label className="upload">
          Upload files
          <input type="file" multiple accept=".xml,.js,.sql,.json" onChange={upload} />
        </label>
        <label>
          Or name a new file
          <input value={newName} maxLength={80} placeholder="warehouse_feed.sql" onChange={(e) => setNewName(e.target.value)} />
        </label>
        <button type="button" className="plain" onClick={create}>Add file</button>
      </div>
      <p className="quiet" role="status">{note}</p>
    </div>
  )
}
