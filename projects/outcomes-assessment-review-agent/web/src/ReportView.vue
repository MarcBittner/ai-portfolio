<script setup lang="ts">
import { onMounted, ref } from "vue";
import { api } from "./api";

interface Cell { n: number; pending: number; proficient_pct: number | null }
interface Row { outcome: string; name: string; course: string; all: Cell; sections: (Cell & { section: string })[] }
const rows = ref<Row[]>([]);
onMounted(async () => { rows.value = (await api<{ rows: Row[] }>("/api/report")).rows; });
const show = (c: Cell) => (c.proficient_pct === null ? "pending" : `${c.proficient_pct}%`);
defineEmits<{ pick: [string] }>();
</script>

<template>
  <div class="card">
    <div class="lab">Share of artifacts at Proficient or above, by outcome and section</div>
    <table>
      <tr><th>Outcome</th><th>Course</th><th>All sections</th><th v-for="s in rows[0]?.sections ?? []" :key="s.section">{{ s.section }}</th></tr>
      <tr v-for="r in rows" :key="r.outcome">
        <td>{{ r.outcome }} {{ r.name }}</td><td class="mute">{{ r.course }}</td>
        <td><b>{{ show(r.all) }}</b> <span class="mute">({{ r.all.n - r.all.pending }}/{{ r.all.n }} decided)</span></td>
        <td v-for="s in r.sections" :key="s.section">{{ show(s) }}<span v-if="s.pending" class="mute"> +{{ s.pending }} pending</span></td>
      </tr>
    </table>
    <p class="note">An artifact counts once it is auto-accepted or a faculty member has decided it. Artifacts waiting for faculty are listed as pending, not guessed. Decide some in the queue and reload this page to watch the numbers move; decisions are kept per visitor.</p>
  </div>
</template>
