<script setup lang="ts">
import { computed, ref } from "vue";
import { outcomeText } from "../format";
import { curlSnippet, endpoint, pythonSnippet } from "../snippets";
import { S, acceptCurrent, callEndpoint, publish } from "../store";
import type { Order } from "../types";

const d = computed(() => S.data!);
const passing = computed(() => d.value.cases.filter((c) => c.ok).length);
const copied = ref("");

const liveVersion = computed(() => S.published?.published ?? d.value.live);
const sample = computed<Order>(() => d.value.sample);
const origin = window.location.origin;

async function copy(kind: string, text: string): Promise<void> {
  try {
    await navigator.clipboard.writeText(text);
    copied.value = kind;
  } catch {
    copied.value = "";
  }
}
</script>

<template>
  <section>
    <div class="bar">
      <h2>Test suite, draft v{{ d.draft }}</h2>
      <button id="b-publish" class="primary" @click="publish">Publish v{{ d.draft }}</button>
    </div>
    <p class="muted">
      {{ passing }} of {{ d.cases.length }} saved cases pass on the draft. Publish runs them all; a failing
      case or a gap or overlap in the table blocks it.
    </p>

    <div v-if="S.block" id="publish-block" class="banner bad-box" role="alert">
      <strong>Publish blocked.</strong> {{ S.block.message }}
    </div>
    <div v-if="S.published" id="publish-ok" class="banner ok-box">
      <strong>Published v{{ S.published.published }}.</strong>
      All {{ S.published.cases_passed }} cases passed. It is now callable at
      <code>POST {{ S.published.endpoint }}</code>; the next draft is v{{ S.published.next_draft }}.
    </div>

    <table class="plain" id="cases">
      <thead>
        <tr><th></th><th>Saved case</th><th>Input</th><th>Expected</th><th>Got</th><th>Matched row</th><th></th></tr>
      </thead>
      <tbody>
        <tr v-for="c in d.cases" :key="c.id" :class="c.ok ? 'pass' : 'fail'" :data-case="c.id">
          <td>{{ c.ok ? "PASS" : "FAIL" }}</td>
          <td>{{ c.name }}</td>
          <td><code>{{ c.input.tier }}, ${{ c.input.total }}, {{ c.input.region }}, {{ c.input.promo }}</code></td>
          <td>{{ outcomeText(c.expected.discount_pct, c.expected.approval_required) }}</td>
          <td>{{ outcomeText(c.got.discount_pct, c.got.approval_required) }}</td>
          <td>{{ c.row_n ? `Row ${c.row_n}: ${c.row_name}` : "no row" }}</td>
          <td>
            <button v-if="!c.ok" :id="`b-accept-${c.id}`" class="mini" @click="acceptCurrent(c.id)">
              Accept new outcome
            </button>
          </td>
        </tr>
      </tbody>
    </table>

    <div class="endpoint">
      <h2>Live endpoint, v{{ liveVersion }}</h2>
      <p>
        <code id="endpoint-path">POST {{ endpoint(liveVersion) }}</code>
        <button id="b-call" class="mini" @click="callEndpoint(liveVersion, sample)">Call it</button>
      </p>
      <pre v-if="S.call" id="call-out">{{ JSON.stringify(S.call, null, 2) }}</pre>
      <div class="snips">
        <div>
          <h3>curl <button class="mini" @click="copy('curl', curlSnippet(origin, liveVersion, sample))">Copy</button></h3>
          <pre>{{ curlSnippet(origin, liveVersion, sample) }}</pre>
        </div>
        <div>
          <h3>Python <button class="mini" @click="copy('py', pythonSnippet(origin, liveVersion, sample))">Copy</button></h3>
          <pre>{{ pythonSnippet(origin, liveVersion, sample) }}</pre>
          <p class="muted">A thin httpx client over the same endpoint; it is not the Rulebricks SDK.</p>
        </div>
      </div>
      <p v-if="copied" class="muted">Copied the {{ copied === "curl" ? "curl" : "Python" }} snippet.</p>
    </div>
  </section>
</template>
