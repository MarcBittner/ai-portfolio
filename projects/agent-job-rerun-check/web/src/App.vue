<script setup lang="ts">
import { computed, onMounted, reactive, ref, shallowRef } from "vue";
import { call } from "./api";
import CodeView from "./CodeView.vue";
import RerunTable from "./RerunTable.vue";
import type { Facts, Measured, Review, Rewrite, Sample } from "./types";
import { agreement, lineMarks, loadLine, verdict } from "./view";

const KEEP = "agent-job-rerun-check";
const samples = shallowRef<Sample[]>([]);
const start = ref<Facts | null>(null);
const facts = reactive({} as Facts);
const current = ref("");
const code = ref("");
const draft = ref("");
const editing = ref(false);
const review = shallowRef<Review | null>(null);
const picked = ref({ job: 0, row: 0 });
const measured = shallowRef<Measured | null>(null);
const rewrite = shallowRef<Rewrite | null>(null);
const error = ref("");
const factsError = ref("");
const busy = ref("");
const copied = ref("");
const hasModel = ref(false);

const tasks = computed(() => [...new Set(samples.value.map((s) => s.task))]);
const sample = computed(() => samples.value.find((s) => s.id === current.value));
const isSample = computed(() => !!sample.value && sample.value.code.trim() === code.value.trim());
const canAsk = computed(() => (hasModel.value && !!review.value?.brief) || (isSample.value && !!sample.value?.next));
const words = computed(() => review.value && verdict(review.value));
const marks = computed(() => (review.value ? lineMarks(review.value) : new Map()));
const row = computed(() => review.value?.jobs[picked.value.job]?.scenarios[picked.value.row]);
const agreed = computed(() => review.value && measured.value && agreement(review.value.jobs, measured.value));

let asked = 0;
async function work(name: string, f: () => Promise<void>) {
  if (busy.value) return;
  busy.value = name;
  error.value = "";
  try {
    await f();
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    busy.value = "";
  }
}

function keep() {
  try {
    sessionStorage.setItem(KEEP, JSON.stringify({ current: current.value, code: code.value, facts }));
  } catch {
    // Storage is off: a reload then starts with the first sample.
  }
}

/** The newest question wins, so a slow answer never replaces a later one. */
let good = "";
async function check(next: string, fromFacts = false) {
  clearTimeout(timer);
  const mine = ++asked;
  const problem = fromFacts ? factsError : error;
  error.value = factsError.value = "";
  try {
    const r = await call<Review>("/api/review", { code: next, facts });
    if (mine !== asked) return false;
    code.value = next;
    review.value = r;
    measured.value = null;
    rewrite.value = null;
    copied.value = "";
    good = JSON.stringify(facts);
    const j = r.jobs.findIndex((x) => x.verdict === r.verdict && x.scenarios.length && x.findings.length === Math.max(...r.jobs.map((y) => y.findings.length)));
    const bad = r.jobs[Math.max(0, j)].scenarios.findIndex((s) => s.counts.some((c) => c !== 1));
    picked.value = { job: Math.max(0, j), row: Math.max(0, bad) };
    keep();
    return true;
  } catch (e) {
    if (mine === asked) problem.value = (e as Error).message;
    return false;
  }
}

async function open(s: Sample) {
  // A half-typed number must not block the next job.
  if (factsError.value && good) Object.assign(facts, JSON.parse(good));
  editing.value = false;
  const before = [current.value, facts.tables];
  current.value = s.id;
  facts.tables = s.tables;
  // The marked button always belongs to the review on the page.
  if (!(await check(s.code)) && error.value) [current.value, facts.tables] = before;
}

function own() {
  current.value = "own";
  draft.value = "";
  editing.value = true;
}

function edit() {
  draft.value = code.value;
  editing.value = true;
}

async function useDraft() {
  if (await check(draft.value)) editing.value = false;
}

async function reset() {
  Object.assign(facts, start.value);
  await open(samples.value[0]);
}

