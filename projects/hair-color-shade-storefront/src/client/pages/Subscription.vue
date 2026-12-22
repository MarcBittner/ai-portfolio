<script setup lang="ts">
import { computed, ref } from "vue";
import { findShade, money, SHADES } from "../../shared/catalog";
import { price, WEEKS, type Change } from "../../shared/store";
import { useStore } from "../state";

const store = useStore();
const sub = computed(() => store.subscription);
const error = ref("");

async function change(c: Change) {
  error.value = "";
  try {
    await store.post("/api/subscription", c);
  } catch (e) {
    error.value = (e as Error).message;
  }
}
const pick = (e: Event) => (e.target as HTMLSelectElement).value;
</script>

<template>
  <h1 tabindex="-1">My subscription</h1>
  <template v-if="sub">
    <section class="card">
      <p data-testid="summary">
        <strong>{{ findShade(sub.shadeId)?.name }}</strong> every {{ sub.weeks }} weeks, {{ money(price(sub.shadeId, sub.weeks)) }} a box.
        <span v-if="sub.status === 'active'">Next box ships {{ sub.nextShip }}.</span>
        <span v-else>Status: {{ sub.status }}.</span>
      </p>
      <template v-if="sub.status !== 'cancelled'">
        <div class="fields">
          <label>Shade
            <select :value="sub.shadeId" @change="change({ action: 'shade', shadeId: pick($event) })">
              <option v-for="s in SHADES" :key="s.id" :value="s.id">{{ s.name }}</option>
            </select>
          </label>
          <label>Delivery every
            <select :value="sub.weeks" @change="change({ action: 'weeks', weeks: Number(pick($event)) })">
              <option v-for="w in WEEKS" :key="w" :value="w">{{ w }} weeks</option>
            </select>
          </label>
        </div>
        <div class="row">
          <button v-if="sub.status === 'active'" @click="change({ action: 'skip' })">Skip next box</button>
          <button v-if="sub.status === 'active'" class="quiet" @click="change({ action: 'pause' })">Pause</button>
          <button v-else @click="change({ action: 'resume' })">Resume</button>
          <button class="quiet" @click="change({ action: 'cancel' })">Cancel subscription</button>
        </div>
      </template>
      <p v-if="error" class="alert" role="alert">{{ error }}</p>
    </section>
    <section class="card" aria-live="polite">
      <h2>What changed</h2>
      <ul><li v-for="(line, i) in sub.history" :key="i">{{ line }}</li></ul>
    </section>
  </template>
  <p v-else>No subscription yet. <RouterLink to="/">Find a shade</RouterLink> and choose how often.</p>
</template>
