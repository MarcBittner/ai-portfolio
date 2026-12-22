<script setup lang="ts">
import { computed, reactive } from "vue";
import { SHADES } from "../../shared/catalog";
import { matchShades, salonReason } from "../../shared/match";
import ColorGuide from "../components/ColorGuide.vue";
import ShadeCard from "../components/ShadeCard.vue";
import { useStore } from "../state";

const store = useStore();
const form = reactive({ ...store.profile });
const reason = computed(() => salonReason(store.profile));
const matches = computed(() => matchShades(store.profile));

function show() {
  store.profile = { ...form };
  store.searched = true;
  store.salonNote = reason.value ?? "";
}
</script>

<template>
  <h1 tabindex="-1">Find your hair color shade</h1>
  <p>Answer five questions or ask in your own words. Then subscribe, or book a colorist when home color is not the right call.</p>
  <div class="columns">
    <section class="card" aria-labelledby="finder-title">
      <h2 id="finder-title">Shade finder</h2>
      <form @submit.prevent="show">
        <div class="fields">
          <label>Your hair now
            <select v-model.number="form.level">
              <option :value="2">Black</option><option :value="3">Dark brown</option><option :value="5">Medium brown</option>
              <option :value="6">Light brown</option><option :value="7">Dark blonde</option><option :value="8">Blonde</option>
            </select>
          </label>
          <label>How much gray
            <select v-model.number="form.gray">
              <option :value="0">None</option><option :value="30">Some</option><option :value="70">Most of it</option>
            </select>
          </label>
          <label>What you want
            <select v-model="form.goal">
              <option value="cover-gray">Cover gray</option><option value="refresh">Refresh my color</option>
              <option value="darker">Go darker</option><option value="lighter">Go lighter</option>
            </select>
          </label>
          <label>Tone you like
            <select v-model="form.tone">
              <option value="cool">Cool</option><option value="neutral">Neutral</option><option value="warm">Warm</option>
            </select>
          </label>
          <label>Past color
            <select v-model="form.history">
              <option value="none">None or salon color</option><option value="box-dye">Box dye</option>
              <option value="henna">Henna</option><option value="bleach">Bleach or highlights</option>
            </select>
          </label>
        </div>
        <label class="check"><input v-model="form.reaction" type="checkbox" /> I have reacted to hair color before</label>
        <button>Show my shades</button>
      </form>
    </section>
    <ColorGuide />
  </div>
  <section aria-live="polite">
    <template v-if="store.searched">
      <h2>Your matches</h2>
      <div v-if="reason" class="alert">
        <p>{{ reason }}</p>
        <RouterLink class="button" to="/salon">Book a colorist</RouterLink>
      </div>
      <ul v-else-if="matches.length" class="grid" data-testid="matches">
        <ShadeCard v-for="m in matches" :key="m.shade.id" :shade="m.shade" :why="m.why" />
      </ul>
      <p v-else class="alert">No home shade gets you there safely. <RouterLink to="/salon">Book a colorist</RouterLink>.</p>
    </template>
  </section>
  <h2>All shades</h2>
  <ul class="grid">
    <ShadeCard v-for="s in SHADES" :key="s.id" :shade="s" />
  </ul>
</template>
