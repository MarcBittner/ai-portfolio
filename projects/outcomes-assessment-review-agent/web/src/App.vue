<script setup lang="ts">
import { ref } from "vue";
import EvalView from "./EvalView.vue";
import QueueView from "./QueueView.vue";
import ReportView from "./ReportView.vue";
import ScenarioView from "./ScenarioView.vue";

const tab = ref<"ask" | "queue" | "report" | "eval">("ask");
const open = ref("A001");
const pick = (id: string) => { open.value = id; tab.value = "queue"; };
</script>

<template>
  <header>
    <h1>outcomes-assessment-review-agent</h1>
    <p>
      A product that stores student work against learning outcomes becomes a review workflow: an agent with tools reads each
      artifact against the rubric and proposes a level with a quote for every criterion, code checks every quote, anything
      doubtful goes to faculty, and a term report shows which outcomes are being met. Whether it works is decided by a rule
      fixed before the run. Node/TypeScript API, Vue 3 front end. Synthetic artifacts: 90, three outcomes.
    </p>
  </header>
  <main>
    <nav>
      <button :class="{ on: tab === 'ask' }" @click="tab = 'ask'">1. Ask, scope, ship</button>
      <button :class="{ on: tab === 'queue' }" @click="tab = 'queue'">2. Review queue</button>
      <button :class="{ on: tab === 'report' }" @click="tab = 'report'">3. Term report</button>
      <button :class="{ on: tab === 'eval' }" @click="tab = 'eval'">4. Did it work?</button>
    </nav>
    <ScenarioView v-if="tab === 'ask'" @go="tab = 'queue'" />
    <QueueView v-else-if="tab === 'queue'" :open="open" @open="open = $event" />
    <ReportView v-else-if="tab === 'report'" @pick="pick" />
    <EvalView v-else />
  </main>
  <p class="free-model-note">AI answers in this demo are backed by limited free models: a free hosted tier first, then a small CPU model on a shared demo server. When they are busy, the page shows its built-in answer instead.</p>
</template>
