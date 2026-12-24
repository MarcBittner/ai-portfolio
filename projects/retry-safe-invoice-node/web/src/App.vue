<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import type { Property } from "../../src/contract";
import type { view } from "../../src/run";

type RunView = ReturnType<typeof view>;
type Day = { properties: Property[]; orders: { id: string; customer: string; amount: number; fault: string }[] };
type Note = { text: string; source: string; reason: string };

const HARDENED: Record<string, string> = {
  idempotencyKey: "orderId", onTimeout: "lookup", retryWait: "retryAfter", onFailure: "errorQueue",
};
const day = ref<Day>();
const settings = reactive<Record<string, string>>({});
const run = ref<RunView>();
const note = ref<Note>();
const taxId = ref("");
const busy = ref("");
const error = ref("");

const money = (n: number) => "$" + n.toLocaleString("en-US");
const asBuilt = () => Object.fromEntries(day.value!.properties.map((p) => [p.name, p.default]));
const stale = computed(() => !!run.value && Object.entries(run.value.settings).some(([k, v]) => settings[k] !== v));
const rows = computed(() => run.value?.orders ?? day.value?.orders.map((o) => ({ ...o, outcome: "", invoices: 0, numbers: [], log: [] })) ?? []);
const hint = (p: Property) => p.options.find((o) => o.value === settings[p.name])?.description;

const RESULT: Record<string, string> = {
  once: "Invoiced once", duplicated: "Billed twice", parked: "In error queue", missing: "Never invoiced",
};
const headline = computed(() => {
  const r = run.value;
  if (!r) return "";
  if (r.verdict === "ready") return "Ready to hand over: 6 orders, 6 invoices.";
  if (r.verdict === "parked") return "Safe to run. One order waits in the error queue for a data fix.";
  const parts = [];
  if (r.billedExtra) parts.push(`${money(r.billedExtra)} billed twice`);
  if (r.neverBilled) parts.push(`${money(r.neverBilled)} never invoiced`);
  return `Not safe to hand over: ${parts.join(", ")}.`;
});

async function call(label: string, path: string, body?: unknown) {
  busy.value = label;
  error.value = "";
  try {
    const res = await fetch(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });
    const data = await res.json();
    if (!res.ok) error.value = data.error;
    return { ok: res.ok, data };
  } catch {
    error.value = "The server did not answer. Try again.";
    return { ok: false, data: {} as any };
  } finally {
    busy.value = "";
  }
}

async function go(preset?: Record<string, string>) {
  if (preset) Object.assign(settings, preset);
  note.value = undefined;
  taxId.value = "";
  const { ok, data } = await call("run", "/api/runs", { ...settings });
  if (ok) run.value = data;
}
async function replayOrder(orderId: string) {
  const { data } = await call("replay", `/api/runs/${run.value!.id}/replay`, { orderId, taxId: taxId.value });
  if (data.run) run.value = data.run;
}
async function writeNote() {
  const { ok, data } = await call("note", `/api/runs/${run.value!.id}/note`);
  if (ok) note.value = data;
}
async function reset() {
  await call("reset", "/api/reset");
  run.value = undefined;
  note.value = undefined;
  taxId.value = "";
  Object.assign(settings, asBuilt());
}

onMounted(async () => {
  day.value = await (await fetch("/api/day")).json();
  Object.assign(settings, asBuilt());
});
</script>

<template>
  <main v-if="day">
    <header>
      <div>
        <p class="eyebrow">Customer workflow review: paid order to ERP invoice</p>
        <h1>It passed the demo. In production, a retry bills the customer twice.</h1>
        <p>Run one day of order webhooks through the invoice node, with a late ERP answer, a resent webhook,
          a rate limit and a bad record. Every paid order must end up with exactly one invoice.</p>
      </div>
      <button class="quiet" :disabled="!!busy" @click="reset">Reset sample data</button>
    </header>

    <ol class="flow" aria-label="Workflow">
      <li><small>Trigger</small>Webhook: order.paid<span>at-least-once delivery</span></li>
      <li class="custom"><small>Custom node</small>ERP: Create Invoice<span>up to 3 tries, no idempotency header in the ERP</span></li>
      <li><small>On failure</small>{{ settings.onFailure === "errorQueue" ? "Error queue" : "Execution log only" }}<span>{{ settings.onFailure === "errorQueue" ? "keeps the input for replay" : "nothing retries it" }}</span></li>
    </ol>

    <section class="panel">
      <h2>Node settings</h2>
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
        <button :class="{ primary: !run }" :disabled="!!busy" @click="go(asBuilt())">Run as built</button>
        <button :class="{ primary: !!run }" :disabled="!!busy" @click="go(HARDENED)">Run hardened</button>
        <button :disabled="!!busy" @click="go()">Run these settings</button>
        <span v-if="busy === 'run'" role="status">Sending the day's webhooks…</span>
        <span v-else-if="stale" role="status">Settings changed. Run again to see the effect.</span>
      </div>
    </section>

    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="run" class="verdict" :class="run.verdict" role="status">{{ headline }}</p>

    <section class="panel">
      <h2>{{ run ? "Shop orders against the ERP ledger" : "Today's paid orders and what production does to them" }}</h2>
      <div class="scroll">
        <table>
          <thead>
            <tr><th>Order</th><th v-if="run">Result</th><th v-if="run">ERP invoices</th><th class="num">Amount</th>
              <th>Customer</th><th>In production</th></tr>
          </thead>
          <tbody>
            <tr v-for="o in rows" :key="o.id" :class="o.outcome">
              <td>{{ o.id }}</td>
              <td v-if="run"><strong>{{ RESULT[o.outcome] }}</strong></td>
              <td v-if="run" class="numbers">{{ o.numbers.join(", ") || "none" }}</td>
              <td class="num">{{ money(o.amount) }}</td><td>{{ o.customer }}</td>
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

    <section v-if="run?.queue.length" class="panel">
      <h2>Error queue</h2>
      <form v-for="q in run.queue" :key="q.orderId" class="actions" @submit.prevent="replayOrder(q.orderId)">
        <span><strong>{{ q.orderId }}</strong>: {{ q.reason }}</span>
        <label>Customer tax ID <input v-model="taxId" placeholder="US-47-2210" maxlength="20" /></label>
        <button class="primary" :disabled="!!busy">Replay</button>
      </form>
    </section>

    <section v-if="run" class="panel">
      <h2>What goes back to Product</h2>
      <p>Sort each problem: a fix for this customer, a change to the node, or something the platform lacks.</p>
      <div class="actions">
        <button :disabled="!!busy" @click="writeNote">Write the product note</button>
        <span v-if="busy === 'note'" role="status">Writing…</span>
      </div>
      <template v-if="note">
        <p class="source">Written by: <strong>{{ note.source }}</strong>. {{ note.reason }}.</p>
        <pre class="note">{{ note.text }}</pre>
      </template>
    </section>
    <footer>All orders, customers and the ERP are invented. Nothing leaves this demo except the optional note request to a language model.</footer>
  </main>
</template>
