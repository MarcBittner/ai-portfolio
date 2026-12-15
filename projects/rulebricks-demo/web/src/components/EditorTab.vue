<script setup lang="ts">
import { computed } from "vue";
import { cell, outcomeText, range } from "../format";
import { S, editRow, evaluate, setSample } from "../store";
import type { Order, Row } from "../types";

const d = computed(() => S.data!);
const hit = computed(() => S.evalOut?.outcome.matched_row ?? null);

const samples: { label: string; order: Order }[] = [
  { label: "Gold, $750, east", order: { tier: "gold", total: 750, region: "east", promo: "none" } },
  { label: "Platinum, $1,200, intl", order: { tier: "platinum", total: 1200, region: "intl", promo: "none" } },
  { label: "Silver, $200, SPRING10", order: { tier: "silver", total: 200, region: "west", promo: "SPRING10" } },
];

function num(e: Event): number {
  return Number((e.target as HTMLInputElement).value);
}

function onDiscount(r: Row, e: Event): void {
  editRow(r.id, { discount: num(e) });
}

function onApproval(r: Row, e: Event): void {
  editRow(r.id, { approval: (e.target as HTMLInputElement).checked });
}

function onMin(r: Row, e: Event): void {
  editRow(r.id, { total_min: num(e) });
}

function onMax(r: Row, e: Event): void {
  const raw = (e.target as HTMLInputElement).value.trim();
  editRow(r.id, raw === "" ? { clear_total_max: true } : { total_max: Number(raw) });
}

async function pick(o: Order): Promise<void> {
  setSample(o);
  await evaluate();
}
</script>

<template>
  <section>
    <div class="split">
      <div class="grow">
        <div class="bar">
          <h2>Discount table, draft v{{ d.draft }}</h2>
          <span v-if="d.check.clean" class="ok" id="check-state">No overlap, no gap</span>
          <span v-else class="bad" id="check-state">
            {{ d.check.issue_cells }} cells overlap or are not covered
          </span>
        </div>
        <p class="muted">
          First matching row wins. Edit the discount, the approval flag or the order-total range;
          each row compiles to a safe expression that is evaluated without eval.
        </p>
        <div class="scroll">
          <table class="rules">
            <thead>
              <tr>
                <th>#</th>
                <th>Rule</th>
                <th>Tier</th>
                <th>Region</th>
                <th>Promo</th>
                <th>Total from</th>
                <th>Total below</th>
                <th>Discount %</th>
                <th>Approval</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="r in d.rows" :key="r.id" :class="{ hit: hit === r.id }" :data-row="r.id">
                <td>{{ r.n }}</td>
                <td>
                  <div>{{ r.name }}</div>
                  <code class="expr">{{ r.expr }}</code>
                </td>
                <td>{{ cell(r.tier, d.domains.tier) }}</td>
                <td>{{ cell(r.region, d.domains.region) }}</td>
                <td>{{ cell(r.promo, d.domains.promo) }}</td>
                <td>
                  <input type="number" min="0" step="50" :id="`min-${r.id}`" :value="r.total_min" @change="onMin(r, $event)" />
                </td>
                <td>
                  <input
                    type="number"
                    min="1"
                    step="50"
                    placeholder="none"
                    :id="`max-${r.id}`"
                    :value="r.total_max ?? ''"
                    :title="range(r.total_min, r.total_max)"
                    @change="onMax(r, $event)"
                  />
                </td>
                <td>
                  <input type="number" min="0" max="50" :id="`d-${r.id}`" :value="r.discount" @change="onDiscount(r, $event)" />
                </td>
                <td><input type="checkbox" :id="`a-${r.id}`" :checked="r.approval" @change="onApproval(r, $event)" /></td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <aside class="eval">
        <h2>Evaluate</h2>
        <p class="muted">JSON in, outcome out. Rows are tried in order.</p>
        <div class="chips">
          <button v-for="(s, i) in samples" :id="`s-${i}`" :key="s.label" class="mini" @click="pick(s.order)">{{ s.label }}</button>
        </div>
        <textarea id="eval-in" v-model="S.evalInput" rows="7" spellcheck="false"></textarea>
        <button id="b-eval" class="primary" @click="evaluate">Evaluate</button>
        <div v-if="S.evalOut" id="eval-out" class="result">
          <pre>{{ JSON.stringify(S.evalOut.outcome, null, 2) }}</pre>
          <p v-if="S.evalOut.outcome.matched_n">
            Matched row {{ S.evalOut.outcome.matched_n }}:
            {{ outcomeText(S.evalOut.outcome.discount_pct, S.evalOut.outcome.approval_required) }}
          </p>
          <p v-else class="bad">No row matched this order.</p>
          <p class="muted">
            Evaluated on the server in {{ S.evalOut.eval_ms }} ms, version {{ S.evalOut.version }} (draft),
            {{ S.evalOut.trace.length }} of {{ d.rows.length }} rows tried.
          </p>
        </div>
      </aside>
    </div>
  </section>
</template>
