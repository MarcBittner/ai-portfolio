<script setup lang="ts">
import { computed, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { findShade, money } from "../../shared/catalog";
import { price, WEEKS } from "../../shared/store";
import { useStore } from "../state";

const store = useStore();
const router = useRouter();
const route = useRoute();
const shade = computed(() => findShade(String(route.params.id)));
const weeks = ref(6);
const error = ref("");

async function add() {
  try {
    await store.post("/api/bag", { shadeId: shade.value!.id, weeks: weeks.value });
    await router.push("/checkout");
  } catch (e) {
    error.value = (e as Error).message;
  }
}
</script>

<template>
  <template v-if="shade">
    <h1 tabindex="-1">{{ shade.name }}</h1>
    <section class="card">
      <span class="swatch" :style="{ background: shade.hex }" aria-hidden="true"></span>
      <p>Level {{ shade.level }}, {{ shade.tone }} {{ shade.family }}. {{ shade.gray === "full" ? "Full gray coverage." : "Blends gray softly." }}</p>
      <label>How often
        <select v-model.number="weeks">
          <option v-for="w in WEEKS" :key="w" :value="w">Every {{ w }} weeks, {{ money(price(shade.id, w)) }}</option>
          <option :value="0">Just once, {{ money(shade.cents) }}</option>
        </select>
      </label>
      <p><button @click="add">Add to bag</button></p>
      <p v-if="error" class="alert" role="alert">{{ error }}</p>
      <p class="muted">Do a patch test 48 hours before every use.</p>
    </section>
  </template>
  <template v-else>
    <h1 tabindex="-1">Shade not found</h1>
    <p><RouterLink to="/">See all shades</RouterLink></p>
  </template>
</template>
