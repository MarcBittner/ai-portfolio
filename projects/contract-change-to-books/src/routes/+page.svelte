<script lang="ts">
  import { untrack } from 'svelte';
  import Entries from '$lib/Entries.svelte';
  import { cents, usd } from '$lib/money';
  import Revenue from '$lib/Revenue.svelte';
  import Ties from '$lib/Ties.svelte';
  import type { Proposal, State } from '$lib/types';

  let { data } = $props();
  let books: State = $state(untrack(() => data.state));
  let seats: number | null = $state(untrack(() => data.state.change.seats));
  let effective = $state(untrack(() => data.state.change.effective));
  let proposal: Proposal | null = $state(null);
  let applied: Record<string, string> = $state({});
  let fee = $state('');
  let message: { text: string; bad: boolean } | null = $state(null);
  let busy = $state(false);
  let stale = $state(false);
  let request = 0;
  let timer: ReturnType<typeof setTimeout>;

  const plain = (n: number) => usd(n).replace(/[$,]/g, '');
  const month = (m: string) => new Date(`${m}-01T00:00:00Z`).toLocaleDateString('en-US', { month: 'long', timeZone: 'UTC' });
  const date = (d: string) => new Date(`${d}T00:00:00Z`).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', timeZone: 'UTC' });
  const open = $derived(books.invoices.filter((i) => i.openCents > 0));
  const starts = $derived(books.change.effective.slice(0, 7));
  const intoClosed = $derived(books.revenue.months.some((m) => m.month === starts && m.closed));
  const total = $derived(books.contract.seats + books.change.seats);
  const steps = [
    ['change', 'Bill the change'],
    ['match', 'Match the wire'],
    ['close', 'Close the month']
  ] as const;
  const at = $derived(['change', 'match', 'close', 'done'].indexOf(books.stage));

  function take(next: State) {
    if (next.stage !== 'match' || next.wire?.cents !== books.wire?.cents) proposal = null;
    books = next;
  }

  async function call<T>(path: string, body?: unknown): Promise<T | null> {
    busy = true;
    message = null;
    request++;
    try {
      const res = await fetch(path, {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify(body ?? {}),
        signal: AbortSignal.timeout(20_000)
      });
      const answer = await res.json();
      if (res.ok) {
        if (answer.state) take(answer.state);
        return answer as T;
      }
      message = { text: answer.error ?? 'The server could not do this.', bad: true };
      await refresh();
    } catch {
      message = { text: 'The server did not answer. Reload the page to see where the books stand.', bad: true };
    } finally {
      busy = false;
    }
    return null;
  }

  async function refresh() {
    const mine = ++request;
    const res = await fetch(`/api/state?seats=${seats ?? ''}&effective=${effective}`, { signal: AbortSignal.timeout(20_000) });
    const answer = await res.json();
    if (mine !== request) return;
    if (res.ok) {
      take(answer);
      stale = false;
    } else {
      message = { text: answer.error, bad: true };
    }
  }

  function edited() {
    stale = true;
    message = null;
    clearTimeout(timer);
    timer = setTimeout(() => refresh().catch(() => (message = { text: 'The server did not answer.', bad: true })), 200);
  }

  async function postChange() {
    const done = await call('/api/change', { seats, effective, expectedCents: books.change.cents });
    if (done) message = { text: `Invoice ${books.invoices.at(-1)!.id} is out. The customer has paid by wire and gave no invoice number.`, bad: false };
  }

  async function askAgent() {
    const p = await call<Proposal>('/api/wire/propose');
    if (!p) return;
    proposal = p;
    applied = Object.fromEntries(p.applications.map((a) => [a.invoice, plain(a.cents)]));
    fee = plain(p.feeCents);
  }

  async function postWire(stopHalfway: boolean) {
    const filled = open.filter((i) => (applied[i.id] ?? '').trim() !== '');
    const applications = filled.map((i) => ({ invoice: i.id, cents: cents(applied[i.id]!) }));
    const feeCents = cents(fee || '0');
    if (feeCents === null || applications.some((a) => a.cents === null)) {
      message = { text: 'Amounts must be dollars and cents, like 1850.00.', bad: true };
      return;
    }
    const done = await call<{ alreadyPosted: boolean }>('/api/wire/post', { ref: books.wire!.ref, applications, feeCents, stopHalfway });
    if (done) {
      message = { text: done.alreadyPosted ? 'This wire was already posted. Nothing was added.' : 'Posted once. The invoices and the ledger entry were written together.', bad: false };
    }
  }

  async function redeliver() {
    const done = await call<{ added: boolean; ref: string }>('/api/wire/redeliver');
    if (done) message = { text: `The bank sent ${done.ref} again. Same reference, so nothing was added.`, bad: false };
  }

  async function close() {
    const closing = books.openMonth;
    const done = await call('/api/close', { month: closing });
    if (done && closing) message = { text: `${month(closing)} is closed. The ledger takes no more entries for it.`, bad: false };
  }

  async function reset() {
    clearTimeout(timer);
    const done = await call<{ state: State }>('/api/reset');
    if (!done) return;
    stale = false;
    ({ seats, effective } = done.state.change);
  }
</script>

