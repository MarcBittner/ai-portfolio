<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { api, when, type Movement, type Overview } from '../api'

defineProps<{ overview: Overview }>()
const emit = defineEmits<{ checkIn: [transferId: number, locationId: number]; history: [serial: string] }>()
const recent = ref<Movement[]>([])

onMounted(async () => {
  recent.value = (await api<Movement[]>('/movements')).slice(0, 8)
})
</script>

<template>
  <section class="kpis">
    <div class="kpi"><b data-testid="on-hand">{{ overview.totals.onHand }}</b><span>cards in stock</span></div>
    <div class="kpi"><b data-testid="in-transit">{{ overview.totals.inTransit }}</b><span>in transit</span></div>
    <div class="kpi" :class="{ bad: overview.totals.missing }"><b data-testid="missing">{{ overview.totals.missing }}</b><span>unaccounted for</span></div>
    <div class="kpi"><b data-testid="destroyed">{{ overview.totals.destroyed30 }}</b><span>destroyed, 30 days</span></div>
  </section>

  <section v-if="overview.missing.length" class="panel warn">
    <h2>Unaccounted for</h2>
    <p v-for="m in overview.missing" :key="m.id">
      <button class="link" type="button" @click="emit('history', m.serial)">{{ m.serial }}</button>
      was not in the delivery from {{ m.fromName }} to {{ m.toName }}. Reported by {{ m.actor }}, {{ when(m.at) }}.
    </p>
  </section>

  <section class="panel">
    <h2>Stock by ship and office</h2>
    <div class="scroll">
      <table>
        <thead><tr><th>Location</th><th>In stock</th><th>On the way</th><th>Minimum</th><th></th></tr></thead>
        <tbody>
          <tr v-for="l in overview.locations" :key="l.id">
            <td>{{ l.name }} <small>{{ l.kind }}</small></td>
            <td>{{ l.onHand }}</td>
            <td>{{ l.incoming || '' }}</td>
            <td>{{ l.minStock }}</td>
            <td><span v-if="l.onHand < l.minStock" class="tag">Below minimum</span></td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>

  <section class="panel">
    <h2>Waiting to be checked in</h2>
    <p v-if="!overview.transfers.length">No transfers in transit.</p>
    <div v-for="t in overview.transfers" :key="t.id" class="row">
      <span>Transfer {{ t.id }}: <b>{{ t.cards }}</b> {{ t.cards === 1 ? 'card' : 'cards' }}, {{ t.fromName }} to {{ t.toName }}, sent {{ when(t.dispatchedAt) }}</span>
      <button type="button" @click="emit('checkIn', t.id, t.toId)">Check in</button>
    </div>
  </section>

  <section class="panel">
    <h2>Latest movements</h2>
    <div class="scroll">
      <table>
        <thead><tr><th>Card</th><th>What</th><th>From</th><th>To</th><th>By</th><th>When</th></tr></thead>
        <tbody>
          <tr v-for="m in recent" :key="m.id">
            <td><button class="link" type="button" @click="emit('history', m.serial)">{{ m.serial }}</button></td>
            <td>{{ m.action }}</td><td>{{ m.fromName }}</td><td>{{ m.toName }}</td><td>{{ m.actor }}</td><td>{{ when(m.at) }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>
