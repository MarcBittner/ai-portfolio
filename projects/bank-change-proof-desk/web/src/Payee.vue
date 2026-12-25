<script setup lang="ts">
import { onMounted, ref } from "vue";
import { call } from "./api";

const props = defineProps<{ token: string }>();
const payee = ref(""), error = ref(""), closed = ref(""), done = ref(false), busy = ref(false);
const iban = ref(false), routing = ref(""), number = ref(""), name = ref("");
const path = `/api/payee/${props.token}`;

onMounted(async () => {
  try { payee.value = (await call<{ payee: string }>(path)).payee; } catch (e) { closed.value = (e as Error).message; }
});
async function send() {
  if (busy.value) return;
  busy.value = true; error.value = "";
  try {
    await call(path, { routing: iban.value ? "" : routing.value, number: number.value, name: name.value });
    done.value = true;
  } catch (e) { error.value = (e as Error).message; }
  busy.value = false;
}
</script>

<template>
  <main class="payee">
    <p class="eyebrow">Demo of the page a payee sees. Do not enter real bank details.</p>
    <p v-if="closed" class="error" role="alert">{{ closed }} <a href="/">Back to the desk</a></p>
    <template v-else-if="done">
      <h1>Thank you. That is all for now.</h1>
      <p>We may contact you on a number we already have before we pay. We will not ask you to call a number from an email.</p>
      <a class="button" href="/">Back to the desk</a>
    </template>
    <form v-else-if="payee" @submit.prevent="send">
      <h1>Where should we pay {{ payee }}?</h1>
      <div class="tabs" role="group" aria-label="Kind of account">
        <button type="button" :aria-pressed="!iban" @click="iban = false">US account</button>
        <button type="button" :aria-pressed="iban" @click="iban = true">IBAN</button>
      </div>
      <label v-if="!iban">Routing number <input v-model="routing" inputmode="numeric" autocomplete="off" maxlength="20" placeholder="9 digits"></label>
      <label>{{ iban ? "IBAN" : "Account number" }} <input v-model="number" autocomplete="off" maxlength="50"></label>
      <label>Your full name <input v-model="name" autocomplete="name" maxlength="80"></label>
      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <button class="button" :disabled="busy">Send these details</button>
    </form>
    <p v-else>Opening the form...</p>
  </main>
</template>
