import express from 'express'
import { join } from 'node:path'
import { funnel, PLATFORMS } from './adoption'
import { advance, queue, reset } from './feedback'
import { CHAINS, DRAFTS, run, runAll, type Chain, type Draft } from './quickstart'

export const app = express()
app.disable('x-powered-by')
app.use(express.static(join(__dirname, '..', 'public')))

app.get('/health', (_req, res) => void res.json({ status: 'ok' }))
app.get('/api/options', (_req, res) =>
  void res.json({
    chains: Object.entries(CHAINS).map(([id, c]) => ({ id, label: c.label })),
    drafts: Object.entries(DRAFTS).map(([id, d]) => ({ id, label: d.label })),
    platforms: ['All platforms', ...PLATFORMS],
  }))
app.post('/api/run/:chain/:draft', async (req, res) => {
  const { chain, draft } = req.params
  if (!Object.hasOwn(CHAINS, chain) || !Object.hasOwn(DRAFTS, draft)) return void res.status(404).json({ error: 'unknown chain or quickstart' })
  res.json(await run(chain as Chain, draft as Draft))
})
app.post('/api/run-all', async (_req, res) => void res.json(await runAll()))
app.get('/api/adoption', (req, res) => {
  const platform = String(req.query.platform ?? 'All platforms')
  if (platform !== 'All platforms' && !PLATFORMS.includes(platform)) return void res.status(404).json({ error: 'unknown platform' })
  res.json(funnel(platform))
})
app.get('/api/feedback', (_req, res) => void res.json(queue()))
app.post('/api/feedback/:id/advance', (req, res) => void (advance(req.params.id) ? res.json(queue()) : res.status(409).json({ error: 'nothing to advance' })))
app.post('/api/reset', (_req, res) => {
  reset()
  res.json(queue())
})
