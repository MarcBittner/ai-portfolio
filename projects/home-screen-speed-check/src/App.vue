<script setup>
import { computed, nextTick, onMounted, provide, reactive, ref, shallowRef, watch } from 'vue'
import TitleRow from './components/TitleRow.vue'
import { judge, note } from './lib/budget.js'
import { move } from './lib/window.js'

const PAGE = 4
const options = reactive({ continueWatching: false, sharp: false, window: false, lazy: false, paged: false, fit: false })
const REQUESTS = [
  ['continueWatching', 'Add a "Continue watching" row'],
  ['sharp', 'Use sharper artwork for new TVs'],
]
const FIXES = [
  ['window', 'Draw only tiles near the screen'],
  ['lazy', 'Load artwork when it comes on screen'],
  ['paged', 'Fetch rows as the viewer moves down'],
  ['fit', 'Send artwork sized to the tile'],
]

const rows = shallowRef([])
const total = ref(0)
const run = ref(0)
const focus = ref({ row: 0, col: 0 })
const measured = ref(null)
const readyMs = ref(0)
const keyMs = ref(null)
const error = ref('')
const screen = ref(null)
const playing = ref(null)
let observer
let pending = new Map()
let dataBytes = 0
let loading = false
let settleTimer

provide('watchTile', (el, show) => {
  pending.set(el, show)
  observer.observe(el)
  return () => {
    pending.delete(el)
    observer.unobserve(el)
  }
})

function newObserver() {
  observer?.disconnect()
  pending = new Map()
  observer = new IntersectionObserver(
    (entries) => {
      for (const e of entries) {
        if (!e.isIntersecting) continue
        pending.get(e.target)?.()
        pending.delete(e.target)
        observer.unobserve(e.target)
      }
      settle()
    },
    { root: screen.value },
  )
}

const art = computed(() => {
  const query = `run=${run.value}${options.fit ? '&fit=1' : ''}${options.sharp ? '&sharp=1' : ''}`
  return (id) => `/api/art/${id}.svg?${query}`
})

async function fetchRows(offset) {
  const query = new URLSearchParams({ offset, limit: options.paged ? PAGE : 0, continue: options.continueWatching ? 1 : 0 })
  const res = await fetch(`/api/rows?${query}`)
  if (!res.ok) throw new Error(`catalog answered ${res.status}`)
  const text = await res.text()
  return { ...JSON.parse(text), bytes: new TextEncoder().encode(text).length }
}

async function load() {
  const mine = ++run.value
  measured.value = null
  rows.value = []
  dataBytes = 0
  keyMs.value = null
  error.value = ''
  playing.value = null
  focus.value = { row: 0, col: 0 }
  newObserver()
  screen.value.scrollTop = 0
  performance.clearResourceTimings()
  const started = performance.now()
  try {
    const data = await fetchRows(0)
    if (mine !== run.value) return
    dataBytes += data.bytes
    total.value = data.total
    rows.value = data.rows
    await nextTick()
    readyMs.value = Math.round(performance.now() - started)
    settle()
  } catch (e) {
    error.value = `Could not load the catalog: ${e.message}. Press "Measure again".`
  }
}

async function more() {
  const el = screen.value
  if (!options.paged || loading || rows.value.length >= total.value) return
  if (el.scrollTop + el.clientHeight < el.scrollHeight - 200) return
  loading = true
  const mine = run.value
  try {
    const data = await fetchRows(rows.value.length)
    if (mine === run.value) {
      dataBytes += data.bytes
      rows.value = [...rows.value, ...data.rows]
    }
  } finally {
    loading = false
  }
}

function settle() {
  // The budgets are for opening the screen, so later browsing does not move them.
  if (measured.value) return
  clearTimeout(settleTimer)
  const mine = run.value
  settleTimer = setTimeout(() => {
    if (mine !== run.value || !rows.value.length) return
    if ([...screen.value.querySelectorAll('img')].some((i) => !i.complete)) return settle()
    const bytes = performance
      .getEntriesByType('resource')
      .filter((e) => e.name.includes('/api/art/') && e.name.includes(`run=${mine}`))
      .reduce((sum, e) => sum + e.decodedBodySize, 0)
    measured.value = {
      tiles: screen.value.querySelectorAll('.card').length,
      artKb: Math.round(bytes / 1024),
      dataKb: Math.round(dataBytes / 1024),
    }
  }, 500)
}

async function onKey(event) {
  if (event.key === 'Enter') {
    event.preventDefault()
    pick(focus.value)
    return
  }
  if (!event.key.startsWith('Arrow') || !rows.value.length) return
  event.preventDefault()
  const started = performance.now()
  focus.value = move(rows.value, focus.value, event.key)
  await nextTick()
  requestAnimationFrame(() => (keyMs.value = Math.round(performance.now() - started)))
  more()
}

function pick(at) {
  focus.value = { ...at }
  playing.value = rows.value[at.row].titles[at.col]
}

const verdict = computed(() => measured.value && judge(measured.value))
const message = computed(() => (measured.value ? note(measured.value, options) : 'Measuring...'))

watch(options, load)
onMounted(() => {
  performance.setResourceTimingBufferSize(2000)
  load()
})
</script>

<template>
  <header>
    <h1>Can this home screen feature ship without slowing viewers down?</h1>
    <p>A streaming app's home screen, with invented titles. Turn on what product asked for, then the fixes, and watch the speed budgets.</p>
  </header>

  <main>
    <div class="controls">
      <fieldset>
        <legend>Asked for by product and design</legend>
        <label v-for="[key, label] in REQUESTS" :key="key"><input v-model="options[key]" type="checkbox" /> {{ label }}</label>
      </fieldset>
      <fieldset>
        <legend>Front-end fixes</legend>
        <label v-for="[key, label] in FIXES" :key="key"><input v-model="options[key]" type="checkbox" /> {{ label }}</label>
      </fieldset>
    </div>

    <section class="report" aria-live="polite">
      <div class="verdict" :class="verdict ? (verdict.ship ? 'ok' : 'bad') : ''">
        {{ verdict ? (verdict.ship ? 'Ready to ship' : 'Hold') : 'Measuring' }}
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Budget for opening the screen</th><th>Now</th><th>Limit</th><th>Result</th></tr></thead>
          <tbody>
            <tr v-for="c in verdict?.checks ?? []" :key="c.id">
              <td>{{ c.label }}</td>
              <td>{{ c.value }}{{ c.unit }}</td>
              <td>{{ c.limit }}{{ c.unit }}</td>
              <td :class="c.ok ? 'ok' : 'bad'">{{ c.ok ? 'Pass' : 'Over' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p class="timing">
        First rows drawn in {{ readyMs }} ms<span v-if="keyMs !== null">, last remote press answered in {{ keyMs }} ms</span>. Timings depend on this device, so they have no limit.
      </p>
      <h2>Note for product and design</h2>
      <p class="note">{{ message }}</p>
      <button type="button" class="again" @click="load">Measure again</button>
    </section>

    <p class="hint">Click a title, then use the arrow keys as a TV remote and Enter to choose.</p>
    <p v-if="playing" class="playing">Selected: <b>{{ playing.name }}</b> ({{ playing.year }}, {{ playing.minutes }} min)</p>
    <p v-if="error" class="bad">{{ error }}</p>
    <div ref="screen" class="screen" @keydown="onKey" @scroll.passive="more">
      <TitleRow
        v-for="(row, i) in rows"
        :key="`${run}-${row.id}`"
        :row="row"
        :index="i"
        :focus="focus"
        :options="options"
        :art="art"
        @pick="pick"
      />
    </div>
  </main>
</template>
