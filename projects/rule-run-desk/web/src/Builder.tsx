import { useMemo, useState } from 'react';
import { describeCondition, describeRule, TEMPLATES, validateRule } from '../../server/engine/rules';
import type { Condition } from '../../server/engine/types';
import { api } from './api';
import type { Act } from './App';
import type { AssetId, State } from './types';

type Draft = { name: string; asset: AssetId; condition: Condition; side: 'buy' | 'sell'; amount: number; cooldownCandles: number; also?: Condition | null };

const BLANK: Draft = { name: 'My rule', asset: 'NMB', condition: { kind: 'price_change', direction: 'drop', windowCandles: 6, thresholdPct: 5 }, side: 'buy', amount: 250, cooldownCandles: 12 };
const KINDS: Record<Condition['kind'], Condition> = {
  price_change: { kind: 'price_change', direction: 'drop', windowCandles: 6, thresholdPct: 5 },
  indicator: { kind: 'indicator', indicator: 'rsi', period: 14, op: 'below', level: 30 },
  interval: { kind: 'interval', everyCandles: 24 },
  allocation: { kind: 'allocation', op: 'above', sharePct: 20 },
};

const toBody = (d: Draft) => ({ name: d.name, asset: d.asset, enabled: true, condition: d.condition, also: d.also ?? null, action: { side: d.side, amount: d.amount }, cooldownCandles: d.cooldownCandles });
const num = (v: string) => (v === '' ? NaN : Number(v));

