<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import * as api from './api'
import FindingCard from './FindingCard.vue'
import type { MergeRequest } from './types'
import { split, stages, status, tone } from './view'

const list = ref<MergeRequest[]>([])
const selected = ref(41)
const role = ref('maintainer')
const error = ref('')
const busy = ref(false)
const mr = computed(() => list.value.find((m) => m.iid === selected.value))

async function run(action?: () => Promise<unknown>) {
  error.value = ''
  busy.value = true
  try {
    await action?.()
  } catch (e) {
    error.value = (e as Error).message
  }
  try {
    list.value = await api.loadAll()
  } catch (e) {
    error.value ||= (e as Error).message
  }
  busy.value = false
}

const target = () => ({ iid: mr.value!.iid, headSha: mr.value!.headSha, role: role.value })
const change = (name: 'approve' | 'pushFix' | 'merge') => run(() => api.change(name, target()))
const open = (iid: number) => { selected.value = iid; error.value = '' }

onMounted(() => run())
</script>

<template>
  <header class="top">
    <div>
      <h1>Merge request security gate</h1>
      <p class="muted">Can this branch go to <code>main</code>? Pipeline, new security findings and approvals in one place. Sample data.</p>
    </div>
    <div class="row">
      <label>Act as
        <select v-model="role">
          <option value="developer">Developer</option>
          <option value="maintainer">Maintainer</option>
          <option value="security">Security engineer</option>
        </select>
      </label>
      <button :disabled="busy" @click="run(api.reset)">Reset sample data</button>
    </div>
  </header>

  <main>
    <nav>
      <button v-for="m in list" :key="m.iid" class="item" :class="{ on: m.iid === selected }" @click="open(m.iid)">
        <strong>!{{ m.iid }} {{ m.title }}</strong>
        <span class="muted">{{ m.author }} · {{ m.sourceBranch }}</span>
        <span class="badge" :class="tone(m)">{{ status(m) }}</span>
      </button>
    </nav>

    <section v-if="mr" class="detail">
      <h2>!{{ mr.iid }} {{ mr.title }}</h2>
      <p class="muted">{{ mr.sourceBranch }} into main · commit <code>{{ mr.headSha }}</code></p>

      <div class="panel">
        <h3><span class="badge" :class="tone(mr)">{{ status(mr) }}</span></h3>
        <ul class="rules">
          <li v-for="r in mr.rules" :key="r.name" :class="r.passed ? 'pass' : 'fail'">
            <span>{{ r.passed ? '✓' : '✗' }}</span>
            <div><strong>{{ r.name }}</strong><br /><span class="muted">{{ r.detail }}</span></div>
          </li>
        </ul>
        <div v-if="mr.state === 'opened'" class="row">
          <button :disabled="busy" @click="change('pushFix')">Push a fix</button>
          <button :disabled="busy" @click="change('approve')">Approve</button>
          <button class="primary" :disabled="busy" @click="change('merge')">Merge</button>
        </div>
        <p v-if="error" class="error" role="alert">{{ error }}</p>
      </div>

      <div class="panel">
        <h3>Pipeline</h3>
        <div class="stages">
          <div v-for="s in stages(mr)" :key="s.stage">
            <h4>{{ s.stage }}</h4>
            <p v-for="j in s.jobs" :key="j.name" :class="j.status === 'passed' ? 'pass' : 'fail'">
              {{ j.status === 'passed' ? '✓' : '✗' }} {{ j.name }}
              <span v-if="j.status !== 'passed'" class="muted"><br />{{ j.detail }}</span>
            </p>
          </div>
        </div>
      </div>

      <div class="panel">
        <h3>New in this branch ({{ split(mr.findings).introduced.length }})</h3>
        <p v-if="!split(mr.findings).introduced.length" class="muted">The scanners found nothing new.</p>
        <FindingCard v-for="f in split(mr.findings).introduced" :key="f.id" :finding="f"
          :can-act="role === 'security' && mr.state === 'opened'"
          @dismiss="(reason) => run(() => api.dismiss(target(), f.id, reason))" />
        <template v-if="split(mr.findings).existing.length">
          <h3>Already on main, does not block ({{ split(mr.findings).existing.length }})</h3>
          <p v-for="f in split(mr.findings).existing" :key="f.id" class="muted">
            <span class="sev" :class="f.severity">{{ f.severity }}</span> {{ f.title }} · {{ f.path }}:{{ f.line }}
          </p>
        </template>
      </div>

      <div class="panel">
        <h3>Activity</h3>
        <p v-for="e in mr.events" :key="e.id"><strong>{{ e.actor }}</strong> {{ e.message }}</p>
      </div>
    </section>
  </main>
</template>
