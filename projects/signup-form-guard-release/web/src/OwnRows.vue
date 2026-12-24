<script setup lang="ts">
import { ref } from "vue";
import { EXAMPLE, readOwn, whole, type Own } from "./lib";
defineProps<{ using: number }>();
const emit = defineEmits<{ use: [Own | null] }>();
const text = ref("");
const error = ref("");
function use() {
  try { const rows = readOwn(text.value); error.value = ""; emit("use", rows); } catch (e) { error.value = (e as Error).message; }
}
async function file(e: Event) {
  const input = e.target as HTMLInputElement;
  const f = input.files?.[0];
  input.value = "";
  if (!f) return;
  if (f.size > 2_000_000) { error.value = "The file is larger than 2 MB."; return; }
  text.value = await f.text();
  error.value = "";
}
</script>
<template>
  <details class="own" :open="using > 0">
    <summary>Use your own signups</summary>
    <p>Paste a table or choose a CSV file with these columns: time, form, network, address, seconds, hidden, result. The result is confirmed, none, bounced or complained. Networks and addresses are replaced by numbers in your browser before anything is sent.</p>
    <textarea v-model="text" rows="7" aria-label="Your signups" placeholder="time,form,network,address,seconds,hidden,result" spellcheck="false" />
    <div class="row">
      <button :disabled="!text.trim()" @click="use">Replay this table</button>
      <button class="quiet" @click="text = EXAMPLE; error = ''">Fill in an example</button>
      <input type="file" accept=".csv,.tsv,.txt" aria-label="Choose a CSV file" @change="file">
      <button v-if="using" class="quiet" @click="emit('use', null)">Back to the sample</button>
    </div>
    <p v-if="error" class="red" role="alert">{{ error }}</p>
    <p v-if="using">{{ whole(using) }} of your signups are in use. A reload goes back to the sample.</p>
  </details>
</template>
