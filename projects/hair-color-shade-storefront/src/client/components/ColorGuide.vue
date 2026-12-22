<script setup lang="ts">
import { ref } from "vue";
import { findShade } from "../../shared/catalog";
import type { Answer } from "../../shared/guidance";
import { useStore } from "../state";

const store = useStore();
const question = ref("");
const text = ref("");
const meta = ref<Omit<Answer, "text"> | null>(null);
const error = ref("");
const busy = ref(false);

async function ask() {
  text.value = "";
  meta.value = null;
  error.value = "";
  busy.value = true;
  try {
    const r = await fetch("/api/guide", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ question: question.value, profile: store.profile }),
    });
    if (!r.ok || !r.body) throw new Error((await r.json().catch(() => ({}))).error ?? "The guide is unavailable.");
    const reader = r.body.pipeThrough(new TextDecoderStream()).getReader();
    let buffer = "";
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      const events = (buffer + value).split("\n\n");
      buffer = events.pop() ?? "";
      for (const e of events) {
        const [kind, data] = e.split("\ndata: ");
        if (kind === "event: token") text.value += JSON.parse(data!);
        if (kind === "event: done") meta.value = JSON.parse(data!);
      }
    }
    if (!meta.value) throw new Error("The answer was cut off. Try again, or use the shade finder.");
    if (meta.value.salon) store.salonNote = text.value;
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <section class="card" aria-labelledby="guide-title">
    <h2 id="guide-title">Ask the color guide</h2>
    <form @submit.prevent="ask">
      <label for="question">Your question</label>
      <input id="question" v-model="question" type="text" maxlength="300" placeholder="Brown hair, some gray, I want it warmer" required />
      <p><button :disabled="busy">Ask</button></p>
    </form>
    <div class="answer" aria-live="polite" :aria-busy="busy">
      <p v-if="busy && !text">Matching shades…</p>
      <p v-if="text" :class="{ alert: meta?.salon }" data-testid="answer">{{ text }}</p>
      <p v-if="meta?.salon"><RouterLink class="button" to="/salon">Book a colorist</RouterLink></p>
      <p v-if="meta?.shadeIds.length" class="row">
        <RouterLink v-for="id in meta.shadeIds" :key="id" :to="`/shades/${id}`">{{ findShade(id)?.name }}</RouterLink>
      </p>
      <p v-if="meta" class="muted" data-testid="source">{{ meta.note }}</p>
    </div>
    <p v-if="error" class="alert" role="alert">{{ error }}</p>
  </section>
</template>
