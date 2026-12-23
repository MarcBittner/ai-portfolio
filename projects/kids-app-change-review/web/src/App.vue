<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { agentBrief, platforms, verdictLabel, type Change, type Review, type SourceFile } from './model'

const changes = ref<Change[]>([])
const reviews = ref<Record<string, Review>>({})
const selected = ref('')
const openFile = ref(0)
const error = ref('')
const busy = ref(false)
const stale = ref(false)
let loaded: Change[] = []

const change = computed(() => changes.value.find((c) => c.id === selected.value))
const review = computed(() => reviews.value[selected.value])
const file = computed<SourceFile | undefined>(() => change.value?.files[openFile.value])
const ready = computed(() => Object.values(reviews.value).filter((r) => r.verdict !== 'blocked').length)
const brief = computed(() => agentBrief(Object.values(reviews.value)))
const canFix = computed(() => !!change.value && (change.value.files.some((f) => f.fixed && f.fixed !== f.content) || change.value.fixAdds.some((a) => !change.value!.files.some((f) => f.path === a.path))))

async function json<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init)
  if (!res.ok) throw new Error(`The server answered ${res.status}.`)
  return res.json() as Promise<T>
}

async function run(c: Change) {
  busy.value = true
  error.value = ''
  try {
    const files = c.files.map(({ path, content }) => ({ path, content }))
    reviews.value[c.id] = await json<Review>('/api/review', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ author: c.author, specLink: c.specLink, reviewer: c.reviewer, files }),
    })
    stale.value = false
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    busy.value = false
  }
}

function pick(id: string) {
  selected.value = id
  openFile.value = 0
  stale.value = false
}

async function fix(c: Change) {
  for (const f of c.files) if (f.fixed) f.content = f.fixed
  for (const a of c.fixAdds) if (!c.files.some((f) => f.path === a.path)) c.files.push({ ...a })
  await run(c)
}

async function reset() {
  changes.value = structuredClone(loaded)
  reviews.value = {}
  pick(changes.value[0].id)
  for (const c of changes.value) await run(c)
}

const name = (path: string) => path.split('/').pop()

onMounted(async () => {
  try {
    loaded = await json<Change[]>('/api/changes')
    await reset()
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  }
})
</script>

<template>
  <header>
    <div>
      <h1>Kids app change review</h1>
      <p>Which of this week's changes are safe to ship to children, parents, coaches and schools? Invented data.</p>
    </div>
    <p class="score"><strong>{{ ready }} of {{ changes.length }}</strong> ready to ship</p>
    <button type="button" :disabled="busy" @click="reset">Reset queue</button>
  </header>
  <p v-if="error" class="error" role="alert">{{ error }}</p>

  <main>
    <nav aria-label="Change queue">
      <button v-for="c in changes" :key="c.id" type="button" class="item" :class="{ on: c.id === selected }" @click="pick(c.id)">
        <span class="title">{{ c.id }} {{ c.title }}</span>
        <span class="meta">Written by {{ c.author === 'agent' ? 'an AI agent' : 'an engineer' }} · {{ platforms(c.files).join(', ') }}</span>
        <span v-if="reviews[c.id]" class="chip" :class="reviews[c.id].verdict">{{ verdictLabel[reviews[c.id].verdict] }}</span>
      </button>
    </nav>

    <section v-if="change" class="detail">
      <h2>{{ change.id }} {{ change.title }}</h2>
      <p>{{ change.asked }}</p>
      <div class="controls">
        <label>Engineer who reviewed it
          <select v-model="change.reviewer" @change="run(change)">
            <option value="">Nobody yet</option>
            <option>Backend lead</option>
            <option>Web lead</option>
            <option>Mobile lead</option>
          </select>
        </label>
        <button type="button" class="primary" :disabled="busy" @click="run(change)">Run checks</button>
        <button type="button" :disabled="busy || !canFix" @click="fix(change)">Apply suggested fix</button>
      </div>

      <div v-if="review" class="result">
        <p class="verdict" :class="review.verdict" role="status">{{ verdictLabel[review.verdict] }}
          <small v-if="stale">Code edited. Press Run checks.</small></p>
        <ul class="findings">
          <li v-for="(f, i) in review.findings" :key="i" :class="f.severity">
            <strong>{{ f.title }}</strong>
            <span>{{ f.why }}</span>
            <small>{{ f.area }} · {{ f.severity === 'blocker' ? 'stops the release' : 'warning' }}<template v-if="f.file"> · {{ name(f.file) }} line {{ f.line }}</template></small>
          </li>
        </ul>
        <ul class="checks" aria-label="All checks">
          <li v-for="c in review.checks" :key="c.name" :class="c.passed ? 'pass' : 'fail'">{{ c.passed ? '✓' : '✗' }} {{ c.name }}</li>
        </ul>
      </div>

      <div class="tabs" role="tablist">
        <button v-for="(f, i) in change.files" :key="f.path" type="button" role="tab" :aria-selected="i === openFile" :class="{ on: i === openFile }" @click="openFile = i">{{ name(f.path) }}</button>
      </div>
      <p v-if="file" class="path">{{ file.path }}</p>
      <textarea v-if="file" v-model="file.content" aria-label="Changed code" spellcheck="false" wrap="off" :rows="Math.min(24, file.content.split('\n').length + 1)" @input="stale = true" />
    </section>
  </main>

  <section v-if="brief.length" class="brief">
    <h2>Add to the coding agents' instructions</h2>
    <p>Taken from what the checks caught in this queue, so the next change arrives without the fault.</p>
    <div class="scroll">
      <table>
        <thead><tr><th>Instruction</th><th>Changes that needed it</th></tr></thead>
        <tbody><tr v-for="b in brief" :key="b.instruction"><td>{{ b.instruction }}</td><td>{{ b.times }}</td></tr></tbody>
      </table>
    </div>
  </section>
</template>
