<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { api } from '../api'
import { useSession } from '../stores/session'
import type { Article } from '../types'

const session = useSession()
const articles = ref<Article[]>([])
const result = ref<Record<number, string>>({})
const error = ref('')
const signingIn = ref(false)
const form = reactive({ first_name: '', last_name: '', email: '', password: '', organisation: '', org_type: '', state: '', job_function: '' })

onMounted(async () => {
  articles.value = await api<Article[]>('articles')
})

async function submit() {
  error.value = ''
  try {
    await (signingIn.value ? session.login({ email: form.email, password: form.password }) : session.register(form))
  } catch (e) {
    error.value = (e as Error).message
  }
}

async function download(article: Article) {
  error.value = ''
  try {
    const { lead } = await api<{ lead: { status: string; salesforce_id: string | null; error_code: string | null } }>(`articles/${article.id}/download`, 'POST')
    result.value[article.id] = {
      synced: `Thank you. Your request reached the sponsor (Salesforce ${lead.salesforce_id}).`,
      not_qualified: 'Thank you. Private company readers are not passed to the sponsor.',
    }[lead.status] ?? `Thank you. The sync failed (${lead.error_code}) and a ticket is open on the desk.`
  } catch (e) {
    error.value = (e as Error).message
  }
}
</script>

<template>
  <h1>Research library for public sector teams</h1>
  <p v-if="error" class="error">{{ error }}</p>
  <div class="columns">
    <section>
      <article v-for="a in articles" :key="a.id" class="panel">
        <small>Sponsored by {{ a.sponsor }}</small>
        <h2>{{ a.title }}</h2>
        <p>{{ a.summary }}</p>
        <template v-if="a.body">
          <p class="body">{{ a.body }}</p>
          <button @click="download(a)">Download the paper</button>
          <p v-if="result[a.id]" class="success">{{ result[a.id] }}</p>
        </template>
        <p v-else><em>Sign in or register to read the full paper.</em></p>
      </article>
    </section>
    <section v-if="!session.user" class="panel">
      <h2>{{ signingIn ? 'Sign in' : 'Register to read' }}</h2>
      <p><small>Demo: make details up. Only addresses ending in .example are accepted.</small></p>
      <form @submit.prevent="submit">
        <template v-if="!signingIn">
          <label>First name <input v-model="form.first_name" required maxlength="40" /></label>
          <label>Last name <input v-model="form.last_name" required maxlength="80" /></label>
        </template>
        <label>Work email <input v-model="form.email" type="email" required placeholder="you@county.example" /></label>
        <label>Password <input v-model="form.password" type="password" required minlength="8" /></label>
        <template v-if="!signingIn">
          <label>Organisation <input v-model="form.organisation" required maxlength="120" /></label>
          <label>Organisation type <select v-model="form.org_type" required><option value="" disabled>Choose</option><option v-for="o in session.options.org_types" :key="o">{{ o }}</option></select></label>
          <label>State <select v-model="form.state" required><option value="" disabled>Choose</option><option v-for="o in session.options.states" :key="o">{{ o }}</option></select></label>
          <label>Job function <select v-model="form.job_function" required><option value="" disabled>Choose</option><option v-for="o in session.options.job_functions" :key="o">{{ o }}</option></select></label>
        </template>
        <button>{{ signingIn ? 'Sign in' : 'Create account' }}</button>
      </form>
      <button class="link" @click="signingIn = !signingIn">{{ signingIn ? 'Register instead' : 'I already have an account' }}</button>
    </section>
  </div>
</template>
