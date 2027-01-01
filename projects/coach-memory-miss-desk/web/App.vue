<script setup lang="ts">
import { onMounted, onUnmounted, ref } from "vue";
import AddMiss from "./AddMiss.vue";
import FixDesk from "./FixDesk.vue";
import TestSet from "./TestSet.vue";
import { api, draft, forget, notice, refresh, state, take, type State } from "./store.ts";

const TABS = [["fix", "Find and fix"], ["test-set", "Test set"], ["add", "Add a miss"]] as const;
type Tab = (typeof TABS)[number][0];
const tab = ref<Tab>("fix");
const caseId = ref("");
const failed = ref("");
const busy = ref(false);
const round = ref(0);

function readHash() {
  const [t, id] = location.hash.slice(1).split("/");
  const next = TABS.some(([x]) => x === t) ? (t as Tab) : "fix";
  if (next !== tab.value) notice.value = "";
  tab.value = next;
  const known = state.value?.cases ?? [];
  if (id && known.some((c) => c.id === id)) caseId.value = id;
  else if (!known.some((c) => c.id === caseId.value)) caseId.value = known.find((c) => !c.own)?.id ?? "";
}
function open(id: string) {
  caseId.value = id;
  location.hash = `fix/${id}`;
  window.scrollTo({ top: 0 });
}
async function start() {
  failed.value = "";
  try {
    await refresh();
    readHash();
  } catch (e) {
    failed.value = (e as Error).message;
  }
}
async function reset() {
  busy.value = true;
  try {
    const s = await api<State>("POST", "/api/reset", {});
    forget();
    take(s);
    draft.policy = null;
    notice.value = "Sample data is back: version 1 is live and your own misses are gone.";
    caseId.value = "";
    location.hash = "fix";
    readHash();
    round.value++;
  } catch (e) {
    notice.value = (e as Error).message;
  } finally {
    busy.value = false;
  }
}
onMounted(() => {
  window.addEventListener("hashchange", readHash);
  void start();
});
onUnmounted(() => window.removeEventListener("hashchange", readHash));
</script>

<template>
  <header class="top">
    <a class="brand" href="#fix">Coach memory miss desk</a>
    <nav aria-label="Screens">
      <a v-for="[id, name] in TABS" :key="id" :href="`#${id}`" :aria-current="tab === id ? 'page' : undefined">{{ name }}</a>
    </nav>
    <div v-if="state" class="top-right">
      <span>Live: version {{ state.live }}</span>
      <button class="quiet" :disabled="busy" @click="reset">Reset sample data</button>
    </div>
  </header>
  <p v-if="notice" class="notice" role="status">{{ notice }} <button class="link" @click="notice = ''">Close</button></p>
  <main>
    <p v-if="failed" class="error" role="alert">{{ failed }} <button @click="start">Try again</button></p>
    <p v-else-if="!state" class="loading">Loading the sample conversations…</p>
    <template v-else>
      <FixDesk v-if="tab === 'fix' && caseId" :key="round" :case-id="caseId" @open="open" />
      <TestSet v-else-if="tab === 'test-set'" @open="open" />
      <AddMiss v-else-if="tab === 'add'" @open="open" />
    </template>
  </main>
  <footer>All members, conversations and messages are invented.</footer>
</template>
