<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from "vue";
import { call, daysText, goodRules, people, pickText, same, share, START, whole, type Answer, type Own, type Pick, type Rules } from "./lib";
import FormTable from "./FormTable.vue";
import GuardTable from "./GuardTable.vue";
import LiveRun from "./LiveRun.vue";
import NumberField from "./NumberField.vue";
import OwnRows from "./OwnRows.vue";

const KEY = "signup-guard/1";
function saved(): { rules: Rules; pick: Pick | null } {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) ?? "null");
    if (goodRules(s?.rules)) return s;
  } catch { /* storage is blocked or broken: start with the sample */ }
  return { rules: structuredClone(START), pick: null };
}
const first = saved();
const rules = ref<Rules>(first.rules);
const pick = ref<Pick | null>(first.pick);
const own = ref<Own | null>(null);
const answer = ref<Answer | null>(null);
const before = ref<Answer | null>(null);
const error = ref("");
const busy = ref(false);
const epoch = ref(0);
const top = ref<HTMLElement | null>(null);
let stop: AbortController | null = null;
let timer = 0;
// Two answers are compared only when the same signups were replayed.
let comparable = true;

const body = computed(() => ({ ...rules.value, pick: pick.value, ...(own.value ?? {}) }));

async function load() {
  stop?.abort();
  const mine = (stop = new AbortController());
  busy.value = true;
  try {
    const got = await call<Answer>("POST", "/api/replay", body.value, mine.signal);
    if (comparable && answer.value && !same(answer.value.advice, got.advice)) before.value = answer.value;
    comparable = true;
    answer.value = got;
    error.value = "";
  } catch (e) {
    if (mine.signal.aborted) return;
    error.value = (e as Error).message;
  }
  busy.value = false;
}
watch([rules, pick, own], () => {
  try { localStorage.setItem(KEY, JSON.stringify({ rules: rules.value, pick: pick.value })); } catch { /* a reload starts with the sample */ }
  clearTimeout(timer);
  timer = window.setTimeout(load, 200);
}, { deep: true });
onMounted(load);

function reset() {
  before.value = null;
  comparable = false;
  own.value = null;
  pick.value = null;
  rules.value = structuredClone(START);
  epoch.value++;
}
function useOwn(rows: Own | null) {
  before.value = null;
  comparable = false;
  pick.value = null;
  own.value = rows;
  nextTick(() => top.value?.scrollIntoView({ block: "start" }));
}
function moreDays() {
  rules.value.days = answer.value!.next!.days;
  pick.value = null;
  nextTick(() => top.value?.scrollIntoView({ block: "nearest" }));
}
const yours = computed(() => answer.value && !same(answer.value.pick, answer.value.advice));
</script>

<template>
  <header>
    <p class="dim small">For the manager of a team that runs signup forms for many customers</p>
    <h1>Bots got into your signup forms. Which guard ships this week?</h1>
    <p class="lead">Bots type strangers’ addresses into your customers’ forms, and each one sends a confirmation email. Complaints and bounces then hurt delivery for every customer. But a guard that is too strict turns away real subscribers. This page replays {{ own ? "your" : "last week’s" }} {{ answer ? whole(answer.nothing.signups) : "" }} signups through every set of guards and picks one your team can finish.</p>
  </header>

  <p v-if="error" class="error" role="alert">{{ error }} <button class="quiet" @click="load">Try again</button></p>
  <p v-if="!answer && !error">Replaying last week…</p>

  <template v-if="answer">
    <section ref="top" class="verdict" :class="{ bad: !answer.adviceScore.ok }" aria-live="polite" :aria-busy="busy">
      <p class="dim small">Advice for {{ daysText(rules.days) }} of engineer time</p>
      <h2 v-if="answer.adviceScore.ok">Ship: {{ pickText(answer.advice) }}</h2>
      <h2 v-else>No set of guards you can finish in {{ daysText(rules.days) }} keeps both limits.</h2>
      <p v-if="!answer.adviceScore.ok">The closest is {{ pickText(answer.advice) }}.</p>
      <div class="facts">
        <div><b>{{ share(answer.nothing.complaintShare) }} → {{ share(answer.adviceScore.complaintShare) }}</b><span>of emails got a complaint, limit {{ share(rules.complaints) }}</span></div>
        <div><b>{{ share(answer.nothing.bounceShare) }} → {{ share(answer.adviceScore.bounceShare) }}</b><span>of emails bounced, limit {{ share(rules.bounces) }}</span></div>
        <div><b>{{ people(answer.adviceScore.lost) }}</b><span>turned away, of {{ whole(answer.nothing.confirmed) }} who confirmed</span></div>
        <div><b>{{ daysText(answer.adviceScore.days) }}</b><span>of work, of {{ daysText(rules.days) }} free</span></div>
      </div>
      <p v-if="answer.next" class="next">
        With <b>{{ daysText(answer.next.days) }}</b> the advice becomes {{ pickText(answer.next.pick) }}:
        <template v-if="answer.next.score.ok && !answer.adviceScore.ok">both limits are kept and {{ people(answer.next.score.lost) }} turned away.</template>
        <template v-else>{{ people(answer.next.score.lost) }} turned away instead of {{ whole(answer.adviceScore.lost) }}.</template>
        <button class="quiet" @click="moreDays">Use that many days</button>
      </p>
      <p v-if="!own"><a class="button" href="#live">Try it on Monday’s signups</a></p>
      <p v-if="before" class="dim">Before this change: {{ pickText(before.advice) }}, {{ people(before.adviceScore.lost) }} turned away.</p>
    </section>

    <section aria-labelledby="rules">
      <h2 id="rules">Your limits</h2>
      <p class="dim">The limits, the days and the share who leave at a check are starting guesses. Put in your own.</p>
      <div class="fields">
        <NumberField label="Engineer days free this week" v-model="rules.days" :max="50" :step="0.5" />
        <NumberField label="Complaints, at most (%)" v-model="rules.complaints" :max="100" :scale="100" />
        <NumberField label="Bounces, at most (%)" v-model="rules.bounces" :max="100" :scale="100" />
        <NumberField label="Real people who leave at a check (%)" v-model="rules.giveUp" :max="100" :scale="100" />
        <button class="quiet" @click="reset">Reset sample data</button>
      </div>
    </section>

    <GuardTable :answer="answer" :rules="rules" :busy="busy" @pick="(p: Pick) => (pick = p)" @days="(k, n) => (rules.guardDays[k] = n)" />
    <p v-if="yours" class="yours">
      <b>Your own choice</b> is {{ pickText(answer.pick) }}: {{ share(answer.pickScore.complaintShare) }} complaints, {{ share(answer.pickScore.bounceShare) }} bounces,
      {{ people(answer.pickScore.lost) }} turned away, {{ daysText(answer.pickScore.days) }} of work<template v-if="answer.pickScore.days > rules.days">, more than you have</template>.
      <button class="quiet" @click="pick = null">Back to the advice</button>
    </p>

    <FormTable :answer="answer" :body="{ ...body, pick: answer.pick }" />
    <LiveRun :key="epoch" :pick="answer.pick" :give-up="rules.giveUp" :own="!!own" :busy="busy" />
    <OwnRows :key="`own${epoch}`" :using="own ? own.rows.length : 0" @use="useOwn" />
  </template>
  <footer>“Real people” are those who pressed the link in the confirmation email. The replay works because no guard was on last week, so every signup got an email and could answer. All customers, signups and addresses are invented, and no real email is sent. Your own table is replayed and dropped at once. A run of Monday can be deleted after two hours.</footer>
</template>
