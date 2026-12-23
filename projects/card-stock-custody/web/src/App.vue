<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { api, type Overview } from './api'
import Dashboard from './views/Dashboard.vue'
import Scan from './views/Scan.vue'
import BackOffice from './views/BackOffice.vue'

type View = 'dashboard' | 'scan' | 'office'
const views: [View, string][] = [['dashboard', 'Dashboard'], ['scan', 'Scan cards'], ['office', 'Back office']]
const view = ref<View>('dashboard')
const overview = ref<Overview | null>(null)
const start = ref<{ transferId: number; locationId: number } | null>(null)
const serial = ref('')
const error = ref('')
const generation = ref(0)
const resetting = ref(false)

async function load() {
  try {
    overview.value = await api<Overview>('/overview')
    error.value = ''
  } catch (e) {
    error.value = (e as Error).message
  }
}

function open(v: View) {
  start.value = null
  serial.value = ''
  view.value = v
  load()
}

function checkIn(transferId: number, locationId: number) {
  start.value = { transferId, locationId }
  view.value = 'scan'
}

function history(s: string) {
  serial.value = s
  view.value = 'office'
}

async function reset() {
  resetting.value = true
  try {
    await api('/reset', 'POST')
    generation.value++
    open('dashboard')
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    resetting.value = false
  }
}

onMounted(load)
</script>

<template>
  <header>
    <div>
      <h1>Prepaid card stock, ships and offices</h1>
      <p>Every blank crew card accounted for: received, transferred, destroyed. No card numbers are stored.</p>
    </div>
    <button type="button" :disabled="resetting" @click="reset">Reset sample data</button>
  </header>
  <nav>
    <button v-for="[v, label] in views" :key="v" type="button" :aria-current="view === v ? 'page' : undefined" @click="open(v)">{{ label }}</button>
  </nav>
  <main>
    <p v-if="error" class="alert" role="alert">{{ error }} <button type="button" @click="load">Try again</button></p>
    <p v-if="resetting || (!overview && !error)">Loading...</p>
    <template v-if="overview && !resetting">
      <Dashboard v-if="view === 'dashboard'" :key="generation" :overview="overview" @check-in="checkIn" @history="history" />
      <Scan v-else-if="view === 'scan'" :overview="overview" :start="start" @saved="load" />
      <BackOffice v-else :overview="overview" :serial="serial" @saved="load" />
    </template>
  </main>
</template>
