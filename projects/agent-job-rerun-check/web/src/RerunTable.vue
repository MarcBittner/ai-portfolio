<script setup lang="ts">
import { nextTick, ref } from "vue";
import type { Job } from "./types";
import { rowName, times } from "./view";

defineProps<{ job: Job; measured: number[][] | null; picked: number }>();
const emit = defineEmits<{ pick: [row: number] }>();
const story = ref<HTMLElement>();
/** On a phone the two runs are below the table, so bring them into view. */
async function pick(row: number) {
  emit("pick", row);
  await nextTick();
  if (innerWidth <= 600) story.value?.scrollIntoView({ behavior: "smooth", block: "nearest" });
}
const heads = (kind: string, n: number) => (kind === "two" ? ["First worker", "Second worker"][n] : ["First run", "Next run"][n]);
</script>

<template>
  <div class="scroll">
    <table>
      <thead>
        <tr>
          <th>For one order, when this happens and the job runs again</th>
          <th v-for="e in job.effects" :key="e.label + e.line">{{ e.label }}</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="(s, i) in job.scenarios" :key="s.kind + s.after" :class="{ picked: i === picked }">
          <td><button :aria-pressed="i === picked" @click="pick(i)">{{ rowName(s) }}</button></td>
          <td v-for="(c, n) in s.counts" :key="n" :data-name="job.effects[n].label" :class="c === 1 ? 'once' : job.effects[n].kind === 'mail' || job.effects[n].harmless ? 'soft' : 'wrong'">
            {{ times(c) }}<small v-if="c > 1 && job.effects[n].harmless"> harmless: that job may run twice</small><small v-if="measured"> ran: {{ times(measured[i]?.[n] ?? 0) }}</small>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
  <div v-if="job.scenarios[picked]?.runs.length" ref="story" class="story" aria-live="polite">
    <div v-for="(run, n) in job.scenarios[picked].runs" :key="n">
      <h4>{{ heads(job.scenarios[picked].kind, n) }}</h4>
      <ol>
        <li v-for="(t, i) in run" :key="i" :class="t.state"><i v-if="t.line">{{ t.line }}</i>{{ t.text }}</li>
      </ol>
    </div>
    <p v-if="!job.again && job.scenarios[picked].runs.length < 2" class="small">One try only: nobody runs it again.</p>
  </div>
</template>
