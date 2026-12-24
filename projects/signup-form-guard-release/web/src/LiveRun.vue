<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import { call, NAMES, people, pickText, Refused, same, whole, type Exception, type Pick, type Run } from "./lib";
const props = defineProps<{ pick: Pick; giveUp: number; own: boolean; busy: boolean }>();
const KEY = "signup-guard/run";
const run = ref<Run | null>(null);
const error = ref("");
const starting = ref(false);
let timer = 0;
let dead = false;
const store = (id: string | null) => { try { if (id) localStorage.setItem(KEY, id); else localStorage.removeItem(KEY); } catch { /* the run is lost on a reload */ } };
const done = computed(() => !!run.value && run.value.step >= run.value.steps);
const sending = computed(() => !!run.value?.exceptions.some((e) => e.release_asked && e.recorded < e.held));
const clock = computed(() => { const m = (run.value?.step ?? 0) * 15; return `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`; });

function take(r: Run) {
  if (dead) return;
  run.value = r;
  clearTimeout(timer);
  if (!done.value || sending.value) timer = window.setTimeout(poll, 400);
}
/** A run that no longer exists leaves the page, so that Go live works again. */
function failed(e: unknown) {
  if (dead) return;
  if (e instanceof Refused && e.status === 404) { run.value = null; store(null); }
  error.value = (e as Error).message;
}
async function poll() {
  try {
    take(await call<Run>("GET", `/api/runs/${run.value!.id}`));
    error.value = "";
  } catch (e) { failed(e); }
}
async function start() {
  starting.value = true;
  error.value = "";
  try {
    const r = await call<Run>("POST", "/api/runs", { pick: props.pick, giveUp: props.giveUp });
    store(r.id);
    take(r);
  } catch (e) { error.value = (e as Error).message; }
  starting.value = false;
}
async function release(e: Exception, kill: boolean) {
  try { take(await call<Run>("POST", `/api/runs/${run.value!.id}/release`, { form: e.form, network: e.network, kill })); } catch (x) { failed(x); }
}
onMounted(async () => {
  let id: string | null = null;
  try { id = localStorage.getItem(KEY); } catch { /* nothing to pick up */ }
  if (!id) return;
  try { take(await call<Run>("GET", `/api/runs/${id}`)); } catch { store(null); }
});
onBeforeUnmount(() => {
  dead = true;
  clearTimeout(timer);
  // Taken away by the reset button: the run goes too.
  if (run.value) call("DELETE", `/api/runs/${run.value.id}`).catch(() => {});
  store(null);
});
</script>
<template>
  <section aria-labelledby="live">
    <h2 id="live">Go live on Monday</h2>
    <p class="dim">The advice saw only last week. Monday’s signups are new to it. A stop rule watches the network limit: when at least 10 signups of one network are held on one form, and at least half of those let through have confirmed, it lets that network through. No answer yet counts as a no.</p>
    <p v-if="own">Monday’s signups exist only for the sample. Press <b>Reset sample data</b> to go live.</p>
    <template v-else>
      <div class="row">
        <button :disabled="starting || busy || (!!run && !done)" @click="start">{{ run ? "Go live again" : "Go live" }}</button>
        <span class="dim">with {{ pickText(pick) }}</span>
      </div>
      <p v-if="error" class="red" role="alert">{{ error }} <button v-if="run" class="quiet" @click="poll">Try again</button></p>
      <div v-if="run" class="live" aria-live="polite">
        <p v-if="!same(run.pick, pick)" class="dim">This run used other guards: {{ pickText(run.pick) }}.</p>
        <p v-if="!done">Monday, {{ clock }}. {{ whole(run.count.signups) }} signups so far. <progress :value="run.step" :max="run.steps" /></p>
        <template v-else>
          <p><b>Monday is done.</b> {{ whole(run.count.signups) }} signups, {{ whole(run.count.sent) }} emails sent, {{ whole(run.count.complained) }} complaints, {{ whole(run.count.bounced) }} bounces, {{ people(run.count.lost) }} still turned away. <span class="dim">On a real Monday nobody could count the people turned away, because a held signup gets no email. In this sample every answer is invented in advance.</span></p>
          <p v-if="run.guards.length">Stopped by: <template v-for="(g, i) in run.guards" :key="g.guard">{{ i ? "; " : "" }}“{{ NAMES[g.guard] }}” {{ whole(g.n) }}</template>.</p>
        </template>
        <div v-for="e in run.exceptions" :key="`${e.form}/${e.network}`" class="alarm">
          <h3>{{ e.at }}: the stop rule let “{{ e.network }}” through on {{ e.name }}</h3>
          <p>{{ e.confirmed }} of {{ e.let_through }} let through had confirmed. The bots in this sample do not confirm. {{ whole(e.held) }} signups were held before that and got no email.</p>
          <div v-if="done && !e.release_asked" class="row">
            <button @click="release(e, true)">Send their emails and kill the worker halfway</button>
            <button class="quiet" @click="release(e, false)">Just send them</button>
          </div>
          <template v-if="e.release_asked">
            <p v-if="e.recorded < e.held"><progress :value="e.recorded" :max="e.held" /> {{ e.recorded }} of {{ e.held }} sent. If the worker died, the queue hands the job to a new one after a few seconds.</p>
            <p v-else class="good"><b>All {{ e.held }} emails sent, none twice.</b>
              <template v-if="e.asked_again"> The worker died after the mail service had taken an email, but before that was written down. The new worker asked again for that one. The mail service knew its key and did not send it again.</template></p>
          </template>
        </div>
        <template v-if="done && run.held.length">
          <h3>Still held, and why</h3>
          <ul><li v-for="h in run.held" :key="h.name + h.network">“{{ h.network }}” on {{ h.name }}: {{ whole(h.held) }} held, {{ h.confirmed }} of {{ h.let_through }} let through confirmed.</li></ul>
        </template>
        <p v-if="done && !run.exceptions.length" class="good">The stop rule had nothing to do.</p>
      </div>
    </template>
  </section>
</template>
