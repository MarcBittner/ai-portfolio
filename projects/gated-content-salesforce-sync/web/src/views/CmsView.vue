<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { api } from '../api'
import { useSession } from '../stores/session'
import type { Article } from '../types'

const session = useSession()
const articles = ref<Article[]>([])
const saved = ref(0)
const error = ref('')

onMounted(async () => {
  articles.value = await api<Article[]>('articles')
})

async function save(a: Article) {
  saved.value = 0
  error.value = ''
  try {
    await api(`articles/${a.id}`, 'PUT', a)
    saved.value = a.id
  } catch (e) {
    error.value = (e as Error).message
  }
}
</script>

<template>
  <h1>Sponsored papers</h1>
  <p v-if="!session.staff">Sign in as ad ops (top right) to edit and publish.</p>
  <template v-else>
    <p v-if="error" class="error">{{ error }}</p>
    <form v-for="a in articles" :key="a.id" class="panel" @submit.prevent="save(a)">
      <small>Sponsor: {{ a.sponsor }}</small>
      <label>Title <input v-model="a.title" required maxlength="140" /></label>
      <label>Summary <input v-model="a.summary" required maxlength="300" /></label>
      <label>Body <textarea v-model="a.body!" required rows="5" maxlength="4000" /></label>
      <label class="inline"><input v-model="a.published" type="checkbox" /> Published in the reader library</label>
      <button>Save</button>
      <span v-if="saved === a.id" class="success">Saved.</span>
    </form>
  </template>
</template>
