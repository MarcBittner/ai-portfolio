<script setup lang="ts">
import { ref } from "vue";
import { api, type Measure } from "./api";
import Tag from "./Tag.vue";

type Row = Measure & { name: string };
interface TeamData {
  rows: Row[];
  total: { claimed_avg_pct: number; measured_avg_pct: number; engineers_abstained: number };
}
const emit = defineEmits<{ pick: [uid: string] }>();
const d = ref<TeamData | null>(null);
api<TeamData>("/api/team").then((x) => (d.value = x));
</script>

<template>
  <div v-if="d">
    <div class="card">
      <b>Team claim vs measurement.</b> Engineers estimate {{ d.total.claimed_avg_pct }}% saved on
      average; measured after rework: {{ d.total.measured_avg_pct }}%. {{ d.total.engineers_abstained }}
      engineers have too little data and get no verdict. Click a row.
    </div>
    <div class="card">
      <table>
        <tr><th>Engineer</th><th>PRs (assisted)</th><th>Says</th><th>Measured, after rework</th><th>Verdict</th></tr>
        <tr v-for="r in d.rows" :key="r.uid" class="row" @click="emit('pick', r.uid)">
          <td>{{ r.name }}</td>
          <td>{{ r.n }} ({{ r.n_assisted }})</td>
          <td>{{ r.claimed_pct }}%</td>
          <td>
            <span v-if="r.verdict === 'TOO_LITTLE'" class="mute">no verdict</span>
            <template v-else>
              {{ r.adjusted_saving_pct }}%
              <span class="mute">({{ r.adjusted_ci_pct![0] }} to {{ r.adjusted_ci_pct![1] }})</span>
              <span v-if="!r.claim_holds" class="bad"> claim not supported</span>
            </template>
          </td>
          <td><Tag :v="r.verdict" /></td>
        </tr>
      </table>
    </div>
  </div>
  <div v-else class="card">Loading...</div>
</template>
