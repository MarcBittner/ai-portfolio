<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from "vue";
import { type Cell, type Checked, type Chunk, type Job, type Ran, type Setup, type Step, setup, type Test, work } from "./api";
import { CHECKS, consequence, ms, plural, sameAsFirst, signed, WORD } from "./view";

const base = ref<Setup>();
const test = ref<Test>();
const csv = ref<string>();
const problem = ref("");
const busy = ref<"" | "check" | "run" | "open">("");
const ahead = ref(0);
// Raised when the page moves on, so an old job can no longer write to the screen.
let turn = 0;

const picked = ref("stream");
const steps = ref<Record<string, Step>>({});
const verdicts = ref<Record<string, Checked & { steps: Record<string, Step> }>>({});

const runBuild = ref("production");
const workers = ref(3);
const kill = ref(true);
const chunks = ref<Chunk[]>([]);
const runs = ref<Ran[]>([]);

const showFile = ref(false);
const draft = ref("");

const candidates = computed(() => base.value?.builds.filter((b) => b.id !== "production") ?? []);
const nameOf = (id: string) => base.value?.builds.find((b) => b.id === id)?.name ?? id;
const verdict = computed(() => verdicts.value[picked.value]);
const shownSteps = computed(() => (busy.value === "check" ? steps.value : verdict.value?.steps ?? {}));
const called = computed(() => test.value?.cells.filter((c) => c.call !== "unclear").length ?? 0);
const cell = (group: string, video: string): Cell => test.value!.cells.find((c) => c.group === group && c.video === video)!;

async function load() {
  problem.value = "";
  try {
    base.value = await setup();
    test.value = base.value.test;
  } catch (e) {
    problem.value = (e as Error).message;
  }
}
onMounted(load);

async function start<T>(kind: "check" | "run" | "open", order: object, follow: (job: Job<T>) => void): Promise<T | undefined> {
  if (busy.value) return undefined;
  const mine = ++turn;
  busy.value = kind;
  problem.value = "";
  try {
    return await work<T>({ action: kind, csv: csv.value, ...order }, (job) => { ahead.value = job.ahead; follow(job); }, () => mine === turn);
  } catch (e) {
    if (mine === turn) problem.value = (e as Error).message;
    return undefined;
  } finally {
    if (mine === turn) { busy.value = ""; ahead.value = 0; }
  }
}

// The message stands at the top, the button that caused it may be far below.
watch(problem, async (text) => {
  await nextTick();
  if (text) document.querySelector(".problem")?.scrollIntoView({ block: "nearest" });
});

// On a phone the answer appears below the button, so bring it into view.
async function show(selector: string) {
  await nextTick();
  if (matchMedia("(max-width: 860px)").matches) document.querySelector(selector)?.scrollIntoView({ block: "nearest" });
}

async function check() {
  if (busy.value) return;
  const build = picked.value;
  steps.value = {};
  void show(".checks");
  const done = await start<Checked>("check", { build }, (job) => { steps.value = job.steps; });
  if (!done) return;
  verdicts.value = { ...verdicts.value, [build]: { ...done, steps: steps.value } };
  void show(".verdict");
}

async function run() {
  if (busy.value) return;
  chunks.value = [];
  const done = await start<Ran>("run", { build: runBuild.value, workers: workers.value, kill: kill.value }, (job) => { chunks.value = job.chunks; });
  if (!done) return;
  runs.value = [...runs.value, done].slice(-12);
  void show(".runs tbody tr:last-child");
}

function clear() {
  verdicts.value = {};
  runs.value = [];
  chunks.value = [];
}

async function open() {
  const text = draft.value;
  if (text.length > 1_000_000) {
    problem.value = "The file is over 1 MB. The limit is 8,000 rows.";
    return;
  }
  const done = await start<Test>("open", { csv: text }, () => {});
  if (!done) return;
  test.value = done;
  csv.value = text;
  showFile.value = false;
  clear();
}

async function pickFile(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0];
  if (file) draft.value = await file.text();
}

function toggleFile() {
  showFile.value = !showFile.value;
  if (showFile.value) draft.value = csv.value ?? base.value?.csv ?? "";
}

