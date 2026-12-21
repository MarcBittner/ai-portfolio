declare const Vue: { createApp: (opts: object) => { mount: (sel: string) => void } };

interface Ticket { id: string; title: string; owner: string; days: number; dependsOn: string[]; status: string; source: string; doneBy: string; onCriticalPath: boolean }
interface Release { target: string; gaDate: string; slackDays: number; criticalPath: string[]; gate: { ready: boolean; reasons: string[] }; signoffs: { role: string; signed: boolean }[] | null; tickets: Ticket[] }
interface EvalResult { name: string; user: string; message: string; expected: string; actual: string; pass: boolean }
interface Outcome { outcome: string; message: string }

async function j<T>(url: string, opt?: RequestInit): Promise<T> {
  const r = await fetch(url, opt);
  return r.json() as Promise<T>;
}
const post = <T>(url: string, body: object): Promise<T> =>
  j<T>(url, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });

Vue.createApp({
  data() {
    return {
      today: '', database: '', users: [] as { id: string; scopes: string[] }[], user: 'ben', offline: false, msg: 'Which work orders are overdue',
      reply: null as unknown, approvals: [] as unknown[], orders: [] as unknown[], audit: [] as string[], decisionNote: '', signNote: '', mcp: '', ledger: '',
      rel: null as Release | null, slipId: 'T8', slipDays: 0, evals: [] as EvalResult[], origin: location.origin,
      examples: ['Which work orders are overdue', 'Certificates expiring soon', 'Find the tow winch brake', 'Complete WO-1003', 'Defer WO-1004 to 2027-01-10'],
    };
  },
  computed: {
    scopes(this: { users: { id: string; scopes: string[] }[]; user: string }): string {
      const u = this.users.find(x => x.id === this.user);
      return u ? u.scopes.join(', ') : '';
    },
    evalPass(this: { evals: EvalResult[] }): number { return this.evals.filter(e => e.pass).length; },
  },
  methods: {
    async refresh(this: any) {
      const s = await j<any>('/api/state');
      this.today = s.today; this.users = s.users; this.approvals = s.approvals; this.orders = s.orders; this.audit = s.audit; this.database = s.database;
    },
    async ask(this: any) { this.reply = await post('/api/agent', { user: this.user, message: this.msg, offline: this.offline }); await this.refresh(); },
    async decide(this: any, id: string, d: string) {
      const r = await post<Outcome>(`/api/approvals/${id}/${d}`, { user: this.user });
      this.decisionNote = `${r.outcome}: ${r.message}`; await this.refresh();
    },
    async signoff(this: any, role: string) {
      const r = await post<Outcome>('/api/release/signoff', { user: this.user, role });
      this.signNote = `${r.outcome}: ${r.message}`; await this.loadRelease(); await this.refresh();
    },
    async reset(this: any) { await post('/api/reset', {}); this.reply = null; this.decisionNote = ''; this.signNote = ''; this.ledger = ''; await this.refresh(); await this.loadRelease(); },
    async runMcp(this: any) {
      const body = { jsonrpc: '2.0', id: 1, method: 'tools/call', params: { name: 'run_report', arguments: { kind: 'overdue' } } };
      this.mcp = JSON.stringify(await j('/mcp', { method: 'POST', headers: { 'content-type': 'application/json', 'X-Demo-User': this.user }, body: JSON.stringify(body) }), null, 2);
    },
    async loadRelease(this: any) { this.rel = await j<Release>('/api/release' + (this.slipDays > 0 ? `?slip=${this.slipId}:${this.slipDays}` : '')); },
    async loadLedger(this: any) {
      const l = await j<{ database: boolean; rows: string[] }>('/api/ledger');
      this.ledger = l.database ? l.rows.join('\n') || '(empty)' : 'No database configured on this host: the audit trail is kept in memory only.';
    },
  },
  async mounted(this: any) { await this.refresh(); this.evals = (await j<{ results: EvalResult[] }>('/api/evals')).results; await this.loadRelease(); },
}).mount('#app');
