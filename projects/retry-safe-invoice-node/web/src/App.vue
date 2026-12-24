<script setup lang="ts">
import { computed, nextTick, onMounted, reactive, ref } from "vue";
import type { Property } from "../../src/contract";
import { headline, money } from "../../src/headline";
import type { view } from "../../src/run";

type RunView = ReturnType<typeof view>;
type Day = { properties: Property[]; orders: { id: string; customer: string; amount: number; fault: string }[] };
type Note = { text: string; source: string; reason: string };
type Step = "run" | "replay" | "note" | "reset";

const HARDENED: Record<string, string> = {
  idempotencyKey: "orderId", onTimeout: "lookup", retryWait: "retryAfter", onFailure: "errorQueue",
};
const day = ref<Day>();
const loadFailed = ref(false);
const settings = reactive<Record<string, string>>({});
const run = ref<RunView>();
const note = ref<Note>();
const taxIds = reactive<Record<string, string>>({});
const busy = ref<Step | "">("");
const error = ref<{ at: Step; text: string }>();
const result = ref<HTMLElement>();

const asBuilt = () => Object.fromEntries(day.value!.properties.map((p) => [p.name, p.default]));
const stale = computed(() => !!run.value && Object.entries(run.value.settings).some(([k, v]) => settings[k] !== v));
const rows = computed(() => run.value?.orders ?? day.value?.orders.map((o) => ({ ...o, outcome: "", invoices: 0, numbers: [], log: [] })) ?? []);
const hint = (p: Property) => p.options.find((o) => o.value === settings[p.name])?.description;
const ranWith = computed(() => day.value!.properties.map((p) =>
  `${p.displayName}: ${p.options.find((o) => o.value === (run.value!.settings as Record<string, string>)[p.name])?.name}`).join(" · "));

const RESULT: Record<string, string> = {
  once: "Invoiced once", duplicated: "Billed twice", parked: "In error queue", missing: "Never invoiced",
};

