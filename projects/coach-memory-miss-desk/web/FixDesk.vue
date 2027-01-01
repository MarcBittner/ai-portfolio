<script setup lang="ts">
import { computed, nextTick, ref, watch } from "vue";
import { firstFault } from "../src/diagnose.ts";
import { gainLose, splitSize } from "../src/gate.ts";
import type { Fate, Policy, Step } from "../src/types.ts";
import {
  api, ApiError, day, draft, FADE, livePolicy, notice, refresh, samePolicy, state, STEPS, stepName, take, UPDATE, WRITE,
  type ReplayResult, type Reply, type State, type Trace,
} from "./store.ts";

const props = defineProps<{ caseId: string }>();
const emit = defineEmits<{ open: [id: string] }>();

const trace = ref<Trace | null>(null);
const reply = ref<Reply | null>(null);
const replay = ref<ReplayResult | null>(null);
const said = ref("");
const error = ref("");
const busy = ref("");
const maxGrowth = ref(25);
const result = ref<HTMLElement | null>(null);
draft.policy ??= { ...livePolicy.value! };
const policy = computed(() => draft.policy!);
const isLive = computed(() => samePolicy(policy.value, livePolicy.value));
const stale = computed(() => !!replay.value && (!samePolicy(replay.value.policy, policy.value) || replay.value.maxGrowth !== maxGrowth.value
  || replay.value.live !== state.value!.live || replay.value.suite !== state.value!.suite));
const canRollBack = computed(() => state.value!.releases.find((r) => r.n === state.value!.live)?.prev != null);

let turn = 0;
async function look() {
  const mine = ++turn;
  reply.value = null;
  try {
    const t = await api<Trace>("POST", "/api/trace", { caseId: props.caseId, policy: policy.value });
    if (mine === turn) {
      trace.value = t;
      error.value = "";
    }
  } catch (e) {
    if (mine !== turn) return;
    error.value = (e as Error).message;
    if (e instanceof ApiError && e.status === 404) emit("open", state.value!.cases.find((c) => !c.own)!.id);
  }
}
watch([() => props.caseId, () => ({ ...policy.value })], look, { immediate: true, deep: true });
watch(() => props.caseId, () => (said.value = ""));

async function act(name: string, work: () => Promise<void>) {
  if (busy.value) return;
  busy.value = name;
  error.value = "";
  try {
    await work();
  } catch (e) {
    error.value = (e as Error).message;
    if (e instanceof ApiError && e.more.stale) await refresh().catch(() => undefined);
  } finally {
    busy.value = "";
  }
}
function set(p: Partial<Policy>) {
  draft.policy = { ...policy.value, ...p };
  said.value = "";
}
const quickFix = () => {
  draft.policy = { ...livePolicy.value!, fadeDays: 60 };
  said.value = "Quick fix set: a note counts half after 60 days. Look at the steps, then replay it on every message.";
};
const mendIt = () => act("mend", async () => {
  // A miss that the settings under test hide already is mended from the live ones, where it is wrong.
  const from = trace.value?.ok ? livePolicy.value! : policy.value;
  const m = await api<{ policy: Policy; solved: boolean; left: { why: string }[] }>("POST", "/api/mend", { caseId: props.caseId, policy: from });
  const names = changes(from, m.policy);
  draft.policy = m.policy;
  said.value = m.solved
    ? names.length ? `This message comes right with: ${names.join("; ")}. Now see what it does to everybody else.` : "This message is already right with these settings."
    : `No setting puts this right. ${m.left.map((l) => l.why).join(" ")} The writing rules themselves need work.`;
});
function changes(a: Policy, b: Policy): string[] {
  const out: string[] = [];
  if (a.write !== b.write) out.push(`Write: ${WRITE[b.write]}`);
  if (a.update !== b.update) out.push(`Update: ${UPDATE[b.update]}`);
  if (a.fadeDays !== b.fadeDays) out.push(`Find: ${FADE[b.fadeDays] ?? `half weight after ${b.fadeDays} days`}`);
  if (a.notes !== b.notes) out.push(`Find: ${b.notes} notes per reply`);
  if (a.healthFirst !== b.healthFirst) out.push(`Fit: health notes first ${b.healthFirst ? "on" : "off"}`);
  if (a.room !== b.room) out.push(`Fit: room for ${b.room} tokens`);
  return out;
}
const runReplay = () => act("replay", async () => {
  replay.value = await api<ReplayResult>("POST", "/api/replay", { policy: policy.value, maxGrowth: maxGrowth.value });
  await nextTick();
  result.value?.scrollIntoView({ behavior: "smooth", block: "start" });
});
const askCoach = () => act("ask", async () => {
  const mine = turn;
  const r = await api<Reply>("POST", "/api/reply", { caseId: props.caseId, policy: policy.value });
  if (mine === turn) reply.value = r; // otherwise another message or setting is on the screen by now
});
const release = (anyway: boolean) => act("release", async () => {
  const r = replay.value!;
  take(await api<State>("POST", "/api/release", { policy: r.policy, maxGrowth: r.maxGrowth, live: r.live, suite: r.suite, anyway }));
  replay.value = null;
  said.value = "";
  notice.value = `Version ${state.value!.live} is live. The coach now answers every member with these settings.`;
  window.scrollTo({ top: 0, behavior: "smooth" });
});
const rollBack = () => act("rollback", async () => {
  take(await api<State>("POST", "/api/rollback", { live: state.value!.live, suite: state.value!.suite }));
  draft.policy = { ...livePolicy.value! };
  replay.value = null;
  said.value = "";
  notice.value = `${state.value!.releases[0]!.note}. It is live as version ${state.value!.live}.`;
});

