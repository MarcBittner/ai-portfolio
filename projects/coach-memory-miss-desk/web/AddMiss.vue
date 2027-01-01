<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue";
import { addOwn, api, day, type OwnInput, type ReadLine } from "./store.ts";

const emit = defineEmits<{ open: [id: string] }>();
const form = reactive({ title: "", member: "", asked: "", message: "", serious: false, talk: "" });
const lines = ref<ReadLine[]>([]);
const marks = ref<Record<number, { want: "" | "need" | "ban"; because: number | "" }>>({});
const error = ref("");
const busy = ref(false);

watch(() => form.talk, () => (lines.value = []));
function example() {
  Object.assign(form, {
    title: "Coach sent her to a gym she had left", member: "Rosa", asked: "2026-07-20", message: "Where should I do my workout on Tuesday?", serious: false,
    talk: "2026-02-03 member: My gym is next to the office. I have a knee injury from skiing.\n2026-02-03 coach: Thank you, I will plan around the knee.\n2026-05-19 member: I quit the gym and do my workouts in the park now.",
  });
}
async function read() {
  busy.value = true;
  error.value = "";
  try {
    lines.value = (await api<{ lines: ReadLine[] }>("POST", "/api/read", { talk: form.talk })).lines;
    marks.value = Object.fromEntries(lines.value.map((_, i) => [i, { want: "", because: "" }]));
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    busy.value = false;
  }
}
const later = (i: number) => lines.value.map((l, k) => ({ l, k })).filter(({ l, k }) => l.speaker === "member" && k !== i && l.saidOn >= lines.value[i]!.saidOn);
const marked = computed(() => Object.values(marks.value).filter((m) => m.want).length);
async function add() {
  busy.value = true;
  error.value = "";
  try {
    const labels: OwnInput["labels"] = Object.entries(marks.value).flatMap(([i, m]) =>
      m.want ? [{ line: Number(i), want: m.want, ...(m.want === "ban" && m.because !== "" ? { because: m.because } : {}) }] : []);
    emit("open", await addOwn({ ...form, labels }));
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <section class="intro">
    <h1>Add a miss of your own</h1>
    <p>Paste what the member said before, and the message the coach got wrong. It runs through the same four steps and joins your test set. Other visitors do not see it. Do not paste real member data.</p>
  </section>
  <section class="form">
    <p class="row"><button class="quiet" @click="example">Fill in an example</button></p>
    <label>Past conversation, one turn a line: date, member or coach, then the words
      <textarea v-model="form.talk" rows="7" placeholder="2026-02-03 member: I work at a bank."></textarea>
    </label>
    <p class="row"><button class="main" :disabled="busy || !form.talk.trim()" @click="read">Read the conversation</button></p>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <template v-if="lines.length">
      <h2>Mark the lines that matter for the new message</h2>
      <div class="scroll">
        <table class="stack">
          <thead><tr><th>Said</th><th>Line</th><th>Read as</th><th>Mark</th><th>Which line says so?</th></tr></thead>
          <tbody>
            <tr v-for="(l, i) in lines" :key="i" :class="{ dim: l.speaker === 'coach' }">
              <td class="nowrap">{{ day(l.saidOn) }}</td>
              <td>{{ l.speaker === "coach" ? "Coach: " : "" }}{{ l.text }}</td>
              <td data-name="Read as">{{ l.speaker === "coach" ? "" : l.kind ? `${l.kind}, ${l.topic ?? "no subject"}${l.changes ? ", a change" : ""}` : "nothing to write down" }}</td>
              <td data-name="Mark">
                <select v-if="l.speaker === 'member'" v-model="marks[i]!.want" :aria-label="`Mark for: ${l.text}`">
                  <option value="">No mark</option><option value="need">Coach must know</option><option value="ban">Must not come up</option>
                </select>
              </td>
              <td data-name="Line that says so">
                <select v-if="marks[i]!.want === 'ban'" v-model="marks[i]!.because" aria-label="Which line says so?">
                  <option value="">Not said</option>
                  <option v-for="{ l: x, k } in later(i)" :key="k" :value="k">{{ x.text.length > 50 ? x.text.slice(0, 50) + "…" : x.text }}</option>
                </select>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="two">
        <label>New message from the member<textarea v-model="form.message" rows="3" maxlength="600"></textarea></label>
        <div>
          <label>Written on<input v-model="form.asked" type="date" /></label>
          <label>Member<input v-model="form.member" maxlength="40" placeholder="An invented name" /></label>
        </div>
        <label>What went wrong<input v-model="form.title" maxlength="90" /></label>
        <label class="check"><input v-model="form.serious" type="checkbox" /> Serious: breaking this alone holds a release</label>
      </div>
      <p class="row">
        <button class="main" :disabled="busy || !marked" @click="add">Add it and find the fault</button>
        <span v-if="!marked" class="small">Mark at least one line first.</span>
      </p>
    </template>
  </section>
</template>
