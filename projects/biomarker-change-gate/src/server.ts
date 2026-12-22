import express from 'express';
import { fileURLToPath } from 'node:url';
import { act, fresh, grant, GateError, view, type State } from './gate.ts';

let state: State = fresh();
const app = express();
app.use(express.json({ limit: '2kb' }));
app.get('/health', (_req, res) => void res.json({ ok: true }));
app.get('/api/state', (_req, res) => void res.json(view(state)));
app.post('/api/reset', (_req, res) => { state = fresh(); res.json(view(state)); });
app.post('/api/act', (req, res) => {
  const { id, action, who } = req.body ?? {};
  try {
    if (action === 'grant') grant(state, String(id), String(who));
    else act(state, String(id), String(action), String(who));
    res.json(view(state));
  } catch (e) {
    if (!(e instanceof GateError)) throw e;
    res.status(409).json({ error: e.message });
  }
});
app.use(express.static(fileURLToPath(new URL('./public', import.meta.url))));
app.listen(Number(process.env.PORT ?? 8080));
