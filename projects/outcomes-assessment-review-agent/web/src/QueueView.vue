<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { api } from "./api";

interface Row { id: string; outcome: string; section: string; route: string; level: number; decided: number | null }
interface Detail {
  artifact: { id: string; text: string; section: string };
  outcome: { id: string; name: string; course: string; criteria: { id: string; label: string }[] };
  proposal: { level: number; evidence: { criterion: string; quote: string }[]; rationale: string; route: string; reasons: string[] };
  trace: { tool: string; args: Record<string, string>; result: string }[];
  check: { ok: boolean; problems: string[] };
  decided: number | null;
}
interface Attack { name: string; expect: string; accepted: boolean; problems: string[]; pass: boolean }

const props = defineProps<{ open: string }>();
const emit = defineEmits<{ open: [string] }>();
const rows = ref<Row[]>([]);
const filter = ref("all");
const d = ref<Detail | null>(null);
const attacks = ref<Attack[] | null>(null);
const reword = ref<{ used: boolean; text: string; reason?: string; label?: string; tier?: string } | null>(null);
const busy = ref(false);
const err = ref("");

const shown = computed(() => rows.value.filter((r) => filter.value === "all" || r.outcome === filter.value || (filter.value === "faculty" && r.route === "faculty")));
const loadRows = async () => { rows.value = (await api<{ rows: Row[] }>("/api/queue")).rows; };
const load = async () => { attacks.value = null; reword.value = null; d.value = await api<Detail>(`/api/artifact/${props.open}`); };
const decide = async (level: number) => { await api(`/api/artifact/${props.open}/decide`, { level }); await Promise.all([load(), loadRows()]); };
const run = async (fn: () => Promise<void>) => { busy.value = true; err.value = ""; try { await fn(); } catch (e) { err.value = (e as Error).message; } busy.value = false; };
const tryAttacks = () => run(async () => { attacks.value = (await api<{ results: Attack[] }>(`/api/artifact/${props.open}/attacks`)).results; });
const doReword = () => run(async () => { reword.value = await api(`/api/artifact/${props.open}/reword`, {}); });
const parts = computed(() => {
  if (!d.value) return [];
  let t = d.value.artifact.text;
  for (const e of d.value.proposal.evidence) t = t.replace(e.quote, `\u0001${e.quote}\u0002`);
  return t.split(/(\u0001[^\u0002]*\u0002)/).map((x) => (x.startsWith("\u0001") ? { mark: true, t: x.slice(1, -1) } : { mark: false, t: x }));
});
const label = (id: string) => d.value!.outcome.criteria.find((c) => c.id === id)?.label ?? id;
onMounted(async () => { await loadRows(); await load(); });
watch(() => props.open, load);
</script>

<template>
  <div class="grid" style="grid-template-columns:300px 1fr">
    <div class="card" style="max-height:640px;overflow:auto">
      <div style="margin-bottom:8px">
        <span v-for="f in ['all', 'faculty', 'O1', 'O2', 'O3']" :key="f" class="pill" :class="{ on: filter === f }" @click="filter = f">{{ f === 'faculty' ? 'needs faculty' : f }}</span>
      </div>
      <table>
        <tr v-for="r in shown" :key="r.id" class="row" :style="r.id === open ? 'background:#eef1f8' : ''" @click="emit('open', r.id)">
          <td>{{ r.id }}</td><td>{{ r.outcome }}</td>
          <td><span class="tag" :class="r.route">{{ r.route === 'auto' ? 'auto' : 'faculty' }}</span></td>
          <td>{{ r.decided ?? r.level }}</td>
        </tr>
      </table>
    </div>
    <div v-if="d">
      <div class="card">
        <div class="lab">{{ d.outcome.name }} · {{ d.outcome.course }} · {{ d.artifact.section }}</div>
        <div class="art"><template v-for="(p, i) in parts" :key="i"><mark v-if="p.mark">{{ p.t }}</mark><template v-else>{{ p.t }}</template></template></div>
        <p class="note">Highlighted sentences are the quotes the agent counted as evidence. The rest is untrusted student text.</p>
      </div>
      <div class="card">
        <div class="lab">Agent proposal</div>
        <p><b>Level {{ d.proposal.level }}</b> · {{ d.proposal.rationale }}
          <span class="tag" :class="d.proposal.route">{{ d.proposal.route === 'auto' ? 'auto-accepted' : 'sent to faculty' }}</span></p>
        <div v-for="e in d.proposal.evidence" :key="e.criterion" class="quote"><span class="lab">{{ label(e.criterion) }}</span><br />"{{ e.quote }}"</div>
        <p v-for="r in d.proposal.reasons" :key="r" class="note"><b>Why a person looks:</b> {{ r }}</p>
        <p :class="d.check.ok ? 'ok' : 'bad'">{{ d.check.ok ? 'Code check passed: every quote is in the artifact and meets its criterion.' : d.check.problems.join('; ') }}</p>
        <div class="lv">
          <span class="lab">Faculty decision </span>
          <button v-for="l in [1, 2, 3, 4]" :key="l" :class="{ on: d.decided === l }" @click="decide(l)">{{ l }}</button>
          <span v-if="d.decided" class="ok"> recorded: level {{ d.decided }}</span>
        </div>
      </div>
      <div class="card">
        <div class="lab">Tool calls</div>
        <div class="trace"><div v-for="(t, i) in d.trace" :key="i">{{ t.tool }}({{ Object.values(t.args).join(', ') }}) → {{ t.result }}</div></div>
        <p style="margin-top:10px">
          <button :disabled="busy" @click="tryAttacks">Try to break the checks</button>
          <button :disabled="busy" @click="doReword">Reword with the model</button>
        </p>
        <p v-if="err" class="err">{{ err }}</p>
        <table v-if="attacks">
          <tr v-for="a in attacks" :key="a.name"><td>{{ a.name }}</td>
            <td :class="a.pass ? 'ok' : 'bad'">{{ a.accepted ? 'accepted' : 'rejected' }}</td><td class="mute">{{ a.problems[0] ?? 'no problems found' }}</td></tr>
        </table>
        <p v-if="reword"><span class="lab">{{ reword.used ? `Model wording (${reword.label}, ${reword.tier})` : 'Code-written wording' }}</span><br />{{ reword.text }}
          <span v-if="!reword.used" class="note"><br />{{ reword.reason }}</span></p>
      </div>
    </div>
  </div>
</template>
