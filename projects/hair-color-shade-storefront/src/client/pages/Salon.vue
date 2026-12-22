<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { SALONS } from "../../shared/store";
import { useStore } from "../state";

const store = useStore();
const open = ref<{ salon: string; slot: string }[]>([]);
const salon = ref(SALONS[0]!);
const slot = ref("");
const note = ref(store.salonNote);
const error = ref("");
const times = computed(() => open.value.filter((o) => o.salon === salon.value));

async function load() {
  const r = await fetch("/api/slots").catch(() => null);
  if (!r?.ok) return void (error.value = "We could not load times. Reload the page.");
  open.value = await r.json();
}
onMounted(load);

async function book() {
  error.value = "";
  try {
    await store.post("/api/booking", { salon: salon.value, slot: slot.value, note: note.value });
    slot.value = "";
  } catch (e) {
    error.value = (e as Error).message;
  }
  await load();
}
</script>

<template>
  <h1 tabindex="-1">Book a salon visit</h1>
  <p v-if="store.booking" class="card" role="status">
    <strong>Booked: {{ store.booking.salon }}, {{ store.booking.slot }}.</strong>
    <span v-if="store.booking.note"> Your colorist will see: "{{ store.booking.note }}"</span>
  </p>
  <section class="card">
    <form @submit.prevent="book">
      <div class="fields">
        <label>Salon
          <select v-model="salon" @change="slot = ''"><option v-for="s in SALONS" :key="s">{{ s }}</option></select>
        </label>
        <label>Time
          <select v-model="slot" required>
            <option value="" disabled>Choose a time</option>
            <option v-for="t in times" :key="t.slot" :value="t.slot">{{ t.slot }}</option>
          </select>
        </label>
        <label>Note for the colorist <input v-model="note" type="text" maxlength="200" /></label>
      </div>
      <button>Book visit</button>
      <p v-if="error" class="alert" role="alert">{{ error }}</p>
    </form>
  </section>
</template>
