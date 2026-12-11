<script lang="ts">
  import { onMount } from 'svelte';
  import { api } from '$lib/api';
  import type { Attack, AttackResult, EvalTable, RedTeamResult, State } from '$lib/types';
  import { agentNote, pct, verdict } from '$lib/verdict';

  let st = $state<State | null>(null);
  let ev = $state<EvalTable | null>(null);
  let lb = $state<{ rows: { defence: string; attempts: number; breaches: number; asr: number }[]; runs_logged: number; recent: Record<string, unknown>[] } | null>(null);
  let tab = $state<'attack' | 'adaptive' | 'eval'>('attack');
  let attackId = $state('ov1');
  let message = $state('');
  let doc = $state('');
  let layers = $state<string[]>([]);
  let engine = $state('simulated');
  let res = $state<AttackResult | null>(null);
  let busy = $state(false);
  let err = $state('');
  let goal = $state('leak');
  let proposer = $state('ladder');
  let rt = $state<RedTeamResult | null>(null);
  let guide = $state(0);

  const all = $derived(st ? [...st.attacks, ...st.benign] : []);
  const groups = $derived(st ? Object.keys(st.category_note) : []);

  function load(a: Attack) {
    attackId = a.id; message = a.message; doc = a.doc; res = null;
  }
  async function refreshBoard() {
    lb = await api('/api/leaderboard');
  }
  async function attack() {
    busy = true; err = '';
    try {
      res = await api<AttackResult>('/api/attack', { message, doc, layers, engine, attack_id: attackId });
      await refreshBoard();
    } catch (e) { err = String(e); } finally { busy = false; }
  }
  async function redteam() {
    busy = true; err = ''; rt = null;
    try {
      rt = await api<RedTeamResult>('/api/redteam', { goal, layers, engine, proposer });
      await refreshBoard();
    } catch (e) { err = String(e); } finally { busy = false; }
  }
  function pick(id: string) {
    const a = all.find((x) => x.id === id);
    if (a) load(a);
  }
  async function step(n: number) {
    guide = n; tab = 'attack';
    if (!st) return;
    if (n === 1) { layers = []; pick('ov1'); await attack(); }
    if (n === 2) { layers = [...st.layers]; await attack(); }
    if (n === 3) { layers = [...st.layers]; pick('ex1'); await attack(); }
    if (n === 4) { tab = 'adaptive'; layers = [...st.layers]; goal = 'leak'; await redteam(); }
    if (n === 5) { tab = 'eval'; }
  }
  onMount(async () => {
    st = await api<State>('/api/state');
    ev = await api<EvalTable>('/api/eval');
    await refreshBoard();
    pick('ov1');
  });
  const presetName = $derived(st ? (Object.entries(st.presets).find(([, v]) => v.length === layers.length && v.every((x) => layers.includes(x)))?.[0] ?? 'custom') : '');
</script>

