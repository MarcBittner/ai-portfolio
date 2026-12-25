<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from "vue";
import { ApiError, call, type Case, type DeskData, type NextCheck, type Pay } from "./api";
import { action, answer, headline, KIND, money, source, STATUS } from "./words";

const desk = ref<DeskData | null>(null);
const id = ref(0), assume = ref<string[]>([]), error = ref(""), busy = ref(false);
const seen = ref<Case | null>(null); // the open case under the what-if
const asking = ref<NextCheck | null>(null), who = ref(""), result = ref("confirmed"), bankName = ref("");
const routing = ref(""), number = ref(""), paid = ref<{ release: boolean; reason: string; account: string } | null>(null);
const payError = ref("");
const own = ref(""), ownError = ref(""), news = ref("");
const top = ref<HTMLElement | null>(null), whatIf = ref<HTMLElement | null>(null);

const open = computed(() => desk.value?.cases.find((c) => c.id === id.value) ?? null);
const shown = computed(() => (assume.value.length && seen.value?.id === id.value ? seen.value : open.value));
const label = (key: string) => open.value?.channels.find((c) => c.key === key)?.label ?? key;
const standing = computed(() => {
  const left = shown.value!.checks.filter((c) => c.counts && !c.fallen).map((c) => c.counts);
  return { owner: left.includes("owner"), signer: left.includes("signer") };
});

// The open case survives a reload and the way back from the payee's form.
watch(id, (now) => { try { sessionStorage.setItem("case", String(now)); } catch { /* storage is off */ } });
function lastCase(): number { try { return Number(sessionStorage.getItem("case")); } catch { return 0; } }
async function load(keep = id.value || lastCase()) {
  desk.value = await call<DeskData>("/api/desk");
  own.value ||= desk.value.own;
  id.value = desk.value.cases.some((c) => c.id === keep) ? keep : desk.value.cases[0].id;
}
async function guard(work: () => Promise<void>, where = error) {
  if (busy.value) return;
  busy.value = true; where.value = "";
  try { await work(); } catch (e) {
    where.value = (e as Error).message;
    if (e instanceof ApiError && [404, 409, 403].includes(e.status)) {
      news.value = ""; assume.value = []; asking.value = null; paid.value = null;
      await load().catch(() => {});
    }
  }
  busy.value = false;
}
function pick(next: number) {
  id.value = next; assume.value = []; asking.value = null; paid.value = null; error.value = ""; payError.value = ""; news.value = ""; routing.value = ""; number.value = "";
}
async function showFall(key: string) {
  if (!assume.value.includes(key)) void toggle(key);
  whatIf.value?.scrollIntoView({ behavior: "smooth", block: "start" });
}
function fill(pay: Pay) { routing.value = pay.routing; number.value = pay.number; paid.value = null; }
let turn = 0;
async function toggle(key: string) {
  assume.value = assume.value.includes(key) ? assume.value.filter((k) => k !== key) : [...assume.value, key];
  const mine = ++turn;
  if (!assume.value.length) return;
  try {
    const next = await call<Case>(`/api/cases/${id.value}?assume=${assume.value.map(encodeURIComponent).join(",")}`);
    if (mine === turn) seen.value = next;
  } catch (e) { if (mine === turn) { error.value = (e as Error).message; assume.value = []; await load().catch(() => {}); } }
}
async function settle(next: Case) {
  assume.value = []; asking.value = null; paid.value = null;
  await load(next.id);
  const last = next.checks.at(-1);
  news.value = last ? `${label(last.channel)}. ${answer(last)}. ${last.detail}` : "";
  await nextTick();
  top.value?.scrollIntoView({ behavior: "smooth", block: "start" });
}
function run(o: NextCheck) {
  if (open.value!.scripted) return guard(async () => settle(await call<Case>(`/api/cases/${id.value}/check`, { version: open.value!.version, kind: o.kind, channel: o.channel })));
  asking.value = o; who.value = open.value!.signers[0] ?? ""; result.value = "confirmed"; bankName.value = "";
}
const record = () => guard(async () => {
  const o = asking.value!;
  const reply = o.kind === "name" ? { bank_name: bankName.value } : { result: result.value, speaker: who.value };
  await settle(await call<Case>(`/api/cases/${id.value}/check`, { version: open.value!.version, kind: o.kind, channel: o.channel, answer: reply }));
});
const link = () => guard(async () => { await call<Case>(`/api/cases/${id.value}/link`, { version: open.value!.version }); await load(); });
const release = () => guard(async () => {
  paid.value = null;
  paid.value = await call("/api/release", { case: id.value, routing: routing.value, number: number.value });
  await load();
}, payError);
const add = () => guard(async () => settle(await call<Case>("/api/cases", { text: own.value })).then(() => { news.value = "Your case is on the desk."; }), ownError);
const reset = () => guard(async () => { await call("/api/reset", {}); await load(0); pick(id.value); own.value = desk.value!.own; ownError.value = ""; scrollTo({ top: 0, behavior: "smooth" }); });

