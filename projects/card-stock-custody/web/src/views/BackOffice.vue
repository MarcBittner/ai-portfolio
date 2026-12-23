<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api, when, type Movement, type Overview } from '../api'

const props = defineProps<{ overview: Overview; serial: string }>()
const emit = defineEmits<{ saved: [] }>()

const serial = ref(props.serial)
const locationId = ref(0)
const rows = ref<Movement[]>([])
const name = ref('')
const kind = ref('ship')
const minStock = ref(5)
const error = ref('')
const message = ref('')

const query = computed(() => {
  const q = new URLSearchParams()
  if (serial.value.trim()) q.set('serial', serial.value.trim())
  if (locationId.value) q.set('locationId', String(locationId.value))
  return q.toString()
})

async function run(work: () => Promise<unknown>, ok = '') {
  error.value = ''
  message.value = ''
  try {
    await work()
    message.value = ok
  } catch (e) {
    error.value = (e as Error).message
  }
}
const search = () => run(async () => (rows.value = await api<Movement[]>(`/movements?${query.value}`)))
const add = () =>
  run(async () => {
    await api('/locations', 'POST', { name: name.value, kind: kind.value, minStock: minStock.value })
    name.value = ''
    emit('saved')
  }, 'Location added.')
const setMin = (id: number, value: string) =>
  run(async () => {
    await api(`/locations/${id}/min-stock`, 'PUT', { minStock: Number(value) })
    emit('saved')
  }, 'Minimum saved.')

onMounted(search)
</script>

<template>
  <p v-if="error" class="alert" role="alert">{{ error }}</p>
  <p v-if="message" class="ok" role="status">{{ message }}</p>

  <section class="panel">
    <h2>Card history</h2>
    <form class="fields" @submit.prevent="search">
      <label>Barcode <input v-model="serial" placeholder="PC-000058" /></label>
      <label>Location
        <select v-model.number="locationId" @change="search">
          <option :value="0">All</option>
          <option v-for="l in overview.locations" :key="l.id" :value="l.id">{{ l.name }}</option>
        </select>
      </label>
      <button type="submit">Search</button>
      <a class="button" :href="`/api/movements.csv?${query}`" download>Export CSV</a>
    </form>
    <p v-if="!rows.length">Nothing recorded for that search.</p>
    <div v-else class="scroll">
      <table data-testid="history">
        <thead><tr><th>When</th><th>Card</th><th>What</th><th>From</th><th>To</th><th>By</th><th>Note</th></tr></thead>
        <tbody>
          <tr v-for="m in rows" :key="m.id">
            <td>{{ when(m.at) }}</td><td>{{ m.serial }}</td><td>{{ m.action }}</td><td>{{ m.fromName }}</td><td>{{ m.toName }}</td><td>{{ m.actor }}</td><td>{{ m.note }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>

  <section class="panel">
    <h2>Ships and offices</h2>
    <div class="scroll">
      <table>
        <thead><tr><th>Name</th><th>Kind</th><th>Minimum stock</th></tr></thead>
        <tbody>
          <tr v-for="l in overview.locations" :key="l.id">
            <td>{{ l.name }}</td><td>{{ l.kind }}</td>
            <td><input type="number" min="0" max="1000" class="small" :aria-label="`Minimum stock for ${l.name}`" :value="l.minStock" @change="setMin(l.id, ($event.target as HTMLInputElement).value)" /></td>
          </tr>
        </tbody>
      </table>
    </div>
    <form class="fields" @submit.prevent="add">
      <label>New name <input v-model="name" maxlength="60" /></label>
      <label>Kind <select v-model="kind"><option value="ship">ship</option><option value="office">office</option></select></label>
      <label>Minimum <input v-model.number="minStock" type="number" min="0" max="1000" class="small" /></label>
      <button type="submit">Add location</button>
    </form>
  </section>
</template>