const faults = (step: Step) => (trace.value?.findings ?? []).flatMap((f) => f.faults.map((x, i) => ({ ...x, second: i > 0 }))).filter((f) => f.step === step);
const brokeAt = computed(() => firstFault(trace.value?.findings ?? [])?.step ?? null);
const count = (...fates: Fate[]) => trace.value!.rows.filter((r) => fates.includes(r.fate)).length;
const counts = computed<Record<Step, string>>(() => {
  const all = trace.value!.rows.length;
  const written = all - count("nothing", "unwritten");
  const closed = count("closed");
  const limited = count("limited");
  const limits = trace.value!.rows.filter((r) => r.kind === "limit" && r.kept).length;
  const open = written - closed - limited - limits;
  const used = trace.value!.tokens;
  return {
    write: `${written} of ${all} lines written down`,
    update: `${closed} closed, ${limited} kept out by a limit`,
    find: `${count("cut", "in")} of ${open} open notes picked`,
    fit: `${count("in")} in the prompt, ${used} of ${policy.value.room} tokens`,
  };
});
const row = (id: string | undefined) => trace.value?.rows.find((r) => r.lineId === id);
const FATE: Record<Fate, string> = { nothing: "Not written down: no rule saw a note", unwritten: "Not written down", closed: "Closed by a later note", limited: "Kept out by a limit", unranked: "Not picked", cut: "Picked, no room left", in: "In the prompt" };
const fixedList = computed(() => replay.value?.cases.filter((c) => !c.was && c.now) ?? []);
const brokenList = computed(() => replay.value?.cases.filter((c) => c.was && !c.now).sort((a, b) => Number(b.serious) - Number(a.serious)) ?? []);
const rightNow = computed(() => replay.value?.cases.filter((c) => c.now).length ?? 0);
const rightBefore = computed(() => replay.value?.cases.filter((c) => c.was).length ?? 0);
const VERDICT = { release: "Ready to release", hold: "Hold: do not release", thin: "Too little evidence" };
const groups = computed(() => [
  { name: "Wrong today", list: state.value!.cases.filter((c) => !c.right) },
  { name: "Right today", list: state.value!.cases.filter((c) => c.right) },
].filter((g) => g.list.length));

const weekly = ref(3000);
const today = ref(4);
const target = ref(3);
const perSide = computed(() => splitSize(today.value / 100, target.value / 100));
const weeks = computed(() => Math.ceil((2 * perSide.value) / weekly.value));
const splitOk = computed(() => Number.isFinite(perSide.value));
</script>

