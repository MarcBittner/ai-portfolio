<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import AskBox from "./components/AskBox.vue";
import EditorTab from "./components/EditorTab.vue";
import ImpactTab from "./components/ImpactTab.vue";
import PublishTab from "./components/PublishTab.vue";
import { S, boot, editRow, reset } from "./store";

type Tab = "editor" | "impact" | "publish";
const tab = ref<Tab>("editor");
const tabs: { id: Tab; label: string }[] = [
  { id: "editor", label: "1. Decision table" },
  { id: "impact", label: "2. Version impact" },
  { id: "publish", label: "3. Tests and publish" },
];
const live = computed(() => S.data?.live ?? 0);
const draft = computed(() => S.data?.draft ?? 0);

onMounted(boot);
</script>

<template>
  <div class="shell">
    <header class="top">
      <div>
        <h1>Discount rules with a backtest</h1>
        <p class="sub">
          Ridgeline Outfitters (a fictional retailer). Every order, case and name on this page is
          synthetic.
        </p>
      </div>
      <div class="top-right">
        <span class="pill">live v{{ live }}</span>
        <span class="pill draft">draft v{{ draft }}</span>
        <button id="b-reset" class="ghost" @click="reset">Reset demo</button>
      </div>
    </header>

    <section class="guide" aria-label="Try this">
      <h2>Try this (about 3 minutes)</h2>
      <ol>
        <li>
          Type an order in the Evaluate panel and press Evaluate: the matched row lights up.
        </li>
        <li>
          Edit a row, or press
          <button id="try-edit" class="mini" @click="editRow('r06', { discount: 14 })">
            raise row 6 to 14%
          </button>
          , then open Version impact and press Backtest on 5,000 past orders.
        </li>
        <li>
          Open Tests and publish and press Publish: the changed row breaks a saved case, so the
          publish is blocked and the row is named.
        </li>
        <li>
          Accept the new outcome (or put the row back), publish, then call the live endpoint.
        </li>
        <li>Ask for a row in plain English; code rejects overlaps and gaps before you accept.</li>
      </ol>
      <p class="ai-note">
        Where AI is used: nowhere on this path. The Ask box runs a rules parser labelled "Rules
        engine (no model)". A model can propose a row only if you tick the model box, and tested
        code still decides whether the row is accepted. Tested code evaluates every decision.
      </p>
    </section>

    <p v-if="S.error" class="error" role="alert">{{ S.error }}</p>

    <nav class="tabs">
      <button
        v-for="t in tabs"
        :key="t.id"
        :data-tab="t.id"
        :class="{ on: tab === t.id }"
        @click="tab = t.id"
      >
        {{ t.label }}
      </button>
    </nav>

    <main v-if="S.data">
      <template v-if="tab === 'editor'">
        <EditorTab />
        <AskBox />
      </template>
      <ImpactTab v-else-if="tab === 'impact'" />
      <PublishTab v-else />
    </main>
    <p v-else class="muted">Loading the seeded table...</p>

    <footer class="foot">
      <span>Independent portfolio demo built for Rulebricks; not affiliated with Rulebricks and not their product.</span>
      <span>Built with Vue 3 as a learning project; no production Vue use is claimed.</span>
    </footer>
  </div>
</template>
