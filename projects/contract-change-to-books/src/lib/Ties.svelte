<script lang="ts">
  import { usd } from './money';
  import type { Tie } from './types';
  let { ties }: { ties: Tie[] } = $props();
  const off = $derived(ties.filter((t) => t.difference !== 0).length);
</script>

<section aria-label="Do the numbers agree">
  <h2>{off ? `${off} of ${ties.length} numbers differ, and here is why` : `All ${ties.length} numbers agree with the ledger`}</h2>
  <div class="scroll">
    <table>
      <thead><tr><th>Contract, invoices, bank</th><th class="num">They say</th><th class="num">Ledger says</th><th class="num">Difference</th></tr></thead>
      <tbody>
        {#each ties as t (t.id)}
          <tr>
            <td>{t.label}{#if t.reason}<small class={{ bad: !t.planned, moved: t.planned }}>{t.reason}</small>{/if}</td>
            <td class="num">{usd(t.source)}</td>
            <td class="num">{usd(t.ledger)}</td>
            <td class="num">
              {#if t.difference === 0}<span class="ok">✓ agrees</span>{:else}<b class={{ bad: !t.planned, moved: t.planned }}>{usd(t.difference)}</b>{/if}
            </td>
          </tr>
        {/each}
      </tbody>
    </table>
  </div>
</section>
