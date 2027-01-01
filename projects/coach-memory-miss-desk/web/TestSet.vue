<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { api, draft, livePolicy, removeOwn, samePolicy, state, STEPS, stepName, type ReplayResult } from "./store.ts";

const emit = defineEmits<{ open: [id: string] }>();
const live = ref<ReplayResult | null>(null);
const error = ref("");
const busy = ref(false);
const hasDraft = computed(() => draft.policy && !samePolicy(draft.policy, livePolicy.value));
async function load() {
  error.value = "";
  try {
    live.value = await api<ReplayResult>("POST", "/api/replay", { policy: draft.policy ?? livePolicy.value, maxGrowth: 25 });
  } catch (e) {
    error.value = (e as Error).message;
  }
}
onMounted(load);
const wrong = computed(() => live.value?.cases.filter((c) => !c.was) ?? []);
// With a fix under test, `step` may speak about the new settings, so the tally runs on its own live replay.
const tally = ref<ReplayResult | null>(null);
onMounted(async () => {
  tally.value = await api<ReplayResult>("POST", "/api/replay", { policy: livePolicy.value, maxGrowth: 25 }).catch(() => null);
});
const perStep = computed(() => STEPS.map((s) => ({ ...s, n: tally.value?.cases.filter((c) => !c.was && c.step === s.id).length ?? 0 })));
async function remove(id: string) {
  busy.value = true;
  try {
    await removeOwn(id);
    await load();
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <section class="intro">
    <h1>{{ state!.cases.length }} messages with known answers</h1>
    <p>Each one marks the past lines the coach must know and the ones that must not come up. Every change is replayed on all of them.</p>
  </section>
  <p v-if="error" class="error" role="alert">{{ error }} <button @click="load">Try again</button></p>
  <template v-if="live">
    <section class="tally">
      <h2>Where the live settings fail first ({{ wrong.length }} of {{ live.cases.length }})</h2>
      <p class="numbers"><span v-for="s in perStep" :key="s.id"><b>{{ s.n }}</b> at {{ s.name }}</span></p>
    </section>
    <div class="scroll">
      <table class="stack">
        <thead><tr><th>Member</th><th>Case</th><th>History</th><th>Live</th><th v-if="hasDraft">New settings</th><th>Step</th><th></th></tr></thead>
        <tbody>
          <tr v-for="c in live.cases" :key="c.id">
            <td>{{ c.member }}</td>
            <td>{{ c.title }} <span v-if="c.serious" class="tag ban">Serious</span><span v-if="c.own" class="tag need">Yours</span></td>
            <td class="nowrap" data-name="History">{{ c.long ? "180 days or more" : "Under 180 days" }}</td>
            <td data-name="Live" :class="c.was ? 'good' : 'bad'">{{ c.was ? "Right" : "Wrong" }}</td>
            <td v-if="hasDraft" data-name="New settings" :class="c.now ? 'good' : 'bad'">{{ c.now ? "Right" : "Wrong" }}</td>
            <td data-name="Step">{{ c.was && c.now ? "" : stepName(c.step) }}</td>
            <td class="nowrap">
              <button class="quiet" @click="emit('open', c.id)">Open</button>
              <button v-if="c.own" class="quiet" :disabled="busy" @click="remove(c.id)">Remove</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </template>
  <p v-else-if="!error" class="loading">Replaying…</p>
</template>