const measure = () => work("measure", async () => {
  const mine = asked;
  const r = await call<{ jobs: Measured }>("/api/measure", { code: code.value, facts });
  if (mine === asked) measured.value = r.jobs;
});

const ask = () => work("rewrite", async () => {
  const mine = asked;
  const r = await call<Rewrite>("/api/rewrite", { code: code.value, facts });
  if (mine === asked) rewrite.value = r;
});

async function take() {
  const r = rewrite.value;
  if (!r?.code) return;
  if (r.tables) facts.tables = r.tables;
  current.value = samples.value.find((s) => s.code.trim() === r.code!.trim())?.id ?? "own";
  await check(r.code);
  scrollTo({ top: 0, behavior: "smooth" });
}

async function copy() {
  try {
    await navigator.clipboard.writeText(review.value!.brief);
    copied.value = "Copied";
  } catch {
    copied.value = "This browser blocks copying. Select the text.";
  }
}

let timer = 0;
function factsChanged() {
  clearTimeout(timer);
  timer = window.setTimeout(() => check(code.value, true), 350);
}

onMounted(() => work("start", async () => {
  const first = await call<{ samples: Sample[]; facts: Facts; model: boolean }>("/api/samples");
  samples.value = first.samples;
  start.value = first.facts;
  hasModel.value = first.model;
  Object.assign(facts, first.facts);
  try {
    const kept = JSON.parse(sessionStorage.getItem(KEEP) ?? "null");
    if (kept?.code) {
      Object.assign(facts, kept.facts);
      current.value = kept.current;
      if (await check(kept.code)) return;
    }
  } catch {
    // Damaged storage: start over.
  }
  await reset();
}));

const NUMBERS: [keyof Facts, string][] = [
  ["items", "Orders waiting"],
  ["httpMs", "One outside call, ms"],
  ["queryMs", "One query, ms"],
  ["inner", "Rows in an inner loop"],
  ["timeout", "Job timeout, s"],
  ["retryAfter", "Queue retry_after, s"],
  ["tries", "Tries, if the class names none"],
];
</script>

