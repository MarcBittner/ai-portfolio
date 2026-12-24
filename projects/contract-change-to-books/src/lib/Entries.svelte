<script lang="ts">
  import { usd } from './money';
  import type { Entry } from './types';
  let { entries }: { entries: Entry[] } = $props();
  let all = $state(false);
  const shown = $derived(all ? entries : entries.slice(0, 3));
</script>

<section aria-label="Ledger entries">
  <h2>Ledger, newest first</h2>
  <div class="scroll">
    <table>
      <thead><tr><th>Date</th><th>Entry</th><th class="num">Debit</th><th class="num">Credit</th></tr></thead>
      {#each shown as e (e.id)}
        <tbody>
          <tr class="entry"><td class="nowrap">{e.date}</td><td><b>{e.memo}</b></td><td></td><td></td></tr>
          {#each e.lines as l, i (i)}
            <tr><td></td><td class={{ credit: l.credit > 0 }}>{l.account}</td><td class="num">{l.debit ? usd(l.debit) : ''}</td><td class="num">{l.credit ? usd(l.credit) : ''}</td></tr>
          {/each}
        </tbody>
      {/each}
    </table>
  </div>
  <button class="quiet" onclick={() => (all = !all)}>{all ? 'Show the last 3 entries' : `Show all ${entries.length} entries`}</button>
</section>