function reset() {
  turn++;
  busy.value = "";
  ahead.value = 0;
  csv.value = undefined;
  picked.value = "stream";
  runBuild.value = "production";
  workers.value = 3;
  kill.value = true;
  showFile.value = false;
  clear();
  void load();
}
</script>

<template>
  <header>
    <h1>Message test engine gate</h1>
    <p>For engineers who release the analysis behind message tests. Pick a faster build and press <b>Check this build</b>. It is blocked if it could change which video wins.</p>
    <nav>
      <button :aria-expanded="showFile" :disabled="!base || !!busy" @click="toggleFile">Use your own test</button>
      <button class="quiet" @click="reset">Reset sample data</button>
    </nav>
  </header>

  <p v-if="problem" class="problem" role="alert">{{ problem }} <button v-if="!base" @click="load">Try again</button></p>
  <p v-if="!base && !problem" class="loading">Computing the production result...</p>

  <section v-if="showFile">
    <h2>Your own test</h2>
    <p class="hint">
      One row per person: content, weight, before, after. Write "control" for people who saw no video. Scores run from 0 to 100. Each further column becomes
      a set of groups. The sample is filled in, so you can also change it. The limit is 8,000 rows; a check of that many takes 40 to 90 seconds. The rows go to the server for the job and are not kept.
    </p>
    <textarea v-model="draft" spellcheck="false" aria-label="Test rows as CSV"></textarea>
    <div class="row">
      <input type="file" accept=".csv,text/csv" aria-label="CSV file" @change="pickFile" />
      <button class="primary" :disabled="!!busy" @click="open">{{ busy === "open" ? "Reading..." : "Open this test" }}</button>
    </div>
  </section>

  <main v-if="base && test">
    <section class="gate">
      <h2>May this build go to production?</h2>
      <p v-if="csv" class="hint">Checked with your own test: {{ plural(test.videos.length, "video") }}, {{ test.people.toLocaleString("en-US") }} people.</p>
      <div class="columns">
        <div>
          <fieldset :disabled="!!busy">
            <legend>Builds waiting for release</legend>
            <label v-for="b in candidates" :key="b.id" :class="{ on: picked === b.id }">
              <input v-model="picked" type="radio" name="build" :value="b.id" />
              <span><b>{{ b.name }}</b><br />{{ b.change }}</span>
              <em v-if="verdicts[b.id]" :class="verdicts[b.id].ok ? 'pass' : 'fail'">{{ verdicts[b.id].ok ? "may ship" : "blocked" }}</em>
            </label>
          </fieldset>
          <button class="primary" :disabled="!!busy" @click="check">{{ busy === "check" ? (ahead ? `${plural(ahead, "job")} before yours` : "Checking...") : "Check this build" }}</button>
        </div>
        <div aria-live="polite">
          <ol class="checks">
            <li v-for="c in CHECKS" :key="c.key" :class="shownSteps[c.key]?.state">
              <b>{{ c.name }}</b>
              <em v-if="shownSteps[c.key]">{{ { running: "running", pass: "passed", fail: "failed" }[shownSteps[c.key].state] }}</em>
              <p>{{ shownSteps[c.key]?.text || c.why }}</p>
            </li>
          </ol>
          <div v-if="verdict && busy !== 'check'" class="verdict" :class="verdict.ok ? 'pass' : 'fail'">
            <h3>{{ nameOf(picked) }}: {{ verdict.ok ? "may go to production" : "blocked" }}</h3>
            <p>
              {{ consequence(verdict) }}
              {{ base.draws_per_chunk }} draws cost {{ ms(verdict.speed.seconds) }} of processor time, against {{ ms(verdict.speed.production_seconds) }} in production and {{ ms(verdict.speed.reference_seconds) }} in the notebook.
            </p>
            <ul v-if="verdict.flips.length">
              <li v-for="f in verdict.flips.slice(0, 8)" :key="f.group + f.video">{{ f.video }}, {{ f.group }}: from "{{ WORD[f.from] }}" to "{{ WORD[f.to] }}"</li>
              <li v-if="verdict.flips.length > 8">and {{ verdict.flips.length - 8 }} more</li>
            </ul>
          </div>
        </div>
      </div>
    </section>

    <section>
      <h2>What production says about this test</h2>
      <p class="hint">
        {{ test.people.toLocaleString("en-US") }} people, {{ plural(test.videos.length, "video") }} and a control group. Points of support gained or lost against control, on a scale of 100, with a 95% interval.
        "Raises" or "lowers" is a call: the whole interval lies on one side of zero.
        Judged one by one, {{ test.uncorrected }} of {{ test.cells.length }} comparisons would get a call. Judged together, {{ called }} hold.
      </p>
      <p class="hint swipe">Swipe the table sideways for more groups.</p>
      <div class="scroll" tabindex="0" role="region" aria-label="Lift by video and group">
        <table class="lifts">
          <thead><tr><th>Video</th><th v-for="g in test.groups" :key="g">{{ g }}</th></tr></thead>
          <tbody>
            <tr v-for="v in test.videos" :key="v">
              <th>{{ v }}</th>
              <td v-for="g in test.groups" :key="g" :class="cell(g, v).call">
                <b>{{ signed(cell(g, v).lift) }}</b> <small>{{ signed(cell(g, v).low) }} to {{ signed(cell(g, v).high) }}</small>
                <span>{{ WORD[cell(g, v).call] }}</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-for="n in test.notes" :key="n" class="hint">{{ n }}</p>
    </section>

    <section>
      <h2>Run a job yourself</h2>
      <p class="hint">{{ base.draws.toLocaleString("en-US") }} draws in {{ base.chunks }} chunks of {{ base.draws_per_chunk }}. Worker processes take chunks from a queue. A killed worker's chunk is taken again once its 3-second lease runs out.</p>
      <div class="row">
        <label>Build <select v-model="runBuild" :disabled="!!busy"><option v-for="b in base.builds" :key="b.id" :value="b.id">{{ b.name }}</option></select></label>
        <label>Workers <select v-model.number="workers" :disabled="!!busy"><option v-for="n in base.max_workers" :key="n" :value="n">{{ n }}</option></select></label>
        <label class="tick"><input v-model="kill" type="checkbox" :disabled="!!busy" /> Kill a worker mid-job</label>
        <button class="primary" :disabled="!!busy" @click="run">{{ busy === "run" ? (ahead ? `${plural(ahead, "job")} before yours` : "Running...") : "Run job" }}</button>
      </div>
      <template v-if="chunks.length">
        <div class="chunks" role="img" :aria-label="`${chunks.filter((c) => c.state === 'done').length} of ${chunks.length} chunks done`">
          <i v-for="c in chunks" :key="c.number" :class="[c.state, c.worker ? `w${((c.worker - 1) % 5) + 1}` : '', { again: c.tries > 1 }]">{{ c.worker ?? "" }}</i>
        </div>
        <p class="hint">Each box is a chunk with the number of the worker that did it. A thick frame means the chunk was taken twice.</p>
      </template>
      <div v-if="runs.length" class="scroll">
        <table class="runs">
          <thead><tr><th>Build</th><th>Workers</th><th>Killed one</th><th>Draws counted</th><th>Different chunks</th><th>Seconds</th><th>Fingerprint</th><th>Against this build's first run</th></tr></thead>
          <tbody>
            <tr v-for="(r, i) in runs" :key="i">
              <td data-label="Build">{{ nameOf(r.build) }}</td><td data-label="Workers">{{ r.workers }}</td><td data-label="Killed one">{{ r.kill ? "yes" : "no" }}</td>
              <td data-label="Draws counted" :class="{ wrong: r.draws !== base.draws }">{{ r.draws.toLocaleString("en-US") }}</td>
              <td data-label="Different chunks" :class="{ wrong: r.different !== base.chunks }">{{ r.different }}</td>
              <td data-label="Seconds">{{ r.seconds.toFixed(1) }}</td><td data-label="Fingerprint"><code>{{ r.digest }}</code></td>
              <td data-label="Against first run" :class="{ wrong: sameAsFirst(runs, i) === false }">{{ { undefined: "first run", true: "same", false: "differs" }[String(sameAsFirst(runs, i)) as "true"] }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </main>
  <footer>The videos, people and scores are invented. Times are measured on the machine that serves this page.</footer>
</template>
