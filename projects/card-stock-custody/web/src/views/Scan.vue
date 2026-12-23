<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { api, ApiError, type Action, type Overview, type Problem } from '../api'
import { addScans, cardCount } from '../scan'
import CameraScanner from '../CameraScanner.vue'
import Barcode from '../Barcode.vue'

const props = defineProps<{ overview: Overview; start: { transferId: number; locationId: number } | null }>()
const emit = defineEmits<{ saved: [] }>()

type Mode = 'receive' | 'transfer' | 'destroy'
const modes: [Mode, string][] = [['receive', 'Receive'], ['transfer', 'Transfer'], ['destroy', 'Destroy']]

const mode = ref<Mode>('receive')
const locationId = ref(props.start?.locationId ?? props.overview.locations.find((l) => l.name === 'Head office')?.id ?? props.overview.locations[0].id)
const transferId = ref(props.start?.transferId ?? 0)
const toId = ref(0)
const actor = ref('Demo user')
const witness = ref('')
const reason = ref('')
const entry = ref('')
const cards = ref<string[]>([])
const problems = ref<Problem[]>([])
const error = ref('')
const done = ref('')
const camera = ref(false)
const barcodes = ref<string[]>([])
const busy = ref(false)

const incoming = computed(() => props.overview.transfers.filter((t) => t.toId === locationId.value))
const expected = computed(() => incoming.value.find((t) => t.id === transferId.value))
const action = computed<Action>(() => {
  if (mode.value === 'transfer') return 'Dispatch'
  if (mode.value === 'destroy') return 'Destroy'
  return transferId.value ? 'CheckIn' : 'Receive'
})
const notScanned = computed(() => expected.value?.serials.filter((s) => !cards.value.includes(s)) ?? [])
const saveLabel = computed(() => ({ Receive: 'Save receipt', CheckIn: 'Check in delivery', Dispatch: 'Send transfer', Destroy: 'Destroy cards' })[action.value])
const problemFor = (serial: string) => problems.value.find((p) => p.serial === serial)?.reason

function clear() {
  cards.value = []
  problems.value = []
  barcodes.value = []
  error.value = ''
}
watch(locationId, () => {
  transferId.value = 0
  toId.value = 0
})
watch([mode, locationId, transferId], () => {
  clear()
  done.value = ''
})

async function inspect() {
  if (!cards.value.length) return (problems.value = [])
  try {
    problems.value = await api<Problem[]>('/inspect', 'POST', { action: action.value, locationId: locationId.value, transferId: transferId.value || null, serials: cards.value })
  } catch (e) {
    error.value = (e as Error).message
  }
}

function add(raw: string) {
  done.value = ''
  error.value = ''
  cards.value = addScans(cards.value, raw)
  inspect()
}

function submitEntry() {
  add(entry.value)
  entry.value = ''
}

function remove(serial: string) {
  cards.value = cards.value.filter((s) => s !== serial)
  inspect()
}

const samples = () => api<string[]>(`/samples?action=${action.value}&locationId=${locationId.value}${transferId.value ? `&transferId=${transferId.value}` : ''}`)

