<script setup lang="ts">
import { ref } from "vue";
import { outcomeText } from "../format";
import { S, acceptProposal, proposeRow } from "../store";

const useModel = ref(false);
const chips = [
  "give gold customers 12% over $500",
  "give gold customers 12% over $1,000",
  "give platinum customers in the west 14% over $1,000",
];
</script>

<template>
  <section class="ask">
    <h2>Ask</h2>
    <p class="muted">
      Describe a change in plain English. Tested code, not a model, checks the proposed row for an
      overlap or a gap before you can accept it.
    </p>
    <div class="chips">
      <button v-for="c in chips" :key="c" class="mini" @click="S.askText = c">{{ c }}</button>
    </div>
    <div class="askrow">
      <input id="ask-in" v-model="S.askText" maxlength="300" />
      <button id="ask-go" class="primary" @click="proposeRow(useModel)">Propose row</button>
    </div>
    <label class="check">
      <input id="ask-model" v-model="useModel" type="checkbox" />
      Let a model propose the row (needs the model gateway; code still validates)
    </label>

    <div v-if="S.ask" id="ask-out" class="result">
      <p class="tier">Parser: {{ S.ask.parser }}</p>
      <p v-if="S.ask.error" class="bad">{{ S.ask.error }}</p>
      <template v-if="S.ask.proposal && S.ask.verdict">
        <p>
          Proposed row:
          <code class="expr">{{ S.ask.expr_preview }}</code>
          gives {{ outcomeText(S.ask.proposal.discount, S.ask.proposal.approval ?? false) }}
        </p>
        <p :class="S.ask.verdict.ok ? 'ok' : 'bad'" id="ask-verdict">
          {{ S.ask.verdict.ok ? "Accepted by the table check" : "Rejected by the table check" }}:
          {{ S.ask.verdict.message }}
        </p>
        <button id="ask-accept" class="primary" :disabled="!S.ask.verdict.ok" @click="acceptProposal">
          Accept row
        </button>
      </template>
    </div>
  </section>
</template>
