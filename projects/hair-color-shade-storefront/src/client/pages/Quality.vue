<script setup lang="ts">
import { ref } from "vue";
import { vitals } from "../vitals";

const rows = ref<{ name: string; question: string; pass: boolean; got: string }[]>([]);
const running = ref(false);
const error = ref("");
const unit = (name: string, v: number) => (name === "CLS" ? v.toFixed(3) : `${Math.round(v)} ms`);

async function run() {
  running.value = true;
  error.value = "";
  const r = await fetch("/api/evals").catch(() => null);
  if (r?.ok) rows.value = await r.json();
  else error.value = "The checks did not run. Try again.";
  running.value = false;
}
</script>

<template>
  <h1 tabindex="-1">Speed and guide checks</h1>
  <section class="card">
    <h2>Core Web Vitals for your visit</h2>
    <p class="muted">Measured in your browser. Some appear only after you click or leave the tab.</p>
    <div class="scroll">
      <table>
        <thead><tr><th scope="col">Metric</th><th scope="col">Value</th><th scope="col">Rating</th></tr></thead>
        <tbody>
          <tr v-for="(m, name) in vitals" :key="name"><th scope="row">{{ name }}</th><td>{{ unit(String(name), m.value) }}</td><td>{{ m.rating }}</td></tr>
        </tbody>
      </table>
    </div>
  </section>
  <section class="card">
    <h2>Color guide checks</h2>
    <p>Fixed questions, including bad model answers, run against the guide's rules.</p>
    <button :disabled="running" @click="run">Run guide checks</button>
    <p v-if="error" class="alert" role="alert">{{ error }}</p>
    <template v-if="rows.length">
      <p role="status"><strong>{{ rows.filter((r) => r.pass).length }} of {{ rows.length }} passed</strong></p>
      <div class="scroll">
        <table>
          <thead><tr><th scope="col">Check</th><th scope="col">Answered by</th><th scope="col">Result</th></tr></thead>
          <tbody><tr v-for="r in rows" :key="r.name"><td>{{ r.name }}</td><td>{{ r.got }}</td><td>{{ r.pass ? "pass" : "fail" }}</td></tr></tbody>
        </table>
      </div>
    </template>
  </section>
</template>
