<script setup lang="ts">
import { ref } from "vue";
import { api } from "./api";
import Tag from "./Tag.vue";

interface Row { class: string; n: number; correct: number; rate: number; gate: number; pass: boolean; confusion: Record<string, number> }
const d = ref<{ seeds: number; rows: Row[]; overclaim_caught: string; pass: boolean } | null>(null);
api<NonNullable<typeof d.value>>("/api/eval").then((x) => (d.value = x));
const wrong = (r: Row) =>
  Object.entries(r.confusion).filter(([k]) => k !== r.class).map(([k, v]) => `${k} x${v}`).join(", ") || "none";
</script>

<template>
  <div v-if="d" class="card">
    <b>Does the measurement find the effect that was planted?</b> The generator plants a known effect per engineer; the
    measurement never sees it. {{ d.seeds }} random teams x 7 engineers.
    <table>
      <tr><th>Planted class</th><th>Correct</th><th>Rate</th><th>Gate</th><th>Wrong calls</th></tr>
      <tr v-for="r in d.rows" :key="r.class">
        <td><Tag :v="r.class" /></td>
        <td>{{ r.correct }}/{{ r.n }}</td>
        <td>{{ r.rate }}</td>
        <td :class="r.pass ? 'ok' : 'bad'">{{ r.pass ? "pass" : "FAIL" }} &ge; {{ r.gate }}</td>
        <td class="mute">{{ wrong(r) }}</td>
      </tr>
    </table>
    <p>
      Overclaim caught for the engineer who says 40% but measures 0%: <b>{{ d.overclaim_caught }}</b> teams. Overall gate:
      <b :class="d.pass ? 'ok' : 'bad'">{{ d.pass ? "pass" : "fail" }}</b>.
    </p>
    <div class="note">Effects are planted large enough to detect with about 60 PRs. Smaller effects come back as "no clear change", which is the honest answer at this sample size.</div>
  </div>
  <div v-else class="card">Running the eval...</div>
</template>
