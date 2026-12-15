<script setup lang="ts">
import { computed } from "vue";
import { money, signedMoney } from "../format";
import { S, backtest } from "../store";

const d = computed(() => S.data!);
const diff = computed(() => S.bt?.diff ?? d.value.diff);

function show(v: unknown): string {
  if (Array.isArray(v)) return v.length === 0 ? "none" : v.join(", ");
  if (v === null || v === undefined) return "none";
  return String(v);
}
</script>

<template>
  <section>
    <div class="bar">
      <h2>Version impact</h2>
      <button id="b-backtest" class="primary" :disabled="S.btBusy" @click="backtest">
        Backtest v{{ d.draft }} against {{ d.orders.toLocaleString("en-US") }} past orders
      </button>
    </div>
    <p class="muted">
      Replays {{ d.orders.toLocaleString("en-US") }} synthetic past orders through live v{{ d.live }} and the draft, and
      reports every order whose decision changes.
    </p>

    <div class="split">
      <div class="grow">
        <div v-if="S.bt" id="bt-out">
          <div class="tiles">
            <div class="tile">
              <span>Decisions flipped</span>
              <strong id="bt-flipped">{{ S.bt.flipped.toLocaleString("en-US") }}</strong>
              <small>of {{ S.bt.orders.toLocaleString("en-US") }} orders</small>
            </div>
            <div class="tile">
              <span>Revenue delta</span>
              <strong id="bt-delta" :class="S.bt.revenue_delta < 0 ? 'bad' : 'ok'">{{ signedMoney(S.bt.revenue_delta) }}</strong>
              <small>{{ money(S.bt.base_revenue, true) }} to {{ money(S.bt.candidate_revenue, true) }}</small>
            </div>
            <div class="tile">
              <span>Replay time</span>
              <strong>{{ S.bt.eval_ms }} ms</strong>
              <small>server side</small>
            </div>
          </div>

          <h3>Where the flips land</h3>
          <table class="plain">
            <thead><tr><th>New matching row</th><th>Orders</th><th>Revenue</th></tr></thead>
            <tbody>
              <tr v-for="b in S.bt.by_row" :key="b.row">
                <td>{{ b.n ? `Row ${b.n}` : "no row" }}</td>
                <td>{{ b.count }}</td>
                <td>{{ signedMoney(b.delta) }}</td>
              </tr>
            </tbody>
          </table>

          <h3>Flipped orders (largest change first, top {{ S.bt.flipped_orders.length }})</h3>
          <div class="scroll tall">
            <table class="plain" id="flip-list">
              <thead>
                <tr><th>Order</th><th>Tier</th><th>Region</th><th>Promo</th><th>Total</th><th>Before</th><th>After</th><th>Revenue</th></tr>
              </thead>
              <tbody>
                <tr v-for="f in S.bt.flipped_orders" :key="f.id">
                  <td>{{ f.id }}</td>
                  <td>{{ f.tier }}</td>
                  <td>{{ f.region }}</td>
                  <td>{{ f.promo }}</td>
                  <td>{{ money(f.total) }}</td>
                  <td>{{ f.before.discount_pct }}%{{ f.before.approval_required ? " + approval" : "" }}</td>
                  <td>{{ f.after.discount_pct }}%{{ f.after.approval_required ? " + approval" : "" }}</td>
                  <td>{{ signedMoney(f.delta) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
        <p v-else class="empty">Press Backtest to see which decisions flip and what it does to revenue.</p>
      </div>

      <aside class="eval">
        <h2>v{{ S.bt?.base ?? d.live }} to v{{ S.bt?.candidate ?? d.draft }}</h2>
        <div id="diff">
          <p v-if="!diff.changed.length && !diff.added.length && !diff.removed.length" class="muted">
            No row differs between these versions.
          </p>
          <div v-for="c in diff.changed" :key="c.id" class="diffrow">
            <strong>Row {{ c.n }}: {{ c.name }}</strong>
            <div v-for="(f, k) in c.fields" :key="k" class="change">
              <span>{{ k }}</span>
              <del>{{ show(f.before) }}</del>
              <ins>{{ show(f.after) }}</ins>
            </div>
          </div>
          <p v-for="a in diff.added" :key="a.id" class="ok">Added row {{ a.n }}: {{ a.name }}</p>
          <p v-for="r in diff.removed" :key="r.id" class="bad">Removed: {{ r.name }}</p>
        </div>
        <h3>Versions</h3>
        <ul class="versions">
          <li v-for="v in d.versions" :key="v.n">
            <strong>v{{ v.n }}</strong> <span class="pill small">{{ v.status }}</span>
            <div class="muted">{{ v.note }} ({{ v.author }}, {{ v.date }})</div>
          </li>
        </ul>
      </aside>
    </div>
  </section>
</template>
