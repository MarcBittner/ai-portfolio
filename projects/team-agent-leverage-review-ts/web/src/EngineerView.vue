<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { PEOPLE, api, type Brief, type Measure, type Pr } from "./api";
import Tag from "./Tag.vue";

const props = defineProps<{ uid: string }>();
const emit = defineEmits<{ pick: [uid: string] }>();

interface Detail { name: string; measure: Measure; prs: Pr[]; brief: Brief }
interface BriefReply { source: string; brief: Brief; note: string; tier?: string; label?: string; rejected?: string[] }
interface Attack { case: string; accepted: boolean; problems: string[] }

const d = ref<Detail | null>(null);
const shown = ref<Brief | null>(null);
const bn = ref<BriefReply | null>(null);
const busy = ref(false);
const err = ref("");
const attacks = ref<Attack[] | null>(null);

watch(
  () => props.uid,
  async (u) => {
    d.value = null; bn.value = null; attacks.value = null; err.value = "";
    d.value = await api<Detail>(`/api/engineer/${u}`);
    shown.value = d.value.brief;
  },
  { immediate: true },
);

const W = 900, H = 120;
const dots = computed(() => {
  const prs = d.value?.prs ?? [];
  const mx = Math.max(...prs.map((p) => p.cycle_h + p.fix_h));
  return prs.map((p) => {
    const x = 20 + (p.week * (W - 40)) / 12;
    return {
      p, x,
      y: H - 12 - ((p.cycle_h + p.fix_h) / mx) * (H - 24),
      y0: H - 12 - (p.cycle_h / mx) * (H - 24),
    };
  });
});

async function writeWithModel() {
  busy.value = true; err.value = "";
  try {
    const r = await api<BriefReply>(`/api/engineer/${props.uid}/brief`, {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ model: true }),
    });
    shown.value = r.brief; bn.value = r;
  } catch (e) { err.value = (e as Error).message; }
  busy.value = false;
}
async function tryToBreak() {
  err.value = "";
  try { attacks.value = (await api<{ cases: Attack[] }>(`/api/engineer/${props.uid}/attacks`)).cases; }
  catch (e) { err.value = (e as Error).message; }
}
</script>

<template>
  <div v-if="d">
    <div class="card">
      <label>Engineer
        <select :value="uid" @change="emit('pick', ($event.target as HTMLSelectElement).value)">
          <option v-for="[k, n] in PEOPLE" :key="k" :value="k">{{ n }}</option>
        </select>
      </label>
      <Tag :v="d.measure.verdict" /> <span class="mute">{{ d.measure.reason }}</span>
      <template v-if="d.measure.verdict !== 'TOO_LITTLE'">
        <p>
          Assisted median <b>{{ d.measure.median_assisted_h }} h</b> vs plain <b>{{ d.measure.median_plain_h }} h</b>.
          After follow-up fixes: <b>{{ d.measure.adjusted_saving_pct }}%</b> saved (95% interval
          {{ d.measure.adjusted_ci_pct![0] }} to {{ d.measure.adjusted_ci_pct![1] }}). Follow-up fixes:
          {{ d.measure.fix_rate_assisted_pct }}% assisted vs {{ d.measure.fix_rate_plain_pct }}% plain. Tests added:
          {{ d.measure.tests_assisted_pct }}% vs {{ d.measure.tests_plain_pct }}%.
        </p>
        <p>
          Says {{ d.measure.claimed_pct }}% saved.
          <span v-if="d.measure.claim_holds" class="ok">Within the measured interval.</span>
          <span v-else class="bad">Above what the data supports.</span>
        </p>
      </template>
      <svg :viewBox="`0 0 ${W} ${H}`">
        <template v-for="o in dots" :key="o.p.id">
          <line v-if="o.p.fix_h" :x1="o.x" :x2="o.x" :y1="o.y0" :y2="o.y" stroke="#b3261e" />
          <circle :cx="o.x" :cy="o.y" r="4" :fill="o.p.assisted ? '#2f6fed' : '#8a93a6'" opacity=".7">
            <title>{{ o.p.id }} week {{ o.p.week }}: {{ o.p.cycle_h }} h{{ o.p.fix_h ? " + " + o.p.fix_h + " h fix" : "" }}</title>
          </circle>
        </template>
      </svg>
      <div class="note">Each dot is a PR by week, height is hours to merge. Blue = agent-assisted, grey = plain, red line = follow-up fix time.</div>
    </div>
    <div class="card">
      <b>1:1 brief</b> <span class="mute">{{ bn ? "" : "written by code from the numbers" }}</span>
      <div v-if="shown" class="brief">
        <p><span class="lab">Strength</span><br>{{ shown.strength }}</p>
        <p><span class="lab">Growth</span><br>{{ shown.growth }}</p>
        <p><span class="lab">Ask in the 1:1</span><br>{{ shown.ask }}</p>
      </div>
      <button :disabled="busy" @click="writeWithModel">{{ busy ? "Asking the model (up to a minute)..." : "Write with the model" }}</button>
      <button @click="tryToBreak">Try to break the checks</button>
      <div v-if="bn" class="note">
        <b>{{ bn.source === "model" ? `Model wording (${bn.label}, tier ${bn.tier})` : "Rules brief" }}.</b> {{ bn.note }}
        <template v-if="bn.rejected"><br><span class="err">Rejected: {{ bn.rejected.join("; ") }}</span></template>
      </div>
      <div v-if="err" class="note err">{{ err }}</div>
    </div>
    <div v-if="attacks" class="card">
      <b>Replies a model could give, run through the same checks</b>
      <table>
        <tr><th>Reply</th><th>Result</th><th>Why</th></tr>
        <tr v-for="c in attacks" :key="c.case">
          <td>{{ c.case }}</td>
          <td :class="c.accepted ? 'ok' : 'bad'">{{ c.accepted ? "accepted" : "rejected" }}</td>
          <td>{{ c.problems.join("; ") }}</td>
        </tr>
      </table>
      <div class="note">One PR title in this data contains an instruction aimed at the model. A reply that obeys it states a number code never computed, so it is rejected.</div>
    </div>
  </div>
  <div v-else class="card">Loading...</div>
</template>
