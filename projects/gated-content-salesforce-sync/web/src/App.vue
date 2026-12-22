<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useSession } from './stores/session'

const session = useSession()
const ready = ref(false)
const failed = ref('')

onMounted(async () => {
  try {
    await session.load()
    ready.value = true
  } catch (e) {
    failed.value = (e as Error).message
  }
})
</script>

<template>
  <header>
    <strong>Sponsorship lead desk</strong>
    <nav>
      <RouterLink to="/">Ad ops desk</RouterLink>
      <RouterLink to="/library">Reader library</RouterLink>
      <RouterLink to="/cms">Content (CMS)</RouterLink>
    </nav>
    <span class="who">
      <template v-if="session.user">
        {{ session.staff ? 'Signed in: ad ops' : `Signed in: ${session.user.email}` }}
        <button class="quiet" @click="session.logout()">Sign out</button>
      </template>
      <button v-else-if="ready" @click="session.demoStaff()">Sign in as ad ops (demo)</button>
    </span>
  </header>
  <main>
    <p v-if="failed" class="error">{{ failed }}</p>
    <RouterView v-else-if="ready" :key="session.user?.email ?? 'guest'" />
    <p v-else>Loading…</p>
  </main>
</template>