onMounted(() => guard(() => load()));
</script>

<template>
  <header>
    <p class="eyebrow">For the reviewer who decides before money goes to a new bank account</p>
    <h1>A payee sent new bank details. Could one thief have faked every proof on file?</h1>
  </header>
  <p v-if="error" class="error top" role="alert">{{ error }} <button v-if="!desk" type="button" @click="guard(() => load())">Try again</button></p>
  <p v-if="!desk && !error" class="loading">Opening the desk...</p>
  <div v-if="desk && open && shown" class="layout">
    <nav aria-label="Cases">
      <h2>Waiting for a decision</h2>
      <button v-for="c in desk.cases" :key="c.id" type="button" class="case" :aria-pressed="c.id === id" @click="pick(c.id)">
        <b>{{ c.payee }}</b><span>{{ money(c.amount) }}</span><span class="pill" :class="c.status">{{ STATUS[c.status] }}</span>
      </button>
    </nav>
    <main ref="top" class="work">
      <section class="verdict" :class="open.status" aria-live="polite">
        <p class="pill" :class="open.status">{{ STATUS[open.status] }}</p>
        <h2>{{ headline(open) }}</h2>
        <p>{{ open.reason }}</p>
        <p v-if="news" class="news">{{ news }}</p>
        <button v-if="open.status === 'hold' && open.takeovers?.length === 1" type="button" @click="showFall(open.takeovers[0])">Show what this thief could have faked</button>
        <p class="hint">{{ open.payee }}, {{ money(open.amount) }} to {{ open.account }}. May sign: {{ open.signers.join(", ") }}. {{ open.story }}</p>
      </section>

      <section ref="whatIf" class="panel">
        <h2>What if a thief holds...</h2>
        <p class="hint">Press a channel. Contacts changed through it in the last {{ desk.recent_days }} days go with it.</p>
        <div class="channels">
          <template v-for="c in open.channels" :key="c.key">
            <button v-if="!c.fixed" type="button" class="channel" :aria-pressed="assume.includes(c.key)"
              :class="{ held: assume.length && shown.controlled.includes(c.key) }" @click="toggle(c.key)">
              <b>{{ c.label }}</b><small>{{ source(c.set_by, c.set_days_ago, c.recent, desk.recent_days) }}</small>
            </button>
          </template>
        </div>
        <p v-if="assume.length" class="proofs" role="status">
          <span :class="standing.owner ? 'good' : 'bad'">{{ standing.owner ? "Still proven" : "Not proven" }}: the account belongs to the payee.</span>
          <span :class="standing.signer ? 'good' : 'bad'">{{ standing.signer ? "Still proven" : "Not proven" }}: a signer confirmed this account.</span>
        </p>
        <h3>Answers on file</h3>
        <div class="scroll">
          <table>
            <thead><tr><th>Check</th><th>Through</th><th>Answer</th><th>What it is worth</th></tr></thead>
            <tbody>
              <tr v-for="(c, i) in shown.checks" :key="i" :class="{ fallen: c.fallen }">
                <td>{{ KIND[c.kind] }}</td><td>{{ c.channel }}</td>
                <td><s v-if="c.fallen">{{ answer(c) }}</s><template v-else>{{ answer(c) }}</template><small>{{ c.detail }}</small></td>
                <td>{{ c.fallen ? "The thief could have sent this." : c.note }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section v-if="open.status === 'hold'" class="panel">
        <h2>What to check next</h2>
        <ul class="next">
          <li v-for="o in open.next" :key="o.kind + o.channel">
            <button type="button" :class="{ quiet: !o.helps }" :disabled="busy" @click="run(o)">{{ action(o, open.checks) }}</button>
            <span>{{ o.why }}</span>
          </li>
        </ul>
        <p v-if="open.shared">Ask both payees whose account this is, through contacts that have not changed. The case stays on hold while both have it on file.</p>
        <p v-else-if="!open.next.some((o) => o.helps)">No check left here can settle this. Find one more contact, such as the number in the signed contract, add it to the text under Judge your own case, and judge it there.</p>
        <p v-if="open.next.length" class="hint">{{ open.scripted ? "In this sample case the other side's answers are written in advance." : "Press a check, then enter what the other side answered." }}</p>
        <form v-if="asking" class="row" @submit.prevent="record">
          <label v-if="asking.kind === 'name'">Name the bank returned <input v-model="bankName" maxlength="120"></label>
          <template v-else>
            <label>Who answered <input v-model="who" maxlength="80"></label>
            <label>Answer <select v-model="result"><option value="confirmed">confirmed this account</option><option value="denied">said no</option><option>no answer</option></select></label>
          </template>
          <button :disabled="busy">Record the answer</button>
        </form>
      </section>

      <section class="panel">
        <h2>Last look before the payment goes</h2>
        <p class="hint">Compare the account in the payment file with this case as it stands now.</p>
        <div class="row">
          <button type="button" class="quiet" @click="fill(open.pay.new)">Fill in the new account</button>
          <button v-if="open.pay.old" type="button" class="quiet" @click="fill(open.pay.old)">Fill in the account before the change</button>
        </div>
        <form class="row" @submit.prevent="release">
          <label>Routing number <input v-model="routing" inputmode="numeric" maxlength="20" placeholder="empty for an IBAN"></label>
          <label>Account number or IBAN <input v-model="number" maxlength="50"></label>
          <button :disabled="busy">May this be paid?</button>
        </form>
        <p v-if="payError" class="error" role="alert">{{ payError }}</p>
        <p v-if="paid" :class="paid.release ? 'okbox' : 'error'" role="status"><b>{{ paid.release ? "Release." : "Hold." }}</b> {{ paid.reason }}</p>
        <h3>The payee's form</h3>
        <p v-if="open.link"><a :href="open.link">Open the payee's form</a> <span class="hint">The link works once. A different account sent through it takes earlier answers away. This demo does not send mail.</span></p>
        <button type="button" class="quiet" :disabled="busy" @click="link">{{ open.link ? "Make another link" : "Make a link for the payee" }}</button>
      </section>

      <details class="panel">
        <summary>History of this case</summary>
        <ul><li v-for="(e, i) in open.events" :key="i">{{ new Date(e.at).toLocaleTimeString() }}: {{ e.text }}</li></ul>
      </details>

      <section class="panel">
        <h2>Judge your own case</h2>
        <p class="hint">One fact on a line. A channel line has a key, a name, and if the contact was changed: through which channel and how many days ago. Do not enter real bank details.</p>
        <textarea v-model="own" rows="12" spellcheck="false" aria-label="Your own case as text"></textarea>
        <p v-if="ownError" class="error" role="alert">{{ ownError }}</p>
        <div class="row">
          <button type="button" :disabled="busy" @click="add">Judge this case</button>
          <button type="button" class="quiet" :disabled="busy" @click="reset">Reset sample data</button>
        </div>
      </section>
      <details class="panel">
        <summary>Ask from your payment system</summary>
        <p class="hint">The same last look as an API. This key opens only your copy of the desk.</p>
        <pre class="scroll">POST /api/v1/release
Authorization: Bearer {{ desk.api_key }}
Content-Type: application/json

{"case": {{ open.id }}, "routing": "{{ open.pay.new.routing }}", "number": "{{ open.pay.new.number }}"}</pre>
      </details>
    </main>
  </div>
  <footer>The payees, people, accounts and answers are invented. No money moves.</footer>
</template>