async function save() {
  busy.value = true
  error.value = ''
  const body = { serials: cards.value, actor: actor.value, locationId: locationId.value }
  const n = cards.value.length
  try {
    let message: string
    if (action.value === 'Receive') {
      await api('/receive', 'POST', body)
      message = `Received ${cardCount(n)} into stock.`
    } else if (action.value === 'CheckIn') {
      const r = await api<{ arrived: number; missing: string[] }>(`/transfers/${transferId.value}/check-in`, 'POST', body)
      message = r.missing.length
        ? `Checked in ${cardCount(r.arrived)}. ${r.missing.length} recorded as missing: ${r.missing.join(', ')}.`
        : `Checked in the whole delivery: ${cardCount(r.arrived)}.`
    } else if (action.value === 'Dispatch') {
      if (!toId.value) throw new ApiError('Pick a destination.')
      const r = await api<{ transferId: number }>('/transfers', 'POST', { ...body, fromId: locationId.value, toId: toId.value })
      message = `Transfer ${r.transferId} is on its way with ${cardCount(n)}.`
    } else {
      await api('/destroy', 'POST', { ...body, witness: witness.value, reason: reason.value })
      message = `Destroyed ${cardCount(n)}. Witness: ${witness.value}.`
    }
    transferId.value = 0
    emit('saved')
    // Wait for the watchers above, which clear the screen when the transfer resets.
    await new Promise((r) => setTimeout(r))
    clear()
    done.value = message
  } catch (e) {
    error.value = (e as Error).message
    if (e instanceof ApiError && e.problems.length) problems.value = e.problems
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section class="panel">
    <div class="tabs" role="group" aria-label="Action">
      <button v-for="[m, label] in modes" :key="m" type="button" :aria-pressed="mode === m" @click="mode = m">{{ label }}</button>
    </div>

    <div class="fields">
      <label>I am at
        <select v-model.number="locationId">
          <option v-for="l in overview.locations" :key="l.id" :value="l.id">{{ l.name }} ({{ l.onHand }})</option>
        </select>
      </label>
      <label v-if="mode === 'receive'">Delivery
        <select v-model.number="transferId">
          <option :value="0">New stock from the card issuer</option>
          <option v-for="t in incoming" :key="t.id" :value="t.id">Transfer {{ t.id }} from {{ t.fromName }} ({{ cardCount(t.cards) }})</option>
        </select>
      </label>
      <label v-if="mode === 'transfer'">Send to
        <select v-model.number="toId">
          <option :value="0">Choose a ship or office</option>
          <option v-for="l in overview.locations.filter((x) => x.id !== locationId)" :key="l.id" :value="l.id">{{ l.name }}</option>
        </select>
      </label>
      <label>Your name <input v-model="actor" maxlength="60" /></label>
      <template v-if="mode === 'destroy'">
        <label>Witness <input v-model="witness" maxlength="60" placeholder="second person" /></label>
        <label>Reason <input v-model="reason" maxlength="200" placeholder="damaged, expired..." /></label>
      </template>
    </div>

    <form class="scanbar" @submit.prevent="submitEntry">
      <input v-model="entry" aria-label="Card barcode" placeholder="Card barcode, e.g. PC-000070" autocomplete="off" autocapitalize="characters" />
      <button type="submit">Add</button>
      <button type="button" @click="camera = true">Use camera</button>
    </form>
    <div class="helpers">
      <button type="button" class="link" @click="samples().then((s) => add(s.join(' ')))">Add sample cards</button>
      <button type="button" class="link" @click="samples().then((s) => (barcodes = s.slice(0, 3)))">Show barcodes to scan</button>
    </div>
    <CameraScanner v-if="camera" @scan="add" @close="camera = false" />
    <div v-if="barcodes.length" class="barcodes">
      <p>Open this page on a phone, press Use camera and point it at these.</p>
      <Barcode v-for="b in barcodes" :key="b" :value="b" />
    </div>

    <p v-if="expected" class="note">Expecting {{ cardCount(expected.cards) }}. {{ cards.length - problems.length }} scanned, {{ notScanned.length }} still to scan.</p>
    <ul class="scanned">
      <li v-for="s in cards" :key="s" :class="{ refused: problemFor(s) }">
        <span><b>{{ s }}</b> <em v-if="problemFor(s)">{{ problemFor(s) }}</em></span>
        <button type="button" :aria-label="`Remove ${s}`" @click="remove(s)">Remove</button>
      </li>
    </ul>

    <p v-if="error" class="alert" role="alert">{{ error }}</p>
    <p v-if="done" class="ok" role="status">{{ done }}</p>
    <button type="button" class="primary" :disabled="!cards.length || busy" @click="save">{{ saveLabel }} ({{ cards.length }})</button>
    <p v-if="expected && cards.length && notScanned.length" class="note">Checking in now records {{ cardCount(notScanned.length) }} not scanned as missing.</p>
  </section>
</template>
