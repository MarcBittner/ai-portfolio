<script setup lang="ts">
import { onMounted, ref } from "vue";
import { api } from "./api";

interface Row {
  outcome: string; name: string; n: number; auto: number; faculty: number; exact_pct: number; exact_low_pct: number;
  within1_pct: number; auto_wrong: number; wrong_total: number; wrong_caught_pct: number; sent_but_right: number; decision: string;
}
const rows = ref<Row[]>([]);
const rule = ref({ exact: 0, within1: 0 });
onMounted(async () => { const r = await api<{ rows: Row[]; threshold: typeof rule.value }>("/api/eval"); rows.value = r.rows; rule.value = r.threshold; });
</script>

<template>
  <div class="card">
    <div class="lab">Ship rule, fixed before the run</div>
    <p>Auto-accept an outcome only if exact agreement with faculty on the artifacts the agent accepted is at least {{ Math.round(rule.exact * 100) }}% and within one level is at least {{ Math.round(rule.within1 * 100) }}%. Faculty levels here are the levels planted when the artifacts were generated; the agent never sees them.</p>
    <table>
      <tr><th>Outcome</th><th>Artifacts</th><th>Auto-accepted</th><th>Exact</th><th>Within 1</th><th>Wrong but accepted</th><th>Wrong ones sent to faculty</th><th>Decision</th></tr>
      <tr v-for="r in rows" :key="r.outcome">
        <td>{{ r.outcome }} {{ r.name }}</td><td>{{ r.n }}</td><td>{{ r.auto }} (faculty {{ r.faculty }})</td>
        <td>{{ r.exact_pct }}% <span class="mute">(low {{ r.exact_low_pct }}%)</span></td><td>{{ r.within1_pct }}%</td>
        <td :class="r.auto_wrong ? 'bad' : 'ok'">{{ r.auto_wrong }}</td>
        <td>{{ r.wrong_caught_pct }}% of {{ r.wrong_total }}</td>
        <td><span class="tag" :class="r.decision === 'AUTO_ACCEPT' ? 'auto' : 'faculty'">{{ r.decision === 'AUTO_ACCEPT' ? 'auto-accept' : 'all to faculty' }}</span></td>
      </tr>
    </table>
    <p class="note">"Low" is the lower end of a 95% interval on exact agreement. The misses that remain are work where a criterion is met in words the agent has no match for and no loose match either; they are the reason a term report still needs a faculty sample.</p>
  </div>
</template>