<template>
  <header>
    <div>
      <h1>Agent Job Rerun Check</h1>
      <p>For the developer who reviews an agent's code before it ships. The page reads a queued Laravel job and works out what happens twice, or never, when a worker dies and the queue runs the job again. Press a table row to see both runs, or paste your own job.</p>
    </div>
    <button @click="reset">Reset sample data</button>
  </header>

  <nav aria-label="Jobs to review">
    <div v-for="t in tasks" :key="t" class="task">
      <span>{{ t }}</span>
      <div>
        <button v-for="s in samples.filter((x) => x.task === t)" :key="s.id" :aria-pressed="s.id === current" @click="open(s)">{{ s.name }}</button>
      </div>
    </div>
    <div class="task">
      <span>Your code</span>
      <div><button :aria-pressed="current === 'own'" @click="own">Paste a job</button></div>
    </div>
  </nav>

  <p v-if="error" class="error" role="alert">{{ error }}</p>

  <section v-if="editing" class="editor">
    <h2>{{ current === "own" ? "Paste a job class" : "Change the code" }}</h2>
    <p>The whole class with its <code>handle()</code> method. The code is read, never run.</p>
    <textarea v-model="draft" rows="20" spellcheck="false" aria-label="PHP code" placeholder="class SendInvoices implements ShouldQueue { public function handle(): void { … } }"></textarea>
    <div class="row">
      <button class="main" @click="useDraft">Review this code</button>
      <button v-if="code" @click="editing = false; current = samples.find((s) => s.code.trim() === code.trim())?.id ?? 'own'">Back without changes</button>
    </div>
  </section>

  <template v-if="review && words && !editing">
    <section class="verdict" :class="review.verdict" aria-live="polite">
      <h2>{{ words.title }}</h2>
      <p>{{ words.text }}</p>
      <p v-if="isSample && sample?.note && facts.tables === sample.tables" class="small">{{ sample.note }}</p>
      <div class="row">
        <button v-if="canAsk" class="main" :disabled="!!busy" @click="ask">{{ busy === "rewrite" ? "Waiting for the rewrite…" : hasModel ? "Ask the model for a rewrite" : "Show the next try" }}</button>
        <button v-if="isSample" :disabled="!!busy" @click="measure">{{ busy === "measure" ? "Running…" : "Run it for real" }}</button>
      </div>
    </section>

    <section v-if="rewrite" class="rewrite" aria-live="polite">
      <h3>{{ rewrite.source === "model" ? "The model's rewrite" : rewrite.source === "stored" ? "The next try, stored with the sample" : "No rewrite" }}</h3>
      <p>{{ rewrite.reason }}</p>
      <ul v-if="rewrite.checks.length" class="checks">
        <li v-for="c in rewrite.checks" :key="c.text" :class="c.ok ? 'ok' : 'bad'">{{ c.text }}</li>
      </ul>
      <button v-if="rewrite.code" class="main" @click="take">Review this version</button>
    </section>

    <div class="split">
      <CodeView :code="code" :marks="marks" :at="row?.line ?? 0" @edit="edit" />
      <div>
        <section v-for="(job, n) in review.jobs" :key="n">
          <h3>{{ job.name }}</h3>
          <p class="small">{{ loadLine(job.load) }}</p>
          <RerunTable v-if="job.effects.length" :job="job" :measured="measured?.[n] ?? null" :picked="picked.job === n ? picked.row : -1" @pick="(i) => (picked = { job: n, row: i })" />
          <p v-else>This class calls, writes and mails nothing these rules can see.</p>
          <p v-if="job.assumed.length" class="small">Not decidable from the code, so assumed: {{ job.assumed.join("; ") }}.</p>
          <p v-if="job.not_read.length" class="small">Not understood, so not judged: {{ job.not_read.join("; ") }}.</p>
        </section>
        <p v-if="agreed && agreed.rows" class="agreed" :class="{ bad: agreed.same < agreed.rows }" role="status">
          The app ran this job for real in {{ agreed.rows }} cases, with SQLite and a pretend supplier. {{ agreed.same }} of {{ agreed.rows }} gave the counts in the table.
        </p>
      </div>
    </div>

    <section>
      <h3>What to correct</h3>
      <template v-for="job in review.jobs" :key="job.name">
        <article v-for="f in job.findings" :key="f.id + f.line + f.title" :class="['finding', f.severity]">
          <h4><span>{{ f.severity === "stop" ? "Stops the merge" : f.severity === "fix" ? "Correct" : "Your choice" }}</span> {{ f.title }} <small>line {{ f.line }}</small></h4>
          <p>{{ f.text }}</p>
          <p class="ask">{{ f.ask }}</p>
        </article>
      </template>
      <p v-if="review.jobs.every((j) => !j.findings.length)">The rules found nothing to correct.</p>
    </section>

    <section>
      <h3>Your numbers</h3>
      <p>The code does not show these. Change one and the review changes with it.</p>
      <div class="facts" @input="factsChanged">
        <label v-for="[key, name] in NUMBERS" :key="key">{{ name }}<input v-model.number="(facts as any)[key]" type="number" min="0" /></label>
        <label class="wide">Tables, rows and indexes<textarea v-model="facts.tables" rows="4" spellcheck="false"></textarea></label>
      </div>
      <p v-if="factsError" class="error" role="alert">{{ factsError }} The review above still uses the last valid numbers.</p>
    </section>

    <section v-if="review.brief">
      <h3>Message for the agent</h3>
      <pre>{{ review.brief }}</pre>
      <button @click="copy">{{ copied || "Copy the message" }}</button>
    </section>
  </template>

  <footer>The jobs, orders and supplier are invented. The page reads one job for one order at a time. It does not know your models, your supplier's rules or your database.</footer>
</template>
