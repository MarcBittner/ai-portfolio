import { useCallback, useEffect, useState } from 'react'
import { RULES, STEPS, type Kind, type Totals } from '../src/shared/campaign'
import { api, savedAddress, sendCall, signIn } from './wallet'

type Dashboard = {
  wallets: number
  funnel: { id: string; label: string; wallets: number }[]
  volume: Record<Kind, number>
  leaders: { address: string; sample: boolean; points: number }[]
  me: { rank: number; points: number; steps: boolean[]; totals: Totals } | null
  indexer: { head: number; indexed: number; paused: boolean; reorgs: number; rolledBack: number }
  alerts: { name: string; detail: string; firedAt: string; resolvedAt: string | null }[]
}

const usd = (n: number) => `$${n.toLocaleString('en-US')}`
const short = (a: string) => `${a.slice(0, 6)}…${a.slice(-4)}`

const ACTIONS: { step: number; label: string; fn: string; args: bigint[] }[] = [
  { step: 1, label: 'Claim $10,000 test funds', fn: 'claim', args: [] },
  { step: 2, label: 'Swap $4,000 into tTBILL', fn: 'swap', args: [4000n] },
  { step: 3, label: 'Stake 1,000 tTBILL', fn: 'stake', args: [1000n] },
  { step: 3, label: 'Lend 3,000 tTBILL', fn: 'supply', args: [3000n] },
  { step: 4, label: 'Borrow $1,000', fn: 'borrow', args: [1000n] },
  { step: 4, label: 'Loop x2', fn: 'loop', args: [2n] },
]

export function App() {
  const [address, setAddress] = useState(savedAddress)
  const [data, setData] = useState<Dashboard>()
  const [busy, setBusy] = useState('')
  const [note, setNote] = useState<{ ok: boolean; text: string }>()

  const load = useCallback(async () => setData(await api<Dashboard>(`/api/dashboard?wallet=${address ?? ''}`)), [address])

  useEffect(() => {
    void load()
    const t = setInterval(() => void load().catch(() => {}), 1500)
    return () => clearInterval(t)
  }, [load])

  async function run(label: string, work: () => Promise<string>) {
    setBusy(label)
    setNote(undefined)
    try {
      setNote({ ok: true, text: await work() })
    } catch (e) {
      const err = e as Error & { shortMessage?: string; cause?: { reason?: string } }
      setNote({ ok: false, text: err.cause?.reason ?? err.shortMessage ?? err.message })
    } finally {
      setBusy('')
      await load()
    }
  }

  if (!data) return <main><p>Loading the campaign…</p></main>
  const me = data.me
  const lag = data.indexer.head - data.indexer.indexed
  const firing = data.alerts.filter((a) => !a.resolvedAt)

  return (
    <main>
      <header>
        <h1>Testnet campaign: onboard, earn points, keep the numbers right</h1>
        <p>Stake, swap, lend, borrow and loop a tokenized T-bill on a local test chain. Points come only from indexed contract events. Invented wallets, no real assets.</p>
      </header>

      <section className={`status ${firing.length ? 'bad' : ''}`} aria-live="polite">
        <strong>{firing.length ? `Alert: ${firing[0]!.name}` : 'Indexer healthy'}</strong>
        <span>{firing.length ? firing[0]!.detail : `chain block ${data.indexer.head}, indexed ${data.indexer.indexed}, lag ${lag}`}</span>
        <span>reorgs handled: {data.indexer.reorgs} · events rolled back: {data.indexer.rolledBack}</span>
      </section>

      <div className="columns">
        <section className="card">
          <h2>Your onboarding</h2>
          {me && <p className="score"><b>{me.points}</b> points · rank {me.rank} of {data.wallets}</p>}
          <ol className="steps">
            {STEPS.map((s, i) => (
              <li key={s.id} className={me?.steps[i] ? 'done' : ''}>
                <span className="title">{me?.steps[i] ? '✓ ' : ''}{s.label}</span>
                <span className="buttons">
                  {i === 0 && !me && (
                    <button disabled={!!busy} onClick={() => run('signin', async () => (setAddress(await signIn()), 'Signed in. No transaction was sent.'))}>Create test wallet and sign in</button>
                  )}
                  {i === 0 && me && address && <code>{short(address)}</code>}
                  {ACTIONS.filter((a) => a.step === i).map((a) => (
                    <button key={a.fn} disabled={!!busy || !me} onClick={() => run(a.fn, async () => `Confirmed in transaction ${short(await sendCall(a.fn, a.args))}.`)}>
                      {busy === a.fn ? 'Sending…' : a.label}
                    </button>
                  ))}
                </span>
              </li>
            ))}
          </ol>
          {note && <p className={note.ok ? 'note' : 'note error'} role="status">{note.text}</p>}
          <details>
            <summary>How points are scored</summary>
            <ul>{Object.entries(RULES).map(([k, r]) => <li key={k}>{k}: {r.flat ? `${r.flat} once` : `${r.per100} per $100, up to ${r.cap}`}</li>)}</ul>
          </details>
        </section>

        <section className="card">
          <h2>Campaign dashboard</h2>
          <h3>Where {data.wallets} wallets drop off</h3>
          <table className="funnel">
            <tbody>
              {data.funnel.map((f) => (
                <tr key={f.id}>
                  <th>{f.label}</th>
                  <td><div className="bar" style={{ width: `${(100 * f.wallets) / Math.max(1, data.wallets)}%` }} /></td>
                  <td className="num">{f.wallets}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <dl className="volume">
            {(['swap', 'stake', 'supply', 'borrow', 'loop'] as const).map((k) => (
              <div key={k}><dt>{k === 'supply' ? 'lent' : k === 'swap' ? 'swapped' : k === 'stake' ? 'staked' : k === 'borrow' ? 'borrowed' : 'looped'}</dt><dd>{usd(data.volume[k])}</dd></div>
            ))}
          </dl>
          <h3>Leaderboard</h3>
          <table>
            <tbody>
              {data.leaders.map((w, i) => (
                <tr key={w.address} className={address?.toLowerCase() === w.address ? 'mine' : ''}>
                  <td>{i + 1}</td><td><code>{short(w.address)}</code></td><td>{w.sample ? 'sample' : 'visitor'}</td><td className="num">{w.points}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      </div>

      <section className="card">
        <h2>Break the indexer</h2>
        <div className="buttons">
          <button disabled={!!busy} onClick={() => run('stall', async () => (await api('/api/ops/stall', {}), 'Indexer paused and 5 new claims sent. It resumes by itself after 90 seconds.'))}>Stall the indexer</button>
          <button disabled={!!busy} onClick={() => run('resume', async () => (await api('/api/ops/resume', {}), 'Indexer caught up.'))}>Resume indexer</button>
          <button disabled={!!busy} onClick={() => run('reorg', async () => (await api('/api/ops/reorg', {}), 'The chain replaced its last block. The indexer removed the events in it.'))}>Reorg the last block</button>
          <a href="/metrics">Metrics</a>
        </div>
        {data.alerts.length > 0 && (
          <ul className="alerts">
            {data.alerts.slice(0, 4).map((a) => (
              <li key={a.name + a.firedAt}>{a.name}: {a.detail} · fired {new Date(a.firedAt).toLocaleTimeString()} · {a.resolvedAt ? `resolved ${new Date(a.resolvedAt).toLocaleTimeString()}` : 'firing'}</li>
            ))}
          </ul>
        )}
      </section>
    </main>
  )
}
