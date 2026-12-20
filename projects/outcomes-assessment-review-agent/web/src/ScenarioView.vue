<script setup lang="ts">
import { onMounted, ref } from "vue";
import { api } from "./api";

interface Scenario {
  note: string; problem: string;
  conversation: { who: string; said: string }[];
  scope: { call: string; item: string; why: string }[];
  platform: string[]; measure: string[];
}
const s = ref<Scenario | null>(null);
onMounted(async () => { s.value = await api<Scenario>("/api/scenario"); });
defineEmits<{ go: [] }>();
</script>

<template>
  <div v-if="s">
    <div class="card">
      <div class="lab">Customer conversation</div>
      <div v-for="c in s.conversation" :key="c.who" class="quote"><b>{{ c.who }}:</b> "{{ c.said }}"</div>
      <p class="note">{{ s.note }}</p>
    </div>
    <div class="card">
      <div class="lab">Problem, as written in the design</div>
      <p>{{ s.problem }}</p>
      <div class="lab">Scope calls</div>
      <table>
        <tr v-for="r in s.scope" :key="r.item"><td><span class="tag" :class="r.call">{{ r.call }}</span></td><td>{{ r.item }}</td><td class="mute">{{ r.why }}</td></tr>
      </table>
    </div>
    <div class="grid">
      <div class="card"><div class="lab">What the other teams need</div><p v-for="p in s.platform" :key="p">{{ p }}</p></div>
      <div class="card"><div class="lab">How we will know it worked</div><p v-for="p in s.measure" :key="p">{{ p }}</p></div>
    </div>
    <button class="on" @click="$emit('go')">Open the review queue</button>
  </div>
</template>
