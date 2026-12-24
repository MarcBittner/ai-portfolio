<script lang="ts">
  import { usd } from './money';
  import type { State } from './types';
  let { revenue, openMonth, preview }: { revenue: State['revenue']; openMonth: string | null; preview: boolean } = $props();

  const name = (m: string) => new Date(`${m}-01T00:00:00Z`).toLocaleDateString('en-US', { month: 'short', timeZone: 'UTC' });
  const sum = (ns: number[]) => ns.reduce((a, b) => a + b, 0);
  const added = $derived(revenue.lines.find((l) => l.kind === 'seats-added'));
  // Quiet early months fold into one column so the change stays in view.
  const from = $derived(Math.min(8, Math.max(0, added?.earned.findIndex((n) => n > 0) ?? 8)));
  const fold = (ns: number[]) => (from > 0 ? [sum(ns.slice(0, from)), ...ns.slice(from)] : ns);
  const heads = $derived([
    ...(from > 0 ? [{ label: from === 1 ? 'Jan' : `Jan–${name(revenue.months[from - 1]!.month)}`, closed: true, open: false }] : []),
    ...revenue.months.slice(from).map((m) => ({ label: name(m.month), closed: m.closed, open: m.month === openMonth }))
  ]);
  const totals = $derived(revenue.months.map((_, i) => sum(revenue.lines.map((l) => l.posted[i]!))));
  const rows = $derived(revenue.lines.map((line) => ({ line, earned: fold(line.earned), posted: fold(line.posted) })));
</script>

<section aria-label="Revenue by month">
  <h2>Revenue by month{preview ? ', if you post the change' : ''}</h2>
  <div class="scroll">
    <table class="months">
      <thead>
        <tr>
          <th></th>
          {#each heads as h (h.label)}
            <th class={['num', { locked: h.closed, open: h.open }]}>{h.label}<small>{h.closed ? 'closed' : h.open ? 'open' : 'planned'}</small></th>
          {/each}
          <th class="num">Total</th>
        </tr>
      </thead>
      <tbody>
        {#each rows as { line, earned, posted } (line.kind)}
          <tr>
            <th>{line.label}</th>
            {#each posted as n, i (i)}
              <td class={['num', { locked: heads[i]!.closed, open: heads[i]!.open, late: n > earned[i]! }]}>
                {#if n < earned[i]!}
                  {usd(n)}<small class="moved">{usd(earned[i]! - n)} came too late</small>
                {:else if n > earned[i]!}
                  <b>{usd(n)}</b><small class="moved">with {usd(n - earned[i]!)} catch-up</small>
                {:else}{n ? usd(n) : '–'}{/if}
              </td>
            {/each}
            <td class="num">{usd(sum(line.posted))}</td>
          </tr>
        {/each}
      </tbody>
      <tfoot>
        <tr>
          <th>Revenue in the books</th>
          {#each fold(totals) as n, i (i)}<td class={['num', { locked: heads[i]!.closed, open: heads[i]!.open }]}>{usd(n)}</td>{/each}
          <td class="num">{usd(sum(totals))}</td>
        </tr>
      </tfoot>
    </table>
  </div>
</section>
