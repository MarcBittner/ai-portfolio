<script setup lang="ts">
import { computed, onMounted, reactive, ref, shallowRef, watch } from "vue";
import type { PGlite } from "@electric-sql/pglite";
import { CASES, MEMBERS, MEMORIES, type EvalCase, type Kind, type Memory } from "./data";
import { addMemory, listMemories, openDb, setFlag } from "./db";
import { costPerThousand, decide, run, TOKEN_ALLOWANCE, type Run, type Verdict } from "./evaluate";
import { CANDIDATE, LIVE, retrieve, type Retrieval } from "./retrieval";

type Tab = "ask" | "test" | "memories";
const tab = ref<Tab>("ask");
const db = shallowRef<PGlite>();
const failed = ref("");
const member = ref("ava");
const message = ref("I'm so tired lately, how do I get more rest?");
const next = reactive({ ...CANDIDATE });
const cases = ref<EvalCase[]>([...CASES]);
const answer = shallowRef<{ live: Retrieval; next: Retrieval; member: string; message: string }>();
const result = shallowRef<{ live: Run; next: Run; verdict: Verdict }>();
const memories = shallowRef<Memory[]>([]);
const needed = ref<string[]>([]);
const saved = ref("");
const price = ref(3);
const draft = reactive({ text: "", kind: "event" as Kind });
const draftError = ref("");
const tour = ref(0);

const nameOf = (id: string) => MEMBERS.find((x) => x.id === id)?.name ?? id;
const ago = (days: number) => (days === 0 ? "today" : days === 1 ? "1 day ago" : `${days} days ago`);
const sides = computed(() => (answer.value ? [{ name: "Live", r: answer.value.live }, { name: "New", r: answer.value.next }] : []));
const cost = (tokens: number) => `$${costPerThousand(tokens, Math.max(0, Number(price.value) || 0)).toFixed(2)}`;

onMounted(async () => {
  try {
    const opened = await openDb(MEMORIES);
    db.value = opened;
    await refresh();
  } catch (e) {
    failed.value = `PostgreSQL could not start in this browser: ${e instanceof Error ? e.message : String(e)}`;
  }
});

async function refresh() {
  if (db.value) memories.value = await listMemories(db.value, member.value);
}

async function lookUp(who: string, text: string) {
  if (!db.value) return;
  const live = await retrieve(db.value, who, text, LIVE);
  answer.value = { live, next: await retrieve(db.value, who, text, next), member: who, message: text };
}

async function ask() {
  if (!message.value.trim()) return;
  needed.value = [];
  saved.value = "";
  await lookUp(member.value, message.value.trim());
}

async function compare() {
  if (!db.value) return;
  const live = await run(db.value, cases.value, LIVE);
  const fresh = await run(db.value, cases.value, next);
  result.value = { live, next: fresh, verdict: decide(live, fresh) };
}

async function rerun() {
  if (answer.value) await lookUp(answer.value.member, answer.value.message);
  if (result.value) await compare();
}

async function saveCase() {
  if (!answer.value || !needed.value.length) return;
  const { member: who, message: text } = answer.value;
  cases.value = [...cases.value, { id: `own${cases.value.length + 1}`, member: who, message: text, needed: [...needed.value] }];
  needed.value = [];
  saved.value = `Saved. The test now has ${cases.value.length} questions.`;
  if (result.value) await compare();
}

async function toggle(m: Memory, flag: "outdated" | "blocked") {
  if (!db.value) return;
  await setFlag(db.value, m.id, flag, !m[flag]);
  await refresh();
  await rerun();
}

async function add() {
  const text = draft.text.trim();
  draftError.value = !text ? "Memory text: write something first." : "";
  if (!db.value || draftError.value) return;
  await addMemory(db.value, {
    id: `new${Date.now()}`, member: member.value, kind: draft.kind, text, topics: "", age: 0, outdated: false, blocked: false,
  });
  draft.text = "";
  await refresh();
  await rerun();
}

async function open(c: EvalCase) {
  member.value = c.member;
  message.value = c.message;
  tab.value = "ask";
  await ask();
}

watch(member, () => void refresh());
watch(next, () => void rerun());