async function call(at: Step, path: string, body?: unknown) {
  busy.value = at;
  error.value = undefined;
  try {
    const res = await fetch(path, {
      method: "POST", signal: AbortSignal.timeout(30_000),
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    const data = await res.json();
    if (!res.ok) error.value = { at, text: data.error };
    return { ok: res.ok, data };
  } catch {
    error.value = { at, text: "The server did not answer. Try again." };
    return { ok: false, data: {} as any };
  } finally {
    busy.value = "";
  }
}

async function showResult() {
  await nextTick();
  result.value?.scrollIntoView({ behavior: "smooth", block: "start" });
}
async function go(preset?: Record<string, string>) {
  if (preset) Object.assign(settings, preset);
  note.value = undefined;
  for (const id in taxIds) delete taxIds[id];
  const { ok, data } = await call("run", "/api/runs", { ...settings });
  if (!ok) return;
  run.value = data;
  await showResult();
}
async function replayOrder(orderId: string) {
  const { ok, data } = await call("replay", `/api/runs/${run.value!.id}/replay`, { orderId, taxId: taxIds[orderId] ?? "" });
  if (data.run) run.value = data.run;
  if (ok) await showResult();
}
async function writeNote() {
  const { ok, data } = await call("note", `/api/runs/${run.value!.id}/note`);
  if (ok) note.value = data;
}
async function reset() {
  const { ok } = await call("reset", "/api/reset", { runId: run.value?.id });
  if (!ok) return;
  run.value = undefined;
  note.value = undefined;
  for (const id in taxIds) delete taxIds[id];
  Object.assign(settings, asBuilt());
}

onMounted(async () => {
  try {
    const res = await fetch("/api/day", { signal: AbortSignal.timeout(15_000) });
    day.value = await res.json();
    Object.assign(settings, asBuilt());
  } catch {
    loadFailed.value = true;
  }
});
</script>

<template>
  <main v-if="loadFailed">
    <p class="error" role="alert">The page could not load its data. Reload to try again.</p>
  </main>
  <main v-else-if="day">
    <header>
      <p class="eyebrow">For the engineer handing over a customer workflow: paid order to ERP invoice</p>
      <h1>It passed the demo. In production, a retry bills the customer twice.</h1>
      <p>Run one day of order webhooks through the invoice node, with a late ERP answer, a resent webhook,
        a rate limit and a bad record. Every paid order must end up with exactly one invoice.</p>
      <div class="actions">
        <button :class="{ primary: !run }" :disabled="!!busy" @click="go(asBuilt())">Run the day as built</button>
        <button :class="{ primary: run?.verdict === 'unsafe' }" :disabled="!!busy" @click="go(HARDENED)">Run the day with the fixes</button>
        <button class="quiet" :disabled="!!busy" @click="reset">Reset sample data</button>
        <span v-if="busy === 'run'" role="status">Sending the day's webhooks…</span>
      </div>
      <p v-if="error?.at === 'run' || error?.at === 'reset'" class="error" role="alert">{{ error.text }}</p>
    </header>

    <div ref="result" class="result">
      <template v-if="run">
        <p class="verdict" :class="run.verdict" role="status">{{ headline(run) }}</p>
        <p class="ran">{{ ranWith }}</p>
      </template>
    </div>

    <section class="panel">
      <h2>{{ run ? "Shop orders against the ERP ledger" : "Today's paid orders and what production does to them" }}</h2>
      <div class="scroll">
        <table :class="{ ran: run }">
          <thead>
            <tr><th>Order</th><th v-if="run">Result</th><th v-if="run">ERP invoices</th><th class="num">Amount</th>
              <th>Customer</th><th>What happens in production</th></tr>
          </thead>
          <tbody>
            <tr v-for="o in rows" :key="o.id" :class="o.outcome">
              <td class="id">{{ o.id }}</td>
              <td v-if="run" class="outcome"><strong>{{ RESULT[o.outcome] }}</strong></td>
              <td v-if="run" class="numbers">{{ o.numbers.join(", ") || "none" }}</td>
              <td class="num">{{ money(o.amount) }}</td><td class="customer">{{ o.customer }}</td>
              <td class="fault">{{ o.fault }}
                <details v-if="run">
                  <summary>Execution log</summary>
                  <pre>{{ o.log.join("\n") }}</pre>
                </details>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <section v-if="run?.queue.length || error?.at === 'replay'" class="panel">
      <h2>Error queue</h2>
      <form v-for="q in run?.queue" :key="q.orderId" class="actions" @submit.prevent="replayOrder(q.orderId)">
        <span><strong>{{ q.orderId }}</strong>: {{ q.reason }}</span>
        <label v-if="q.needsTaxId">Customer tax ID <input v-model="taxIds[q.orderId]" placeholder="US-47-2210" maxlength="20" /></label>
        <button class="primary" :disabled="!!busy">Replay</button>
      </form>
      <span v-if="busy === 'replay'" role="status">Replaying…</span>
      <p v-if="error?.at === 'replay'" class="error" role="alert">{{ error.text }}</p>
    </section>

    <section class="panel">
      <h2>The workflow and the node settings</h2>
      <ol class="flow" aria-label="Workflow">
        <li><small>Trigger</small>Webhook: order.paid<span>at-least-once delivery</span></li>
        <li class="custom"><small>Custom node</small>ERP: Create Invoice<span>up to 3 tries, no idempotency header in the ERP</span></li>
        <li><small>On failure</small>{{ settings.onFailure === "errorQueue" ? "Error queue" : "Execution log only" }}<span>{{ settings.onFailure === "errorQueue" ? "keeps the input for replay" : "nothing retries it" }}</span></li>
      </ol>
      <div class="settings">
        <label v-for="p in day.properties" :key="p.name">
          {{ p.displayName }}
          <select v-model="settings[p.name]">
            <option v-for="o in p.options" :key="o.value" :value="o.value">{{ o.name }}</option>
          </select>
          <span>{{ hint(p) }}</span>
        </label>
      </div>
      <div class="actions">
        <button :disabled="!!busy" @click="go()">Run these settings</button>
        <span v-if="stale" role="status">Settings changed. The results above are from the old ones.</span>
      </div>
    </section>

    <section v-if="run" class="panel">
      <h2>What goes back to Product</h2>
      <p>Each problem is sorted: a fix for this customer, a change to the node, or something the platform lacks.</p>
      <p v-if="run.verdict === 'unsafe'">This run still bills twice or loses orders. Press <strong>Run the day with the fixes</strong> first.</p>
      <div v-else class="actions">
        <button :disabled="!!busy" @click="writeNote">Write the product note</button>
        <span v-if="busy === 'note'" role="status">Writing…</span>
      </div>
      <p v-if="error?.at === 'note'" class="error" role="alert">{{ error.text }}</p>
      <template v-if="note && run.verdict !== 'unsafe'">
        <p class="source">Written by: <strong>{{ note.source }}</strong>. {{ note.reason }}.</p>
        <div class="note">{{ note.text }}</div>
      </template>
    </section>
    <footer>All orders, customers and the ERP are invented. Nothing leaves this demo except the optional note request to a language model.</footer>
  </main>
</template>