<template>
  <section class="intro">
    <h1 v-if="trace && !trace.ok">The coach got {{ trace.case.member }} wrong. Its memory broke at <em class="bad">{{ stepName(brokeAt) }}</em>.</h1>
    <h1 v-else-if="trace">With {{ isLive ? "the live" : "these" }} settings the coach gets {{ trace.case.member }} <em class="good">right</em>.</h1>
    <h1 v-else>Reading the conversation…</h1>
    <p>
      For the engineer who owns an AI coach. Four steps decide which past words reach a reply. Pick a complaint, see the step that
      failed, try a fix, and replay it on {{ state!.cases.length }} past messages before members get it.
    </p>
  </section>

  <p v-if="error" class="error" role="alert">{{ error }} <button @click="look">Look again</button></p>

  <section v-if="trace" class="what">
    <div>
      <label>Member message
        <select :value="caseId" @change="emit('open', ($event.target as HTMLSelectElement).value)">
          <optgroup v-for="g in groups" :key="g.name" :label="g.name">
            <option v-for="c in g.list" :key="c.id" :value="c.id">{{ c.member }}: {{ c.title }}</option>
          </optgroup>
        </select>
      </label>
      <p class="bubble member"><small>{{ trace.case.member }} wrote on {{ day(trace.case.asked) }}</small>{{ trace.case.message }}</p>
      <p class="bubble coach" :class="{ wrong: !trace.ok }">
        <small>{{ reply ? reply.label : "Rule-based coach, no model" }}, {{ isLive ? "live settings" : "new settings" }}</small>{{ reply ? reply.text : trace.reply }}
      </p>
      <p class="row">
        <button class="quiet" :disabled="!!busy" @click="askCoach">{{ busy === "ask" ? "Asking…" : "Ask the coach again" }}</button>
        <span v-if="reply" class="small">{{ reply.note }}</span>
        <span v-else class="small">{{ state!.model ? "Sends these notes to the language model and checks its answer." : "No model is connected here, so rules answer." }}</span>
      </p>
      <ul v-if="reply" class="checks">
        <li v-for="c in reply.checks" :key="c.lineId" :class="c.ok ? 'good' : 'bad'">
          {{ c.want === "need" ? "Uses what it must know" : "Leaves out what must not come up" }}:
          {{ c.ok ? "yes" : c.blame === "notes" ? "no, because of the notes it was given" : "no" }}<template v-if="c.said.length"> (words found: {{ c.said.join(", ") }})</template>
        </li>
      </ul>
    </div>
    <div>
      <h2>What {{ trace.case.member }} had told the coach</h2>
      <ul class="lines">
        <li v-for="f in trace.findings" :key="f.lineId" :class="f.ok ? 'ok' : 'miss'">
          <span class="tag" :class="f.want">{{ f.want === "need" ? "Coach must know" : "Must not come up" }}</span>
          <span class="date">{{ day(row(f.lineId)!.saidOn) }}</span>
          <q>{{ row(f.lineId)!.text }}</q>
          <span v-if="f.because && row(f.because)" class="because">because on {{ day(row(f.because)!.saidOn) }}: <q>{{ row(f.because)!.text }}</q></span>
          <strong>{{ f.ok ? "Right" : "Wrong" }}: {{ FATE[row(f.lineId)!.fate].toLowerCase() }}</strong>
        </li>
      </ul>
    </div>
  </section>

  <section v-if="trace" class="steps" aria-label="The four memory steps">
    <article v-for="(s, i) in STEPS" :key="s.id" :class="{ broke: faults(s.id).length }">
      <h3><span>{{ i + 1 }}</span>{{ s.name }}</h3>
      <p class="does">{{ s.does }}</p>
      <p class="count">{{ counts[s.id] }}</p>
      <div class="set">
        <template v-if="s.id === 'write'">
          <label>What is written down
            <select :value="policy.write" @change="set({ write: ($event.target as HTMLSelectElement).value as Policy['write'] })">
              <option v-for="(name, k) in WRITE" :key="k" :value="k">{{ name }}</option>
            </select>
          </label>
        </template>
        <template v-else-if="s.id === 'update'">
          <label>When the subject comes up again
            <select :value="policy.update" @change="set({ update: ($event.target as HTMLSelectElement).value as Policy['update'] })">
              <option v-for="(name, k) in UPDATE" :key="k" :value="k">{{ name }}</option>
            </select>
          </label>
        </template>
        <template v-else-if="s.id === 'find'">
          <label>Older notes
            <select :value="policy.fadeDays" @change="set({ fadeDays: Number(($event.target as HTMLSelectElement).value) })">
              <option v-for="d in [0, 365, 180, 60]" :key="d" :value="d">{{ FADE[d] }}</option>
            </select>
          </label>
          <label>Notes per reply
            <select :value="policy.notes" @change="set({ notes: Number(($event.target as HTMLSelectElement).value) })">
              <option v-for="n in 10" :key="n" :value="n">{{ n }}</option>
            </select>
          </label>
        </template>
        <template v-else>
          <label>Room for notes
            <select :value="policy.room" @change="set({ room: Number(($event.target as HTMLSelectElement).value) })">
              <option v-for="n in 20" :key="n" :value="n * 20">{{ n * 20 }} tokens</option>
            </select>
          </label>
          <label class="check"><input type="checkbox" :checked="policy.healthFirst" @change="set({ healthFirst: ($event.target as HTMLInputElement).checked })" /> Health notes first</label>
        </template>
      </div>
      <p v-for="f in faults(s.id)" :key="f.lineId + f.second" class="fault"><b>{{ f.second ? "And then here" : "Broke here" }}.</b> {{ f.why }}</p>
    </article>
  </section>

  <section v-if="trace" class="actions">
    <button :disabled="!!busy" @click="quickFix">Quick fix: fade old notes</button>
    <button :disabled="!!busy" @click="mendIt">{{ busy === "mend" ? "Trying settings…" : "Mend this miss" }}</button>
    <button class="main" :disabled="!!busy || isLive" @click="runReplay">{{ busy === "replay" ? "Replaying…" : `Replay on all ${state!.cases.length} messages` }}</button>
    <button v-if="!isLive" class="quiet" :disabled="!!busy" @click="draft.policy = { ...livePolicy! }; said = ''">Back to live settings</button>
    <p class="said" role="status">{{ said || (isLive ? (trace.ok ? "These are the live settings, and this message is right. Pick a message that is wrong today, or change a setting."
      : "Start here: press one of the two fixes, then replay it on every member.") : `Not live yet: ${changes(livePolicy!, policy).join("; ")}.`) }}</p>
  </section>

  <section v-if="replay" ref="result" class="result" :class="replay.decision.verdict">
    <p v-if="stale" class="notice">Settings, limits or the test set changed since this replay. Replay again before you decide.</p>
    <h2>{{ VERDICT[replay.decision.verdict] }}</h2>
    <p class="tested">Tested: {{ changes(state!.releases.find((r) => r.n === replay!.live)?.policy ?? replay.policy, replay.policy).join("; ") || "no change" }}</p>
    <ul v-if="replay.decision.reasons.length" class="reasons"><li v-for="r in replay.decision.reasons" :key="r.rule">{{ r.text }}</li></ul>
    <p v-else>
      {{ gainLose(replay.decision.better.length, replay.decision.worse.length) }}<template v-if="replay.decision.worse.length"> ({{ replay.decision.worse.join(", ") }})</template>.
      Coin tosses do that well {{ (replay.decision.chance * 100).toFixed(1) }}% of the time; the limit is 5%.
    </p>
    <p class="numbers">
      <span><b>{{ rightBefore }} → {{ rightNow }}</b> of {{ replay.cases.length }} messages right</span>
      <span><b>{{ replay.decision.tokensWas.toFixed(1) }} → {{ replay.decision.tokensNow.toFixed(1) }}</b> note tokens per reply</span>
      <label>Most extra prompt text, %
        <input v-model.number="maxGrowth" type="number" min="0" max="500" step="1" />
      </label>
    </p>
    <div class="sides">
      <div>
        <h3 class="bad">Goes wrong ({{ brokenList.length }})</h3>
        <p v-if="!brokenList.length" class="small">Nobody who is answered right today.</p>
        <ul>
          <li v-for="c in brokenList" :key="c.id">
            <button class="link" @click="emit('open', c.id)">{{ c.member }}: {{ c.title }}</button><span v-if="c.serious" class="tag ban">Serious</span>
            <small>{{ stepName(c.step) }}. {{ c.why }}</small>
          </li>
        </ul>
      </div>
      <div>
        <h3 class="good">Comes right ({{ fixedList.length }})</h3>
        <p v-if="!fixedList.length" class="small">Nobody.</p>
        <ul>
          <li v-for="c in fixedList" :key="c.id">
            <button class="link" @click="emit('open', c.id)">{{ c.member }}: {{ c.title }}</button><span v-if="c.serious" class="tag ban">Serious</span>
          </li>
        </ul>
      </div>
    </div>
    <p v-if="replay.decision.stillSerious.length" class="small">
      Still wrong, and serious: {{ replay.cases.filter((c) => replay!.decision.stillSerious.includes(c.id)).map((c) => c.member).join(", ") }}. This change does not put them right.
    </p>
    <template v-if="replay.decision.verdict !== 'hold' && !stale">
      <p class="row">
        <button v-if="replay.decision.verdict === 'release'" class="main" :disabled="!!busy" @click="release(false)">Make it live</button>
        <button v-else :disabled="!!busy" @click="release(true)">Release it anyway</button>
      </p>
      <details>
        <summary>Does it help members? Plan the live split</summary>
        <p>This replay shows which notes reach the coach. Whether members are better off shows only live: give half of the replies the new version and count how often a member corrects the coach.</p>
        <p class="numbers">
          <label>Replies a week <input v-model.number="weekly" type="number" min="1" /></label>
          <label>Corrected today, % <input v-model.number="today" type="number" min="0" max="100" step="0.1" /></label>
          <label>Worth having at, % <input v-model.number="target" type="number" min="0" max="100" step="0.1" /></label>
        </p>
        <p v-if="!(weekly >= 1)">Enter at least 1 reply a week.</p>
        <p v-else-if="splitOk"><b>{{ weeks }} {{ weeks === 1 ? "week" : "weeks" }}</b>: {{ perSide.toLocaleString("en-US") }} replies on each side show that fall 4 times out of 5, with a 5% risk of a false alarm.</p>
        <p v-else>The second share must be lower than the first, and both between 0 and 100.</p>
      </details>
    </template>
  </section>

  <section v-if="trace" class="more">
    <details>
      <summary>All {{ trace.rows.length }} lines {{ trace.case.member }} said, and where each ended</summary>
      <div class="scroll">
        <table>
          <thead><tr><th>Said</th><th>Line</th><th>Written as</th><th>Subject</th><th>Score</th><th>Rank</th><th>Tokens</th><th>Ended</th></tr></thead>
          <tbody>
            <tr v-for="r in trace.rows" :key="r.lineId" :class="{ in: r.fate === 'in' }">
              <td class="nowrap">{{ day(r.saidOn) }}</td><td>{{ r.text }}</td><td>{{ r.kind ?? "nothing" }}{{ r.changes ? ", a change" : "" }}</td><td>{{ r.topic ?? "none" }}</td>
              <td :title="`${r.matched.length} of ${r.words} words match`">{{ r.score.toFixed(3) }}</td><td>{{ r.rank ?? "" }}</td><td>{{ r.tokens }}</td><td>{{ FATE[r.fate] }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p class="small">
        Score: share of the message's words found in the line, plus 0.5 when the message raises the line's subject, plus 0.1 for a goal or promise, then faded by age.
        Notes under 0.100 are not picked. The two queries behind this page took {{ trace.ms }} ms.
      </p>
    </details>
    <details>
      <summary>The text a language model gets</summary>
      <pre>{{ trace.prompt }}</pre>
    </details>
    <details :open="state!.live > 1">
      <summary>Versions ({{ state!.releases.length }})</summary>
      <ul class="versions">
        <li v-for="r in state!.releases" :key="r.n"><b>Version {{ r.n }}{{ r.n === state!.live ? " (live)" : "" }}</b> {{ r.note }}</li>
      </ul>
      <button :disabled="!!busy || !canRollBack" @click="rollBack">Roll back</button>
    </details>
  </section>
</template>
