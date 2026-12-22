<script setup>
import { onMounted, reactive, ref } from 'vue';

const state = ref(null);
const error = ref('');
const form = reactive({ toil: 0, incidents: 0, signedBy: '', rollback: '', oncall: '' });

async function call(path, body) {
  const res = await fetch(path, body === undefined ? undefined : { method: 'POST', body: JSON.stringify(body) });
  const data = await res.json();
  error.value = res.ok ? '' : data.error;
  if (data.plan) {
    state.value = data;
    form.toil = data.plan.cycle.toil;
    form.incidents = data.plan.cycle.incidents;
    form.rollback = data.release.rollback || form.rollback;
    form.oncall = data.release.oncall || form.oncall;
  }
}

async function reset() {
  Object.assign(form, { signedBy: '', rollback: '', oncall: '' });
  await call('/api/reset', {});
}

const evidence = (extra = {}) => ({ rollback: form.rollback, oncall: form.oncall, ...extra });
const firstCut = () => state.value.plan.items.findIndex((i) => !i.committed);
onMounted(() => call('/api/state'));
</script>

<template>
  <header>
    <div>
      <h1>Cloud Services: December cut line and release desk</h1>
      <p>SSL, email, edge delivery and CDN / WAF. One team of five. All data is invented.</p>
    </div>
    <button class="quiet" @click="reset">Reset sample data</button>
  </header>

  <p v-if="error" class="error" role="alert">{{ error }}</p>
  <p v-if="!state">Loading…</p>

  <main v-else>
    <section class="numbers" aria-label="Delivery numbers, last 90 days">
      <div v-for="n in state.delivery.numbers" :key="n.name">
        <span>{{ n.name }}</span>
        <strong>{{ n.value }}</strong>
        <em :class="n.band.toLowerCase()">DORA {{ n.band }}</em>
      </div>
    </section>

    <section>
      <h2>1. What we ship this month</h2>
      <p class="summary">
        <strong>{{ state.plan.used }} of {{ state.plan.capacity }}</strong> engineering days committed.
        {{ state.plan.other_share }}% of the team's days go to work that is not on this list.
      </p>
      <form class="row" @submit.prevent="call('/api/cycle', { toil: form.toil, incidents: form.incidents })">
        <label>Toil days <input type="number" min="0" max="100" v-model.number="form.toil"></label>
        <label>Incident action days <input type="number" min="0" max="100" v-model.number="form.incidents"></label>
        <button class="quiet">Recalculate</button>
      </form>
      <table>
        <thead><tr><th>Work, in priority order</th><th>Area</th><th>Days</th><th>Before it can ship</th><th>Priority</th></tr></thead>
        <tbody>
          <template v-for="(item, index) in state.plan.items" :key="item.id">
            <tr v-if="index === firstCut()" class="cutline"><td colspan="5">Cut line. Nothing below ships this month.</td></tr>
            <tr :class="{ cut: !item.committed }">
              <td>{{ item.title }}</td>
              <td>{{ item.area }}</td>
              <td>{{ item.days }}</td>
              <td>
                <div v-if="item.unknown">Unknown: {{ item.unknown }}</div>
                <template v-if="item.needs_team">
                  <span v-if="item.agreed" class="ok">Agreed with {{ item.needs_team }}</span>
                  <button v-else class="warn" @click="call(`/api/items/${item.id}/agree`, {})">Mark agreed: {{ item.needs_team }}</button>
                </template>
              </td>
              <td class="move">
                <button :aria-label="`Move up: ${item.title}`" @click="call(`/api/items/${item.id}/move`, { direction: 'up' })">↑</button>
                <button :aria-label="`Move down: ${item.title}`" @click="call(`/api/items/${item.id}/move`, { direction: 'down' })">↓</button>
              </td>
            </tr>
          </template>
        </tbody>
      </table>

      <h3>Risk and dates, in writing</h3>
      <pre class="statement">{{ state.plan.statement }}</pre>
      <form class="row" @submit.prevent="call('/api/accept', { signed_by: form.signedBy })">
        <label>Accepted by <input v-model="form.signedBy" placeholder="Product counterpart"></label>
        <button>Record acceptance</button>
        <span v-if="state.plan.accepted?.current" class="ok">Accepted by {{ state.plan.accepted.signed_by }}.</span>
        <span v-else-if="state.plan.accepted" class="bad">The plan changed after {{ state.plan.accepted.signed_by }} accepted it. Ask again.</span>
      </form>
    </section>

    <section>
      <h2>2. Release go / no-go: WAF allowlist for uptime monitors</h2>
      <p>A coding agent wrote this change. The list it must honour holds
        <code v-for="a in state.release.allowed" :key="a">{{ a === '' ? '(blank line)' : a }}</code>
      </p>
      <div class="columns">
        <div>
          <h3>{{ state.release.version === 'fixed' ? 'Corrected change' : 'Change as proposed' }}</h3>
          <pre class="code">{{ state.release.code }}</pre>
          <button v-if="state.release.version === 'proposed'" class="quiet" @click="call('/api/release/fix', {})">Send back and take the correction</button>
        </div>
        <div>
          <h3>Evidence</h3>
          <button @click="call('/api/release/check', evidence())">Run checks on this version</button>
          <ul class="checks">
            <li v-for="c in state.release.checks" :key="c.name" :class="c.pass ? 'ok' : 'bad'">
              {{ c.pass ? 'Pass' : 'Fail' }}: {{ c.name }} ({{ c.ip }} was {{ c.got ? 'let through' : 'blocked' }})
            </li>
          </ul>
          <label class="stack">Rollback step <input v-model="form.rollback" placeholder="Turn the rule off and purge edge config"></label>
          <label class="stack">On call for this release <input v-model="form.oncall" placeholder="Name"></label>
          <div class="row">
            <button @click="call('/api/release/decide', evidence({ decision: 'go' }))">Go</button>
            <button class="quiet" @click="call('/api/release/decide', evidence({ decision: 'no-go' }))">No-go</button>
          </div>
          <p v-if="state.release.blockers.length" class="bad">Blocking go: {{ state.release.blockers.join(' ') }}</p>
          <p v-else class="ok">Nothing is blocking go.</p>
          <ul>
            <li v-for="(entry, index) in state.release.log" :key="index"><strong>{{ entry.decision.toUpperCase() }}</strong> {{ entry.detail }}</li>
          </ul>
        </div>
      </div>
    </section>

    <section>
      <h2>3. Where a change waits, and whether we deliver what we plan</h2>
      <div class="columns">
        <div>
          <h3>Median hours per stage</h3>
          <div v-for="s in state.delivery.stages" :key="s.label" class="bar" :class="{ slow: s.bottleneck }">
            <span>{{ s.label }}{{ s.bottleneck ? ' (bottleneck)' : '' }}</span>
            <i :style="{ width: `${s.hours * 5}px` }"></i>
            <b>{{ s.hours }} h</b>
          </div>
          <table>
            <thead><tr><th>Changes</th><th>Count</th><th>Lead time, days</th><th>Failed in production</th></tr></thead>
            <tbody>
              <tr v-for="g in state.delivery.split" :key="g.label"><td>{{ g.label }}</td><td>{{ g.changes }}</td><td>{{ g.lead_days }}</td><td>{{ g.failure_pct }}%</td></tr>
            </tbody>
          </table>
        </div>
        <div>
          <h3>Planned against delivered</h3>
          <table>
            <thead><tr><th>Month</th><th>Planned</th><th>Delivered</th></tr></thead>
            <tbody>
              <tr v-for="m in state.delivery.months" :key="m.label"><td>{{ m.label }}</td><td>{{ m.planned }}</td><td>{{ m.delivered }}</td></tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>
  </main>
</template>
