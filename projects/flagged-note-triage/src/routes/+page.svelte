<script lang="ts">
  import { invalidateAll } from '$app/navigation';
  import { MODE_NAME, MODE_RULE, type Mode, type Section } from '$lib/types';

  let { data } = $props();
  let selected = $state('n1');
  let busy = $state('');
  let message = $state('');
  let sent = $state('');
  let replay = $state<{ mode: Mode; on: boolean; errors: number; caught: number; clean: number; falseAlarms: number }[]>([]);

  const note = $derived(data.notes.find((n) => n.id === selected)!);
  const sections: Section[] = ['Subjective', 'Exam', 'Assessment', 'Plan'];
  const grouped = $derived(
    sections
      .map((section) => ({ section, rows: note.sentences.map((s, i) => ({ ...s, i })).filter((s) => s.section === section) }))
      .filter((g) => g.rows.length)
  );
  const card = 'rounded-xl border border-slate-200 bg-white p-4';
  const button = 'rounded-lg px-3 py-2 text-sm font-medium disabled:opacity-40';

  function pick(id: string) {
    selected = id;
    message = sent = '';
  }

  async function act(label: string, path: string) {
    busy = label;
    message = '';
    const res = await fetch(path, { method: 'POST' });
    const body = await res.json().catch(() => ({ error: 'The server did not answer' }));
    if (!res.ok) message = body.error ?? body.message;
    else if (path.endsWith('/send')) {
      sent = JSON.stringify(body.resource, null, 2);
      message = body.created ? `Filed in the sandbox EHR as ${body.id}.` : `Already filed as ${body.id}. No second copy was made.`;
    }
    if (path.endsWith('/reset')) replay = [], (sent = '');
    await invalidateAll();
    if (replay.length) await runReplay();
    busy = '';
  }

  async function runReplay() {
    replay = await (await fetch('/api/replay')).json();
  }
</script>

<main class="mx-auto max-w-6xl p-4">
  <header class="mb-4 flex flex-wrap items-center justify-between gap-2">
    <div>
      <h1 class="text-xl font-semibold">Flagged clinical notes</h1>
      <p class="text-sm text-slate-600">Physicians flagged these AI-written visit notes. Find the failure, fix it, prove it, then file the note to the EHR. All patients are invented.</p>
    </div>
    <button class="{button} border border-slate-300 bg-white" onclick={() => act('reset', '/api/reset')}>Reset sample data</button>
  </header>

  <div class="grid grid-cols-1 gap-4 md:grid-cols-[16rem_minmax(0,1fr)]">
    <nav class="space-y-2" aria-label="Physician flags">
      {#each data.notes as n (n.id)}
        <button class="w-full rounded-xl border p-3 text-left {n.id === selected ? 'border-indigo-500 bg-indigo-50' : 'border-slate-200 bg-white'}" onclick={() => pick(n.id)}>
          <span class="flex justify-between gap-2 text-sm font-medium">
            <span>{n.visit}</span>
            <span class="shrink-0 text-xs {n.ehrId ? 'text-emerald-700' : n.open ? 'text-rose-700' : 'text-amber-700'}">{n.ehrId ? 'Filed' : n.open ? 'Flagged' : 'Ready to sign'}</span>
          </span>
          <span class="mt-1 block text-xs text-slate-600">{n.physician}: “{n.flag}”</span>
        </button>
      {/each}
    </nav>

    <div class="min-w-0 space-y-4">
      <section class="{card} flex flex-wrap items-center gap-2">
        <p class="mr-auto min-w-0 text-sm"><b>{note.patient}</b> · {note.visit} · {note.physician}</p>
        <button class="{button} border border-slate-300" disabled={!!busy || !note.open} onclick={() => act('diagnose', `/api/notes/${note.id}/diagnose`)}>Diagnose</button>
        <button class="{button} bg-indigo-600 text-white" disabled={!!busy || !note.open} onclick={() => act('fix', `/api/notes/${note.id}/fix`)}>{busy === 'fix' ? 'Asking the model…' : 'Apply fix'}</button>
        <button class="{button} bg-emerald-700 text-white" disabled={!!busy} onclick={() => act('send', `/api/notes/${note.id}/send`)}>Sign and send to EHR</button>
      </section>

      {#if message}<p role="status" class="rounded-lg border border-slate-300 bg-slate-100 p-3 text-sm">{message}</p>{/if}

      {#each note.findings as f, i (i)}
        <section class="rounded-xl border border-rose-300 bg-rose-50 p-4 text-sm">
          <p class="font-semibold text-rose-800">{MODE_NAME[f.mode]}</p>
          <p>{f.why}</p>
          <p class="mt-1 text-slate-600">Targeted fix: {MODE_RULE[f.mode]}</p>
        </section>
      {/each}
      {#if note.rewrite}
        <p class="rounded-lg border border-indigo-200 bg-indigo-50 p-3 text-sm">Corrected by: {note.rewrite.source}. {note.rewrite.checked}.</p>
      {/if}

      <div class="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <section class={card}>
          <h2 class="mb-2 font-semibold">Generated note</h2>
          {#each grouped as g (g.section)}
            <h3 class="mt-2 text-xs font-semibold uppercase text-slate-500">{g.section}</h3>
            {#each g.rows as s (s.i)}
              <p class="rounded px-1 text-sm {note.findings.some((f) => f.sentence === s.i) ? 'bg-rose-100' : ''}">{s.text}</p>
            {/each}
          {/each}
        </section>
        <section class={card}>
          <h2 class="mb-2 font-semibold">Visit transcript</h2>
          {#each note.transcript as t, i (i)}
            <p class="mb-1 rounded px-1 text-sm {note.findings.some((f) => f.turn === i) ? 'bg-amber-100' : ''}"><b>{t.who}:</b> {t.text}</p>
          {/each}
        </section>
      </div>

      <section class={card}>
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h2 class="font-semibold">Evaluation set</h2>
          <button class="{button} border border-slate-300" onclick={runReplay}>Replay evaluation set</button>
        </div>
        <p class="text-sm text-slate-600">{data.guards.length} of 5 guards on. Applying a fix turns on the guard for that failure mode.</p>
        {#if replay.length}
          <div class="mt-2 overflow-x-auto">
            <table class="w-full min-w-[30rem] text-left text-sm">
              <thead><tr class="text-slate-500"><th class="py-1">Failure mode</th><th>Guard</th><th>Errors caught</th><th>False alarms</th></tr></thead>
              <tbody>
                {#each replay as r (r.mode)}
                  <tr class="border-t border-slate-100"><td class="py-1">{MODE_NAME[r.mode]}</td><td>{r.on ? 'On' : 'Off'}</td><td class={r.caught === r.errors ? 'text-emerald-700' : 'text-rose-700'}>{r.caught} of {r.errors}</td><td>{r.falseAlarms} of {r.clean}</td></tr>
                {/each}
              </tbody>
            </table>
          </div>
        {/if}
      </section>

      {#if sent}
        <section class={card}>
          <h2 class="mb-2 font-semibold">FHIR R4 DocumentReference sent</h2>
          <pre class="max-h-64 overflow-auto text-xs">{sent}</pre>
        </section>
      {/if}
    </div>
  </div>
</main>
