<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { call, NAMES, saw, whole, type Answer, type Detail } from "./lib";
const props = defineProps<{ answer: Answer; body: object }>();
const open = ref<number | null>(null);
const detail = ref<Detail | null>(null);
const error = ref("");
const all = ref(false);
const shown = computed(() => (all.value ? props.answer.forms : props.answer.forms.slice(0, 5)));
let stop: AbortController | null = null;
async function load() {
  stop?.abort();
  if (open.value === null) return;
  const mine = (stop = new AbortController());
  detail.value = null;
  error.value = "";
  try {
    detail.value = await call<Detail>("POST", "/api/form", { ...props.body, form: open.value }, mine.signal);
  } catch (e) { if (!mine.signal.aborted) error.value = (e as Error).message; }
}
watch(open, load);
watch(() => props.answer, () => { if (props.answer.forms.some((f) => f.id === open.value)) load(); else open.value = null; });
const STATE: Record<string, string> = { sent: "email sent", blocked: "turned away", left: "met the check" };
</script>
<template>
  <section aria-labelledby="forms">
    <h2 id="forms">Which customers pay for it</h2>
    <p class="dim">Forms that lose most real people come first. Press one to see its signups.</p>
    <div class="scroll">
      <table class="cards forms">
        <thead><tr><th>Form</th><th>Signups</th><th>Real people, confirmed</th><th>Real people turned away</th><th>Bad emails, before → after</th></tr></thead>
        <tbody>
          <template v-for="f in shown" :key="f.id">
            <tr :class="{ on: open === f.id }">
              <td><button class="link" :aria-expanded="open === f.id" @click="open = open === f.id ? null : f.id">{{ f.name }}</button></td>
              <td data-head="Signups">{{ whole(f.signups) }}</td><td data-head="Confirmed">{{ whole(f.confirmed) }}</td>
              <td data-head="Turned away"><b :class="{ red: f.lost >= 10 }">{{ whole(f.lost) }}</b></td><td data-head="Bad emails">{{ whole(f.badBefore) }} → {{ whole(f.badAfter) }}</td>
            </tr>
            <tr v-if="open === f.id"><td colspan="5" class="inside">
              <p v-if="error" class="red">{{ error }} <button class="quiet" @click="load">Try again</button></p>
              <p v-else-if="!detail">Loading its signups…</p>
              <template v-else>
                <p>{{ whole(detail.stopped) }} of {{ whole(detail.total) }} signups are turned away or meet a check. Real people come first<template v-if="detail.rows.length < detail.total">; {{ detail.rows.length }} are shown</template>.</p>
                <div class="scroll list" tabindex="0" aria-label="Signups of this form">
                  <table class="signups">
                    <thead><tr><th>When</th><th>Network</th><th>Address</th><th>Answer to the email</th><th>With these guards</th></tr></thead>
                    <tbody><tr v-for="(r, i) in detail.rows" :key="i">
                      <td>{{ r.at }}</td><td>{{ r.network }}</td><td>{{ r.address }}</td><td data-head="Answer: ">{{ r.outcome === "none" ? "no answer" : r.outcome }}</td>
                      <td><b v-if="r.state !== 'sent'" :class="{ red: r.outcome === 'confirmed' }">{{ STATE[r.state] }}</b><template v-else>{{ STATE[r.state] }}</template><small v-if="r.guard">{{ NAMES[r.guard] }}: {{ saw(r) }}</small></td>
                    </tr></tbody>
                  </table>
                </div>
              </template>
            </td></tr>
          </template>
        </tbody>
      </table>
    </div>
    <button v-if="answer.forms.length > 5" class="quiet" @click="all = !all">{{ all ? "Show fewer forms" : `Show all ${answer.forms.length} forms` }}</button>
  </section>
</template>
