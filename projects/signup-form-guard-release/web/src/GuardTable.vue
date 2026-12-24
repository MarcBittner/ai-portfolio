<script setup lang="ts">
import NumberField from "./NumberField.vue";
import { KEYS, settingText, whole, why, type Answer, type Guard, type Key, type Pick, type Rules } from "./lib";
const props = defineProps<{ answer: Answer; rules: Rules; busy: boolean }>();
const emit = defineEmits<{ pick: [Pick]; days: [Key, number] }>();
const order = () => KEYS.map((k) => props.answer.guards.find((g) => g.key === k)!);
const choose = (k: Key, v: string) => emit("pick", { ...props.answer.pick, [k]: v === "" ? null : Number(v) });
const alone = (g: Guard) => g.alone.find((a) => a.setting === (props.answer.pick[g.key] ?? props.answer.advice[g.key] ?? g.alone[0].setting))!;
</script>
<template>
  <section aria-labelledby="guards">
    <h2 id="guards">The five guards</h2>
    <p class="dim">Change a setting to test your own choice. “Alone” is what the guard does with no other guard on.</p>
    <div class="scroll" :class="{ busy }">
      <table class="cards guards">
        <thead><tr><th>Guard</th><th>Setting</th><th>Days to build</th><th>Alone</th><th>Why</th></tr></thead>
        <tbody>
          <tr v-for="g in order()" :key="g.key" :class="{ on: answer.pick[g.key] !== null }">
            <td><b>{{ g.name }}</b><small>{{ g.what }}</small></td>
            <td><select :value="answer.pick[g.key] ?? ''" :aria-label="`Setting of ${g.name}`" @change="choose(g.key, ($event.target as HTMLSelectElement).value)">
              <option value="">Off</option>
              <option v-for="a in g.alone" :key="a.setting" :value="a.setting">{{ settingText(g.key, a.setting) }}</option>
            </select></td>
            <td class="days"><NumberField bare :label="`Days to build ${g.name}`" :model-value="rules.guardDays[g.key]" :max="50" @update:model-value="(n: number) => emit('days', g.key, n)" /></td>
            <td class="alone"><span class="phone">Alone: </span><b>{{ whole(alone(g).stopped) }}</b> bad emails stopped, <b>{{ whole(alone(g).lost) }}</b> real people turned away<small v-if="answer.pick[g.key] === null && g.key !== 'hidden'">if set to “{{ settingText(g.key, alone(g).setting) }}”</small></td>
            <td class="why"><span class="tag" :class="{ in: answer.advice[g.key] !== null }">{{ answer.advice[g.key] !== null ? "Advised" : "Not advised" }}</span> {{ why(answer.reasons[g.key]) }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>
