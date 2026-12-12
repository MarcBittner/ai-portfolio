<script setup lang="ts">
import { ref } from "vue";
import EngineerView from "./EngineerView.vue";
import EvalView from "./EvalView.vue";
import TeamView from "./TeamView.vue";

const tab = ref<"team" | "eng" | "eval">("team");
const uid = ref("dana");
const pick = (u: string) => { uid.value = u; tab.value = "eng"; };
</script>

<template>
  <header>
    <h1>team-agent-leverage-review-ts</h1>
    <p>
      For a location-intelligence engineering team that ships with coding agents: how much time the agent really saves each
      engineer once rework is counted, whether their own estimate holds up, and a 1:1 brief where every number and PR id
      is checked by code before you see it. Node/TypeScript API, Vue 3 front end. Synthetic data: 12 weeks, 7 engineers.
    </p>
  </header>
  <main>
    <nav>
      <button :class="{ on: tab === 'team' }" @click="tab = 'team'">1. Team</button>
      <button :class="{ on: tab === 'eng' }" @click="tab = 'eng'">2. One engineer</button>
      <button :class="{ on: tab === 'eval' }" @click="tab = 'eval'">3. Eval</button>
    </nav>
    <TeamView v-if="tab === 'team'" @pick="pick" />
    <EngineerView v-else-if="tab === 'eng'" :uid="uid" @pick="uid = $event" />
    <EvalView v-else />
  </main>
  <p class="free-model-note">AI answers in this demo are backed by limited free models: a free hosted tier first, then a small CPU model on a shared demo server. When they are busy, the page shows its built-in answer instead.</p>
</template>
