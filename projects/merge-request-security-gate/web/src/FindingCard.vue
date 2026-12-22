<script setup lang="ts">
import { ref } from 'vue'
import { explain } from './api'
import type { Explanation, Finding } from './types'

const props = defineProps<{ finding: Finding; canAct: boolean }>()
const emit = defineEmits<{ dismiss: [reason: string] }>()
const reason = ref('')
const answer = ref<Explanation | null>(null)
const failed = ref('')
const waiting = ref(false)

async function ask() {
  failed.value = ''
  waiting.value = true
  try {
    answer.value = await explain(props.finding.id)
  } catch (e) {
    failed.value = (e as Error).message
  }
  waiting.value = false
}
</script>

<template>
  <article class="finding" :class="{ blocking: finding.blocking }">
    <header>
      <span class="sev" :class="finding.severity">{{ finding.severity }}</span>
      <strong>{{ finding.title }}</strong>
    </header>
    <p class="muted">{{ finding.scanner }} · {{ finding.path }}:{{ finding.line }}</p>
    <pre class="del">- {{ finding.code }}</pre>
    <pre class="add">+ {{ finding.fixedCode }}</pre>
    <p v-if="finding.dismissalReason" class="muted">Dismissed: {{ finding.dismissalReason }}</p>
    <div class="row">
      <button :disabled="waiting" @click="ask">{{ waiting ? 'Writing…' : 'Explain with AI' }}</button>
      <template v-if="canAct && !finding.dismissalReason">
        <input v-model="reason" aria-label="Reason for dismissal" placeholder="Reason for dismissal" />
        <button @click="emit('dismiss', reason)">Dismiss finding</button>
      </template>
    </div>
    <p v-if="answer" class="answer">{{ answer.text }} <span class="muted">{{ answer.source }}</span></p>
    <p v-if="failed" class="error">{{ failed }}</p>
  </article>
</template>