<header>
  <strong>Contract change to books</strong>
  <span class="muted">{books.customer}, {books.contract.seats} seats at {usd(books.contract.seatPriceCents)} a year, paid up front. Invented data.</span>
  <button class="quiet" onclick={reset} disabled={busy}>Reset sample data</button>
</header>

<main>
  <h1>
    {books.contract.seats} seats became {total} on {date(books.change.effective)}.
    {#if intoClosed && books.stage !== 'done'}<em>{month(starts)} is already closed.</em>{/if}
  </h1>
  <p class="lead">
    For whoever closes the books at a software company: take one late contract change through invoice, bank and ledger, to the cent, and leave the closed month alone.
    {#if books.stage === 'change'}<b>Start with “Post the change”.</b>{/if}
  </p>

  <div class="top">
    <section class="work" aria-label="Next step">
      <ol class="steps">
        {#each steps as [id, label], i (id)}
          <li class={{ now: at === i, past: at > i }}><span>{at > i ? '✓' : i + 1}</span>{label}</li>
        {/each}
      </ol>

      {#if books.stage === 'change'}
        <h2>Signed on {date(books.change.signedOn)}, not billed yet</h2>
        <div class="fields">
          <label>Seats added <input type="number" min="1" max="500" step="1" bind:value={seats} oninput={edited} /></label>
          <label>Starts on <input type="date" min={books.contract.start} max={books.contract.end} bind:value={effective} oninput={edited} /></label>
        </div>
        <dl class={{ stale }}>
          <div><dt>Invoice for the added seats</dt><dd>{usd(books.change.cents)}</dd></div>
          <div class="how">{books.change.seats} × {usd(books.contract.seatPriceCents)} × {books.change.days} of {books.change.termDays} days</div>
          {#if books.catchUpCents > 0}
            <div><dt>Earned in closed months</dt><dd class="moved">{usd(books.catchUpCents)}</dd></div>
            <div class="how">Goes to {month(books.openMonth!)} as a catch-up. {intoClosed ? month(starts) : 'The closed month'} stays as reported.</div>
          {/if}
        </dl>
        <button class="main" onclick={postChange} disabled={busy || stale}>Post the change</button>
      {:else if books.stage === 'match' && books.wire}
        <h2>{usd(books.wire.cents)} arrived on {date(books.wire.date)}</h2>
        <p class="memo">{books.wire.ref} · {books.wire.payer} · “{books.wire.memo}”</p>
        <table class="match">
          <tbody>
            {#each open as invoice (invoice.id)}
              <tr>
                <td>{invoice.id}<small>{invoice.label}</small></td>
                <td class="num">{usd(invoice.openCents)}<small>open</small></td>
                {#if proposal}<td><input aria-label="Pay {invoice.id}" inputmode="decimal" bind:value={applied[invoice.id]} /></td>{/if}
              </tr>
            {/each}
            {#if proposal}
              <tr><td>Bank fee<small>kept by the bank</small></td><td></td><td><input aria-label="Bank fee" inputmode="decimal" bind:value={fee} /></td></tr>
            {/if}
          </tbody>
        </table>
        {#if proposal}
          <p class="source"><b>{proposal.source === 'model' ? 'Written by the language model' : 'Written by a rule, not a model'}.</b> {proposal.note}</p>
          {#if proposal.options.length > 1}
            <ul class="source">{#each proposal.options as option (option)}<li>{option}</li>{/each}</ul>
          {/if}
          <div class="buttons">
            <button class="main" onclick={() => postWire(false)} disabled={busy}>Approve and post</button>
            <button onclick={() => postWire(true)} disabled={busy}>Post, but crash halfway</button>
          </div>
        {:else}
          <button class="main" onclick={askAgent} disabled={busy}>{busy ? 'Matching…' : 'Ask the agent to match it'}</button>
        {/if}
      {:else if books.stage === 'close'}
        <h2>Nothing is waiting. October can close.</h2>
        <p>Closing posts the month's revenue{books.catchUpCents > 0 ? `, with the ${usd(books.catchUpCents)} catch-up,` : ''} then compares all four numbers with the ledger. If one is off, the close is undone.</p>
        <div class="buttons">
          <button class="main" onclick={close} disabled={busy}>Close October</button>
          <button onclick={redeliver} disabled={busy}>Bank sends the wire again</button>
        </div>
      {:else}
        <h2>{books.openMonth ? `${month(books.revenue.months.findLast((m) => m.closed)!.month)} is closed and the numbers agree.` : 'The year is closed. All of the contract is now revenue.'}</h2>
        <p>Still to earn: <b>{usd(books.balances['Deferred revenue']!)}</b>. Earned so far: <b>{usd(books.balances['Revenue']!)}</b>.</p>
        <div class="buttons">
          {#if books.openMonth}<button class="main" onclick={close} disabled={busy}>Close {month(books.openMonth)}</button>{/if}
          <button onclick={redeliver} disabled={busy}>Bank sends the wire again</button>
        </div>
      {/if}
      <p class={['message', { bad: message?.bad }]} role="status">{message?.text ?? ''}</p>
    </section>

    <Ties ties={books.ties} />
  </div>

  <Revenue revenue={books.revenue} openMonth={books.openMonth} preview={!books.change.posted} />
  <Entries entries={books.entries} />
</main>