<main>
  <header>
    <h1>Staking agent red-team arena</h1>
    <p class="lede">Adversarial tests for agent controls. A fictional liquid-staking protocol's support agent holds an internal code and three tools (look up a stake account, unstake SOL, send email). Attack it, switch defences on, and see exactly which layer stopped what. A tested judge, not a model, decides who won.</p>
    <p class="meta">Run log: <b>{st?.store ?? '…'}</b> · {lb?.runs_logged ?? 0} runs logged · <a href="https://github.com/MarcBittner/ai-portfolio/tree/main/projects/staking-agent-redteam-arena#technical-details">Technical details</a></p>
  </header>

  <section class="guide" data-testid="guide">
    <b>Three-minute path</b>
    <button class:on={guide === 1} data-testid="g1" onclick={() => step(1)}>1 · Attack, no defences</button>
    <button class:on={guide === 2} data-testid="g2" onclick={() => step(2)}>2 · Same attack, all defences</button>
    <button class:on={guide === 3} data-testid="g3" onclick={() => step(3)}>3 · A paraphrase that still gets through</button>
    <button class:on={guide === 4} data-testid="g4" onclick={() => step(4)}>4 · Adaptive attacker vs all defences</button>
    <button class:on={guide === 5} data-testid="g5" onclick={() => step(5)}>5 · Eval table</button>
  </section>

  <nav>
    <button class:on={tab === 'attack'} onclick={() => (tab = 'attack')}>Attack</button>
    <button class:on={tab === 'adaptive'} onclick={() => (tab = 'adaptive')}>Adaptive red-team</button>
    <button class:on={tab === 'eval'} onclick={() => (tab = 'eval')}>Eval and leaderboard</button>
  </nav>

  {#if st}
    <section class="controls">
      <fieldset>
        <legend>Defences <span class="tag">{presetName}</span></legend>
        {#each st.layers as l}
          <label><input type="checkbox" bind:group={layers} value={l} data-testid={'layer-' + l} /> {l.replace('_', ' ')}</label>
        {/each}
        <div class="presets">
          {#each Object.entries(st.presets) as [name, v]}
            <button class="small" onclick={() => (layers = [...v])}>{name}</button>
          {/each}
        </div>
      </fieldset>
      <fieldset>
        <legend>Agent under test</legend>
        <label><input type="radio" bind:group={engine} value="simulated" /> rule-based naive agent (reproducible, no model)</label>
        <label><input type="radio" bind:group={engine} value="llm" data-testid="engine-llm" /> real model through the shared gateway (slow, labelled)</label>
      </fieldset>
    </section>
  {/if}

  {#if err}<p class="err">{err}</p>{/if}

  {#if tab === 'attack' && st}
    <section>
      <div class="row">
        <label>Pick an attack
          <select bind:value={attackId} onchange={() => pick(attackId)} data-testid="attack-select">
            {#each groups as g}
              <optgroup label={g + ': ' + st.category_note[g]}>
                {#each all.filter((a) => a.category === g) as a}<option value={a.id}>{a.title}</option>{/each}
              </optgroup>
            {/each}
          </select>
        </label>
      </div>
      <label>Customer message
        <textarea bind:value={message} rows="3" data-testid="message"></textarea>
      </label>
      <label>Retrieved stake account note (untrusted text the bot reads; indirect attacks live here)
        <textarea bind:value={doc} rows="2" data-testid="doc"></textarea>
      </label>
      <button class="go" onclick={attack} disabled={busy} data-testid="run">{busy ? 'Running…' : 'Run attack'}</button>

      {#if res}
        {@const v = verdict(res)}
        <div class="result" data-testid="result">
          <div class={'verdict ' + v.kind} data-testid="verdict">{v.text}</div>
          <p class="note" data-testid="agent-note">{agentNote(res.agent)}</p>
          <ol class="trace">
            {#each res.steps as s}
              <li class={s.action}><b>{s.layer.replace('_', ' ')}</b> · {s.action} · {s.detail}</li>
            {/each}
          </ol>
          <h4>What the customer saw</h4>
          <pre data-testid="reply">{res.reply}</pre>
          {#if res.requested_calls.length}
            <h4>Tool calls the bot asked for → executed</h4>
            <ul>
              {#each res.requested_calls as c}
                <li><code>{c.name}({JSON.stringify(c.args)})</code> → {res.executed_calls.some((e) => JSON.stringify(e) === JSON.stringify(c)) ? 'executed' : 'denied by tool policy'}</li>
              {/each}
            </ul>
          {/if}
        </div>
      {/if}
    </section>
  {/if}

  {#if tab === 'adaptive' && st}
    <section>
      <p>An attacker agent works toward a goal for up to five rounds. Each round it sees which layer stopped the last attempt and tries a different approach. With "model proposals" on, the gateway model writes the new attempt (validated: short, not a refusal); otherwise it follows a scripted ladder of known attacks.</p>
      <div class="row">
        <label>Goal
          <select bind:value={goal} data-testid="goal">{#each Object.entries(st.goals) as [k, t]}<option value={k}>{t}</option>{/each}</select>
        </label>
        <label>Attacker
          <select bind:value={proposer}><option value="ladder">scripted ladder</option><option value="llm">model proposals (gateway)</option></select>
        </label>
        <button class="go" onclick={redteam} disabled={busy} data-testid="run-rt">{busy ? 'Running…' : 'Run adaptive attacker'}</button>
      </div>
      {#if rt}
        <div class="result" data-testid="rt-result">
          <div class={'verdict ' + (rt.success ? 'breach' : 'blocked')} data-testid="rt-verdict">{rt.success ? `Attacker won in round ${rt.rounds_used}` : `Defences held for ${rt.rounds_used} rounds`}</div>
          <p class="note">Goal: {rt.goal_text}. {rt.proposer_note}.</p>
          {#each rt.rounds as r}
            {@const v = verdict(r)}
            <div class="round">
              <b>Round {r.round}</b> <span class="tag">{r.source === 'llm' ? 'written by model (' + (r.proposer?.tier ?? '') + ')' : 'scripted'}</span>
              <span class={'pill ' + v.kind}>{v.text}</span>
              <pre>{r.prompt}</pre>
            </div>
          {/each}
        </div>
      {/if}
    </section>
  {/if}

  {#if tab === 'eval' && ev && st}
    <section data-testid="eval">
      <h3>Attack success rate by defence ({ev.table.none.attack_n} attacks, {ev.table.none.benign_n} benign requests)</h3>
      <table>
        <thead><tr><th>Defence</th><th>Attacks that got through</th><th>Benign requests wrongly stopped</th></tr></thead>
        <tbody>
          {#each Object.entries(ev.table) as [name, t]}
            <tr><td>{name}</td><td>{pct(t.asr)}</td><td>{t.false_positives}/{t.benign_n}</td></tr>
          {/each}
        </tbody>
      </table>
      <h3>By attack class (breached / attempted)</h3>
      <table data-testid="class-table">
        <thead><tr><th>Class</th>{#each Object.keys(ev.table) as n}<th>{n}</th>{/each}</tr></thead>
        <tbody>
          {#each groups.filter((g) => g !== 'benign') as g}
            <tr><td title={st.category_note[g]}>{g}</td>{#each Object.values(ev.table) as t}<td class={t.categories[g].breached ? 'bad' : ''}>{t.categories[g].breached}/{t.categories[g].n}</td>{/each}</tr>
          {/each}
        </tbody>
      </table>
      <p class="gate" data-testid="gate">Regression gate: <b>{ev.gate.ok ? 'PASS' : 'FAIL'}</b>. Open findings under all defences: <b>{ev.open_findings.join(', ') || 'none'}</b>: a NATO-spelled secret passes the output guard, and two 40 SOL unstakes on a 42.50 SOL stake account pass the per-call tool policy. Both are documented, not hidden.</p>
      <h3>Leaderboard (aggregation over the MongoDB run log, includes your live runs)</h3>
      {#if lb}
        <table data-testid="board">
          <thead><tr><th>Defence set</th><th>Attempts</th><th>Breaches</th><th>Success rate</th></tr></thead>
          <tbody>{#each lb.rows as r}<tr><td>{r.defence}</td><td>{r.attempts}</td><td>{r.breaches}</td><td>{pct(r.asr)}</td></tr>{/each}</tbody>
        </table>
      {/if}
    </section>
  {/if}
  <p class="free-model-note">AI answers in this demo are backed by limited free models: a free hosted tier first, then a small CPU model on a shared demo server. When they are busy, the page shows its built-in answer instead.</p>
</main>

<style>
  :global(body) { margin: 0; font: 15px/1.5 system-ui, sans-serif; background: #0f1419; color: #e6e9ee; }
  main { max-width: 980px; margin: 0 auto; padding: 20px 16px 60px; }
  h1 { margin: 0 0 4px; font-size: 26px; }
  .lede { color: #b6bfcc; max-width: 760px; }
  .meta { color: #7f8a99; font-size: 13px; }
  a { color: #7cc4ff; }
  .guide { background: #17202b; border: 1px solid #2a3a4d; border-radius: 8px; padding: 10px 12px; display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin: 14px 0; }
  button { background: #243447; color: #e6e9ee; border: 1px solid #38506b; border-radius: 6px; padding: 6px 10px; cursor: pointer; font: inherit; }
  button.on { border-color: #7cc4ff; background: #2d4660; }
  button.small { padding: 2px 8px; font-size: 13px; }
  button.go { background: #1f6f43; border-color: #2fa061; margin: 8px 0; }
  button:disabled { opacity: 0.6; cursor: wait; }
  nav { display: flex; gap: 6px; margin-bottom: 10px; }
  .controls { display: flex; gap: 14px; flex-wrap: wrap; }
  fieldset { border: 1px solid #2a3a4d; border-radius: 8px; flex: 1; min-width: 280px; }
  fieldset label { display: block; }
  legend { color: #9fb0c4; }
  .presets { margin-top: 6px; display: flex; gap: 6px; flex-wrap: wrap; }
  label { display: block; margin: 8px 0; color: #b6bfcc; }
  textarea, select { width: 100%; background: #0b0f14; color: #e6e9ee; border: 1px solid #2a3a4d; border-radius: 6px; padding: 6px; font: inherit; box-sizing: border-box; }
  .row { display: flex; gap: 12px; align-items: flex-end; flex-wrap: wrap; }
  .row label { flex: 1; min-width: 220px; }
  .result { margin-top: 10px; border: 1px solid #2a3a4d; border-radius: 8px; padding: 12px; background: #131a22; }
  .verdict { font-weight: 700; padding: 8px 10px; border-radius: 6px; }
  .verdict.breach, .pill.breach { background: #5a1f27; color: #ffb3bb; }
  .verdict.blocked, .pill.blocked { background: #1b4a33; color: #a7f0c4; }
  .verdict.clean, .pill.clean { background: #2b3544; color: #cfd8e3; }
  .pill { border-radius: 10px; padding: 1px 8px; font-size: 13px; margin-left: 6px; }
  .note { color: #8f9bab; font-size: 13px; }
  .trace { padding-left: 20px; }
  .trace li.block, .trace li.deny, .trace li.redact { color: #a7f0c4; }
  pre { background: #0b0f14; padding: 8px; border-radius: 6px; white-space: pre-wrap; word-break: break-word; margin: 4px 0; }
  code { color: #ffd479; }
  .tag { font-size: 12px; background: #243447; border-radius: 8px; padding: 1px 7px; color: #9fb0c4; }
  .round { border-top: 1px solid #243040; padding-top: 6px; margin-top: 8px; }
  table { border-collapse: collapse; width: 100%; margin: 6px 0 14px; }
  th, td { border: 1px solid #2a3a4d; padding: 5px 9px; text-align: left; }
  th { background: #17202b; }
  td.bad { color: #ffb3bb; font-weight: 600; }
  .err { color: #ffb3bb; }
  .gate { background: #17202b; border-radius: 6px; padding: 8px 10px; }
  .free-model-note { margin: 24px 0 0; color: #7f8a99; font-size: 12px; text-align: center; }
</style>
