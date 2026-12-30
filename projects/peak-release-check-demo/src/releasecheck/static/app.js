const RISKY = {
  migration: `from django.db import migrations, models

class Migration(migrations.Migration):
    operations = [
        migrations.RemoveField(model_name="booking", name="notes"),
        migrations.AddField(model_name="booking", name="channel",
                            field=models.CharField(max_length=20, default="web")),
        migrations.AddIndex(model_name="booking",
                            index=models.Index(fields=["arrive"], name="arrive_idx")),
    ]
`,
  tasks_before: `@shared_task
def send_confirmation(booking_id, language="en"):
    ...
`,
  tasks_after: `@shared_task
def send_confirmation(booking_id, channel, language="en"):
    ...
`,
  when: "2027-05-28T17:00",
};
const SAFE = {
  migration: `from django.db import migrations, models

class Migration(migrations.Migration):
    operations = [
        migrations.AddField(model_name="booking", name="channel",
                            field=models.CharField(max_length=20, null=True)),
    ]
`,
  tasks_before: RISKY.tasks_before,
  tasks_after: `@shared_task
def send_confirmation(booking_id, language="en", channel="email"):
    ...
`,
  when: "2027-03-09T10:00",
};
const USUAL = "40, 42, 45, 41, 43, 44";

const app = Vue.createApp({
  data: () => ({
    tab: "before",
    step: null,
    busy: false,
    form: { ...RISKY },
    result: null,
    error: {},
    watch: { expected: USUAL, actual: "38, 30, 27, 25, 24, 22" },
    called: null,
    shown: null,
    watchError: {},
    verdicts: {
      split: ["Split it first", "Something here can break the site or block a rollback."],
      move: ["Move the time", "The code passes these checks, the slot does not."],
      go: ["Go", "These checks pass. Tests and a person still have their say."],
    },
    calls: { roll_back: "Roll back", watch: "Keep watching", keep: "Keep it", too_soon: "Too soon to say" },
    tour: [
      { text: "A release planned for a Friday evening before a bank holiday. The check names each thing that would break, with the line and the fix.", run: "risky" },
      { text: "The same feature, shipped safely: a column that may be empty, a task argument with a default, a Tuesday morning.", run: "safe" },
      { text: "After the release, bookings are compared with the usual figures. Here checkout is broken and the call is to roll back.", run: "broken" },
      { text: "A normal dip is not a fault: this release stays. Now paste your own code under Before release.", run: "healthy" },
    ],
  }),
  computed: {
    bars() {
      const { expected, actual } = this.shown;
      const top = Math.max(...expected, ...actual, 1);
      return expected.map((e, i) => ({ minute: (i + 1) * 10, e, a: actual[i] ?? "none yet", usual: (100 * e) / top, now: (100 * (actual[i] ?? 0)) / top }));
    },
  },
  watch: {
    form: { deep: true, handler() { this.result = null; this.error = {}; } },
    "watch.expected"() { this.called = null; this.watchError = {}; },
    "watch.actual"() { this.called = null; this.watchError = {}; },
  },
  methods: {
    async post(url, body) {
      this.busy = true;
      try {
        const r = await fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
        const data = await r.json();
        return r.ok ? { data } : { error: { field: data.field, text: data.error } };
      } catch {
        return { error: { text: "The server did not answer. Try again." } };
      } finally {
        this.busy = false;
      }
    },
    async check() {
      this.error = {};
      const sent = JSON.stringify(this.form);
      const { data, error } = await this.post("/api/check", { ...this.form, when: this.form.when || null });
      if (sent !== JSON.stringify(this.form)) return;
      this.result = data || null;
      this.error = error || {};
      await this.reveal();
    },
    async judge() {
      this.watchError = {};
      const body = {};
      for (const k of ["expected", "actual"]) {
        const parts = this.watch[k].split(/[\s,]+/).filter(Boolean);
        if (!parts.length || parts.some((p) => !/^\d+$/.test(p))) {
          this.called = null;
          this.watchError = { field: k, text: `${k}: type whole numbers separated by commas.` };
          return;
        }
        body[k] = parts.map(Number);
      }
      const { data, error } = await this.post("/api/watch", body);
      this.shown = body;
      this.called = data || null;
      this.watchError = error || {};
      await this.reveal();
    },
    async reveal() {
      await this.$nextTick();
      if (innerWidth > 800) return;
      const shown = [...document.querySelectorAll(".verdict")].find((v) => v.offsetParent);
      if (!shown) return;
      const tour = document.querySelector(".tour");
      scrollTo({ top: shown.getBoundingClientRect().top + scrollY - (tour ? tour.offsetHeight + 16 : 8) });
    },
    async load(kind) {
      this.form = { ...(kind === "safe" ? SAFE : RISKY) };
      await this.$nextTick();
    },
    async traffic(kind) {
      this.watch = { expected: USUAL, actual: kind === "healthy" ? "39, 43, 44, 40, 45, 42" : "38, 30, 27, 25, 24, 22" };
      await this.$nextTick();
    },
    async useSuggested() {
      this.form.when = this.result.timing.suggested;
      await this.$nextTick();
      await this.check();
    },
    pretty(iso) {
      return new Date(iso).toLocaleString("en-GB", { weekday: "long", day: "numeric", month: "long", year: "numeric", hour: "2-digit", minute: "2-digit" });
    },
    async tourGo(i) {
      this.step = i;
      const run = this.tour[i].run;
      const before = run === "risky" || run === "safe";
      this.tab = before ? "before" : "after";
      await (before ? this.load(run) : this.traffic(run));
      await (before ? this.check() : this.judge());
    },
  },
});
app.mount("#app");
