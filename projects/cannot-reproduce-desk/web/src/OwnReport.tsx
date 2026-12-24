import { type FormEvent, useState } from 'react'
import { type ReadReport, read } from './api'
import { chance, tries } from './words'

const EXAMPLE = `Build: 4.2.0
Key: qa-full
Steps: open the assistant, ask for my order
Expected: my last order
Actual: sometimes it is wrong
Seen: 1 of 4`

export function OwnReport() {
  const [text, setText] = useState(EXAMPLE)
  const [clean, setClean] = useState('3')
  const [found, setFound] = useState<ReadReport | null>(null)
  const [used, setUsed] = useState(0)
  const [error, setError] = useState('')

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    const n = Number(clean)
    if (!/^\d+$/.test(clean.trim()) || n > 5000) return setError('Clean tries must be a whole number from 0 to 5000.')
    try {
      setFound(await read(text, n))
      setUsed(n)
      setError('')
    } catch (err) {
      setError((err as Error).message)
    }
  }
  const left = found?.needed === undefined ? 0 : found.needed - used
  return (
    <section className="own" aria-labelledby="own-title">
      <h2 id="own-title">Check your own report</h2>
      <p>Paste a bug report from any project. It is read once to answer you and is not stored.</p>
      <form onSubmit={submit}>
        <label>
          Bug report
          <textarea rows={9} maxLength={10000} value={text} onChange={(e) => setText(e.target.value)} />
        </label>
        <label>
          Your tries without a failure
          <input inputMode="numeric" value={clean} onChange={(e) => setClean(e.target.value)} />
        </label>
        <button className="primary">Check the report</button>
        {error && <p role="alert" className="error">{error}</p>}
      </form>
      {found && (
        <div className="answer" role="status">
          {found.secret && (
            <p className="error">This report contains what looks like a real key. Remove it, and have that key replaced.</p>
          )}
          {found.needed !== undefined && found.hidden !== undefined ? (
            <>
              <h3>{left > 0 ? `Do not close it yet: ${left} more ${left === 1 ? 'try' : 'tries'}` : 'You may close it as not reproducible'}</h3>
              <p>
                A bug seen {found.seen} in {found.of} stays hidden for {tries(used)} with a chance of {chance(found.hidden)}. After{' '}
                {tries(found.needed)} it is 5 in 100 or less.
              </p>
            </>
          ) : (
            <h3>Nobody can say how many tries are enough</h3>
          )}
          {found.gaps.length > 0 ? (
            <>
              <h3>Ask the reporter</h3>
              <ul>
                {found.gaps.map((g) => (
                  <li key={g.part}>
                    <strong>{g.part}.</strong> {g.why}
                  </li>
                ))}
              </ul>
            </>
          ) : (
            <p>The report has every part: build, key, steps, expected, actual and count.</p>
          )}
        </div>
      )}
    </section>
  )
}
