<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { api } from '../api'
import { useSession } from '../stores/session'
import { advice, headline } from '../summary'
import type { Desk, Lead } from '../types'

const session = useSession()
const desk = ref<Desk | null>(null)
const open = ref<Lead | null>(null)
const form = reactive({ last_name: '', organisation: '', state: '', job_function: '' })
const message = ref('')
const error = ref('')
const title = computed(() => headline(desk.value?.sponsorships ?? []))

const load = async () => {
  desk.value = await api<Desk>('desk')
}
onMounted(load)

function choose(ticket: Lead) {
  open.value = ticket
  message.value = error.value = ''
  Object.assign(form, {
    last_name: ticket.last_name,
    organisation: ticket.organisation,
    state: session.options.states.includes(ticket.state) ? ticket.state : '',
    job_function: session.options.job_functions.includes(ticket.job_function) ? ticket.job_function : '',
  })
}

async function fix() {
  const ticket = open.value!
  message.value = error.value = ''
  try {
    const lead = await api<Lead>(`leads/${ticket.id}/fix`, 'POST', form)
    await load()
    if (lead.status === 'synced') {
      message.value = `${lead.first_name} ${lead.last_name} is in Salesforce as ${lead.salesforce_id}. Ticket closed.`
      open.value = null
    } else {
      open.value = { ...lead, sponsor: ticket.sponsor }
      error.value = `Salesforce refused it again: ${lead.error_message}`
    }
  } catch (e) {
    error.value = (e as Error).message
  }
}

async function reset() {
  error.value = ''
  try {
    await api('reset', 'POST')
    open.value = null
    message.value = 'Sample data restored.'
    await session.load()
    await load()
  } catch (e) {
    error.value = (e as Error).message
  }
}
</script>

<template>
  <template v-if="desk">
    <h1>{{ title }}</h1>
    <p class="lede">Sponsors pay per government or education reader who downloads their paper. A lead counts only once Salesforce accepts it.</p>

    <div class="scroll">
      <table class="campaigns">
        <thead>
          <tr><th>Sponsorship</th><th>Delivered to Salesforce</th><th>Stuck</th><th>Days left</th><th>Where it stands</th></tr>
        </thead>
        <tbody>
          <tr v-for="s in desk.sponsorships" :key="s.id">
            <td><strong>{{ s.sponsor }}</strong><br /><small>{{ s.title }}</small></td>
            <td>
              <strong>{{ s.delivered }}</strong> of {{ s.lead_goal }} <small>({{ s.expected }} due by today)</small>
              <div class="bar"><span :style="{ width: Math.min(100, (s.delivered / s.lead_goal) * 100) + '%' }" /></div>
            </td>
            <td :class="{ warn: s.stuck }">{{ s.stuck }}</td>
            <td>{{ s.days_left }}</td>
            <td><span class="tag" :class="s.state.startsWith('behind') ? 'bad' : 'good'">{{ s.state }}</span><br /><small>{{ advice(s) }}</small></td>
          </tr>
        </tbody>
      </table>
    </div>

    <p v-if="message" class="success">{{ message }}</p>
    <div class="columns">
      <section>
        <h2>Open sync tickets ({{ desk.tickets.length }})</h2>
        <p v-if="!desk.tickets.length">No open tickets.</p>
        <button v-for="t in desk.tickets" :key="t.id" class="ticket" :class="{ current: open?.id === t.id }" @click="choose(t)">
          <span><strong>{{ t.first_name }} {{ t.last_name || '(no last name)' }}</strong> · {{ t.sponsor }}</span>
          <code>{{ t.error_code }}</code>
        </button>
      </section>
      <section v-if="open" class="panel">
        <h2>Ticket {{ open.id }}: {{ open.email }}</h2>
        <p>Salesforce said: <code>{{ open.error_code }}</code> {{ open.error_message }}</p>
        <form @submit.prevent="fix">
          <label :class="{ flagged: open.error_field === 'LastName' }">Last name <input v-model="form.last_name" maxlength="80" /></label>
          <label :class="{ flagged: open.error_field === 'Company' }">Organisation <input v-model="form.organisation" maxlength="120" :placeholder="open.organisation || 'blank on the record'" /></label>
          <label :class="{ flagged: open.error_field === 'State__c' }">State (record has “{{ open.state }}”)
            <select v-model="form.state"><option value="" disabled>Choose</option><option v-for="s in session.options.states" :key="s">{{ s }}</option></select>
          </label>
          <label :class="{ flagged: open.error_field === 'Job_Function__c' }">Job function (record has “{{ open.job_function }}”)
            <select v-model="form.job_function"><option value="" disabled>Choose</option><option v-for="j in session.options.job_functions" :key="j">{{ j }}</option></select>
          </label>
          <button :disabled="!session.staff">Save and retry sync</button>
          <small v-if="!session.staff">Sign in as ad ops (top right) to change records.</small>
        </form>
        <p v-if="error" class="error">{{ error }}</p>
      </section>
      <section v-else>
        <h2>Latest in Salesforce</h2>
        <ul>
          <li v-for="l in desk.synced" :key="l.id">{{ l.first_name }} {{ l.last_name }}, {{ l.organisation }} <code>{{ l.salesforce_id }}</code></li>
        </ul>
      </section>
    </div>
    <p v-if="session.staff"><button class="quiet" @click="reset">Reset sample data</button></p>
    <p v-if="error && !open" class="error">{{ error }}</p>
  </template>
  <p v-else>Loading…</p>
</template>