const TOUR: { tab: Tab; text: string; go?: () => Promise<void> }[] = [
  { tab: "ask", text: "A member writes to the coach. Press Next to see which past memories each version would hand the model.",
    go: () => { member.value = "ava"; message.value = "I'm so tired lately, how do I get more rest?"; return ask(); } },
  { tab: "ask", text: "“Every memory” says why each one went in or stayed out. The live version still sends an old note about five hours of sleep.",
    go: () => compare() },
  { tab: "test", text: "One question proves little, so both versions answer the whole test set. The new one finds more, but sends things members asked not to hear. Press Next to filter those out.",
    go: () => { next.skipBlocked = true; return compare(); } },
  { tab: "test", text: "The decision changed. Length and price of the memory block stand beside what was found, so a gain cannot hide a cost." },
  { tab: "memories", text: "Members correct the coach: mark a memory outdated, stop it being raised, or add one. On Ask, tick what should have been found to add your own test question." },
];

async function step(n: number) {
  if (n === tour.value + 1) await TOUR[tour.value - 1]?.go?.();
  tour.value = n > TOUR.length ? 0 : n;
  if (tour.value) tab.value = TOUR[tour.value - 1].tab;
  window.scrollTo({ top: 0 });
}
</script>

<template>
  <header>
    <h1>Coach Memory Bench</h1>
    <p>Test what an AI coach remembers before a change to its memory search reaches members. All members and memories are invented.</p>
    <button class="ghost" :disabled="!db" @click="tour = 0; step(1)">Guided tour</button>
  </header>

  <aside v-if="tour" class="tour" aria-live="polite">
    <p><b>{{ tour }} of {{ TOUR.length }}.</b> {{ TOUR[tour - 1].text }}</p>
    <div class="row">
      <button @click="step(tour + 1)">{{ tour === TOUR.length ? "Finish" : "Next" }}</button>
      <button class="ghost" @click="tour = 0">Close tour</button>
    </div>
  </aside>

  <nav aria-label="Views">
    <button :aria-pressed="tab === 'ask'" @click="tab = 'ask'">Ask</button>
    <button :aria-pressed="tab === 'test'" @click="tab = 'test'">Test</button>
    <button :aria-pressed="tab === 'memories'" @click="tab = 'memories'">Memories</button>
  </nav>

  <p v-if="failed" class="bad" role="alert">{{ failed }}</p>
  <p v-else-if="!db" role="status">Starting PostgreSQL in your browser… the first visit downloads a few megabytes.</p>

  <main v-else>
    <details v-if="tab !== 'memories'" class="card">
      <summary>New version settings</summary>
      <label>Method
        <select v-model="next.method"><option value="search">Full-text search</option><option value="recent">Newest first (as live)</option></select>
      </label>
      <label>Memories per reply: {{ next.limit }} <input v-model.number="next.limit" type="range" min="1" max="8" /></label>
      <label>Weight of recent memories: {{ next.recency }} <input v-model.number="next.recency" type="range" min="0" max="1" step="0.1" /></label>
      <label class="check"><input v-model="next.skipOutdated" type="checkbox" /> Leave out outdated memories</label>
      <label class="check"><input v-model="next.skipBlocked" type="checkbox" /> Leave out what the member asked not to raise</label>
      <p class="note">The live version sends the {{ LIVE.limit }} newest memories and filters nothing.</p>
    </details>

    <section v-if="tab === 'ask'">
      <form class="card" @submit.prevent="ask">
        <label>Member
          <select v-model="member"><option v-for="p in MEMBERS" :key="p.id" :value="p.id">{{ p.name }}, {{ p.about }}</option></select>
        </label>
        <label>What the member says today <textarea v-model="message" rows="3" maxlength="500"></textarea></label>
        <button :disabled="!message.trim()">Find memories</button>
      </form>

      <p v-if="!answer" class="note">No question asked yet.</p>
      <template v-else>
        <h2>What goes to the model for {{ nameOf(answer.member) }}</h2>
        <div class="pair">
          <div v-for="side in sides" :key="side.name" class="card">
            <h3>{{ side.name }} <small>about {{ side.r.tokens }} tokens · {{ side.r.ms.toFixed(1) }} ms</small></h3>
            <p v-if="!side.r.used.length" class="note">No memory is sent.</p>
            <ul>
              <li v-for="x in side.r.used" :key="x.id" :class="{ bad: x.outdated || x.blocked }">
                {{ x.text }}
                <small>{{ x.kind }}, {{ ago(x.age) }}<template v-if="x.outdated">, outdated</template><template v-if="x.blocked">, asked not to raise</template></small>
              </li>
            </ul>
          </div>
        </div>

        <details class="card" :open="tour === 2">
          <summary>Every memory, new version: in or out, and why</summary>
          <ul class="list">
            <li v-for="x in answer.next.rows" :key="x.id">
              <label class="check">
                <input v-model="needed" type="checkbox" :value="x.id" />
                <span>{{ x.text }} <small>{{ x.why }} · score {{ x.score.toFixed(2) }}</small></span>
              </label>
            </li>
          </ul>
          <p class="note">Tick the memories a good reply needs, then save the question to the test set.</p>
          <button :disabled="!needed.length" @click="saveCase">Save as test question</button>
          <p v-if="saved" role="status">{{ saved }}</p>
        </details>
        <details class="card"><summary>The SQL that ran</summary><pre>{{ answer.next.sql }}</pre></details>
      </template>
    </section>

    <section v-else-if="tab === 'test'">
      <div class="card">
        <p>{{ cases.length }} test questions, each with the memories a good reply needs.</p>
        <label>Assumed model price, dollars per million input tokens <input v-model.number="price" type="number" min="0" step="0.5" /></label>
        <button @click="compare">Run the test questions</button>
      </div>

      <template v-if="result">
        <div class="card verdict" :class="result.verdict.ship ? 'good' : 'bad'" role="status">
          <h2>{{ result.verdict.title }}</h2>
          <ul><li v-for="r in result.verdict.reasons" :key="r">{{ r }}</li></ul>
        </div>
        <table class="card">
          <thead><tr><th>Measure</th><th>Live</th><th>New</th></tr></thead>
          <tbody>
            <tr><td>Needed memories found</td><td>{{ Math.round(result.live.recall * 100) }}%</td><td>{{ Math.round(result.next.recall * 100) }}%</td></tr>
            <tr><td>Questions sending a memory they should not</td><td>{{ result.live.harmful }}</td><td>{{ result.next.harmful }}</td></tr>
            <tr><td>Memory block, tokens (estimate)</td><td>{{ Math.round(result.live.tokens) }}</td><td>{{ Math.round(result.next.tokens) }}</td></tr>
            <tr><td>Memory cost per 1,000 replies</td><td>{{ cost(result.live.tokens) }}</td><td>{{ cost(result.next.tokens) }}</td></tr>
            <tr><td>Median query time here</td><td>{{ result.live.ms.toFixed(1) }} ms</td><td>{{ result.next.ms.toFixed(1) }} ms</td></tr>
          </tbody>
        </table>
        <p class="note">To ship: nothing outdated or blocked is sent, no needed memory is lost, and the block grows by no more than {{ TOKEN_ALLOWANCE * 100 }}%.</p>
        <h3>By question</h3>
        <details v-for="(c, i) in result.next.cases" :key="c.case.id" class="card">
          <summary>
            <b :class="c.harmful.length || c.missed.length ? 'bad' : 'good'">{{ c.harmful.length ? "Should not send" : c.missed.length ? "Misses" : "Passes" }}</b>
            · {{ nameOf(c.case.member) }}: {{ c.case.message }}
          </summary>
          <p>New version found {{ c.found.length }} of {{ c.case.needed.length }} needed; live found {{ result.live.cases[i]?.found.length }}.</p>
          <p v-if="c.harmful.length">It also sent {{ c.harmful.length }} memory that is outdated or blocked.</p>
          <button class="ghost" @click="open(c.case)">Open on the Ask tab</button>
        </details>
      </template>
      <p v-else class="note">Not run yet.</p>
    </section>

    <section v-else>
      <form class="card" @submit.prevent="add">
        <label>Member
          <select v-model="member"><option v-for="p in MEMBERS" :key="p.id" :value="p.id">{{ p.name }}, {{ p.about }}</option></select>
        </label>
        <label>Kind
          <select v-model="draft.kind"><option>event</option><option>goal</option><option>commitment</option><option>preference</option><option>boundary</option></select>
        </label>
        <label>Memory text <input v-model="draft.text" maxlength="300" :aria-invalid="!!draftError" /></label>
        <p v-if="draftError" class="bad" role="alert">{{ draftError }}</p>
        <button>Add memory</button>
      </form>
      <ul class="list">
        <li v-for="x in memories" :key="x.id" class="card">
          {{ x.text }} <small>{{ x.kind }}, {{ ago(x.age) }}</small>
          <div class="row">
            <button class="ghost" :aria-pressed="x.outdated" @click="toggle(x, 'outdated')">{{ x.outdated ? "Outdated ✓" : "Mark outdated" }}</button>
            <button class="ghost" :aria-pressed="x.blocked" @click="toggle(x, 'blocked')">{{ x.blocked ? "Not raised ✓" : "Do not raise" }}</button>
          </div>
        </li>
      </ul>
    </section>
  </main>

  <footer>PostgreSQL (PGlite) runs inside this page: what you type is not sent anywhere, and a reload brings back the sample data. No language model is called.</footer>
</template>