export default function Builder({ state, act, busy }: { state: State; act: Act; busy: boolean }) {
  const [draft, setDraft] = useState<Draft>(BLANK);
  const [editing, setEditing] = useState<string | null>(null);
  const errors = useMemo(() => validateRule(toBody(draft)), [draft]);
  const c = draft.condition;
  const setCond = (patch: Record<string, unknown>) => setDraft({ ...draft, condition: { ...c, ...patch } as Condition });

  const applyTemplate = (id: string) => {
    const t = TEMPLATES.find((x) => x.id === id);
    if (!t) return;
    setEditing(null);
    setDraft({ name: t.rule.name, asset: t.rule.asset, condition: t.rule.condition, also: t.rule.also, side: t.rule.action.side, amount: t.rule.action.amount, cooldownCandles: t.rule.cooldownCandles });
  };

  return (
    <div data-t="builder">
      <h2>Rule builder</h2>
      <p className="hint">IF a condition holds on the synthetic price feed, THEN buy or sell an amount. Rules are saved server-side in MongoDB for your session.</p>
      <div className="scroll">
      <table className="grid" data-t="rules">
        <thead>
          <tr><th>On</th><th>Rule</th><th>IF</th><th>THEN</th><th>Cooldown</th><th /></tr>
        </thead>
        <tbody>
          {state.rules.map((r) => (
            <tr key={r.id} data-rule={r.id}>
              <td>
                <input type="checkbox" aria-label={`enable ${r.name}`} checked={r.enabled} disabled={busy} data-toggle={r.id} onChange={(e) => void act(async () => { await api('PATCH', `/rules/${r.id}`, { enabled: e.target.checked }); })} />
              </td>
              <td>{r.name}</td>
              <td>{describeRule(r)}</td>
              <td>{r.action.side} {r.action.amount} {state.session.quote} of {r.asset}</td>
              <td>{r.cooldownCandles} candles</td>
              <td className="row-actions">
                <button disabled={busy} onClick={() => { setEditing(r.id); setDraft({ name: r.name, asset: r.asset, condition: r.condition, also: r.also, side: r.action.side, amount: r.action.amount, cooldownCandles: r.cooldownCandles }); }}>Edit</button>
                <button disabled={busy} onClick={() => void act(async () => { await api('DELETE', `/rules/${r.id}`); })}>Delete</button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      </div>

      <form className="form" data-t="rule-form" onSubmit={(e) => e.preventDefault()}>
        <h3>{editing ? 'Edit rule' : 'New rule'}</h3>
        <label>Template
          <select id="tpl" value="" onChange={(e) => applyTemplate(e.target.value)}>
            <option value="">Pick a template...</option>
            {TEMPLATES.map((t) => <option key={t.id} value={t.id}>{t.label}</option>)}
          </select>
        </label>
        <label>Name <input id="f-name" value={draft.name} onChange={(e) => setDraft({ ...draft, name: e.target.value })} /></label>
        <label>Asset
          <select id="f-asset" value={draft.asset} onChange={(e) => setDraft({ ...draft, asset: e.target.value as AssetId })}>
            <option value="NMB">NMB (Nimbus, synthetic)</option>
            <option value="QTZ">QTZ (Quartzel, synthetic)</option>
          </select>
        </label>
        <label>IF
          <select id="f-kind" value={c.kind} onChange={(e) => setDraft({ ...draft, condition: KINDS[e.target.value as Condition['kind']] })}>
            <option value="price_change">price change over a window</option>
            <option value="indicator">indicator threshold (RSI)</option>
            <option value="interval">every N candles</option>
            <option value="allocation">share of portfolio</option>
          </select>
        </label>
        {c.kind === 'price_change' && (
          <div className="inline">
            <select aria-label="direction" value={c.direction} onChange={(e) => setCond({ direction: e.target.value })}>
              <option value="drop">falls</option>
              <option value="rise">rises</option>
            </select>
            <input aria-label="threshold percent" id="f-threshold" type="number" step="0.5" value={Number.isNaN(c.thresholdPct) ? '' : c.thresholdPct} onChange={(e) => setCond({ thresholdPct: num(e.target.value) })} /> % within
            <input aria-label="window candles" type="number" value={Number.isNaN(c.windowCandles) ? '' : c.windowCandles} onChange={(e) => setCond({ windowCandles: num(e.target.value) })} /> candles
          </div>
        )}
        {c.kind === 'indicator' && (
          <div className="inline">
            RSI(<input aria-label="rsi period" type="number" value={Number.isNaN(c.period) ? '' : c.period} onChange={(e) => setCond({ period: num(e.target.value) })} />) is
            <select aria-label="operator" value={c.op} onChange={(e) => setCond({ op: e.target.value })}>
              <option value="below">below</option>
              <option value="above">above</option>
            </select>
            <input aria-label="rsi level" type="number" value={Number.isNaN(c.level) ? '' : c.level} onChange={(e) => setCond({ level: num(e.target.value) })} />
          </div>
        )}
        {c.kind === 'interval' && (
          <div className="inline">every <input aria-label="every candles" type="number" value={Number.isNaN(c.everyCandles) ? '' : c.everyCandles} onChange={(e) => setCond({ everyCandles: num(e.target.value) })} /> candles</div>
        )}
        {c.kind === 'allocation' && (
          <div className="inline">
            asset is
            <select aria-label="operator" value={c.op} onChange={(e) => setCond({ op: e.target.value })}>
              <option value="above">above</option>
              <option value="below">below</option>
            </select>
            <input aria-label="share percent" type="number" value={Number.isNaN(c.sharePct) ? '' : c.sharePct} onChange={(e) => setCond({ sharePct: num(e.target.value) })} /> % of the portfolio
          </div>
        )}
        <label>AND (optional)
          <select id="f-also" value={draft.also?.kind ?? ''} onChange={(e) => setDraft({ ...draft, also: e.target.value ? KINDS[e.target.value as Condition['kind']] : null })}>
            <option value="">no second condition</option>
            <option value="price_change">price change over a window</option>
            <option value="indicator">indicator threshold (RSI)</option>
            <option value="interval">every N candles</option>
            <option value="allocation">share of portfolio</option>
          </select>
        </label>
        {draft.also && <p className="hint" data-t="also-text">Also requires: {describeCondition(draft.asset, draft.also)}</p>}
        <div className="inline">THEN
          <select aria-label="side" value={draft.side} onChange={(e) => setDraft({ ...draft, side: e.target.value as 'buy' | 'sell' })}>
            <option value="buy">buy</option>
            <option value="sell">sell</option>
          </select>
          <input aria-label="amount" id="f-amount" type="number" value={Number.isNaN(draft.amount) ? '' : draft.amount} onChange={(e) => setDraft({ ...draft, amount: num(e.target.value) })} /> {state.session.quote}
          , cooldown
          <input aria-label="cooldown candles" type="number" value={Number.isNaN(draft.cooldownCandles) ? '' : draft.cooldownCandles} onChange={(e) => setDraft({ ...draft, cooldownCandles: num(e.target.value) })} /> candles
        </div>
        {errors.length > 0 && (
          <ul className="errors" data-t="rule-errors">
            {errors.map((m) => <li key={m}>{m}</li>)}
          </ul>
        )}
        <div className="inline">
          <button
            id="save-rule"
            className="primary"
            disabled={busy || errors.length > 0}
            onClick={() => void act(async () => {
              if (editing) await api('PUT', `/rules/${editing}`, toBody(draft));
              else await api('POST', '/rules', toBody(draft));
              setEditing(null);
              setDraft(BLANK);
            })}
          >
            {editing ? 'Save changes' : 'Save rule'}
          </button>
          {editing && <button onClick={() => { setEditing(null); setDraft(BLANK); }}>Cancel edit</button>}
        </div>
      </form>
    </div>
  );
}
