import { Component, provideExperimentalZonelessChangeDetection, signal } from "@angular/core";
import { bootstrapApplication } from "@angular/platform-browser";
import { FormsModule } from "@angular/forms";

interface Loan { id: string; amount: number; purpose: string; step: string; stepName: string; owner: string | null; borrower: string | null; income: number | null; creditScore: number | null; taxIdLast4: string | null; underwriterNotes: string | null }
interface Preview { version: number; verdict: string; canRelease: boolean; rows: { id: string; effect: string; waitingAt: string; detail: string }[]; newTasks: { id: string; name: string }[] }

const session = Math.random().toString(36).slice(2) + Math.random().toString(36).slice(2);
async function gql(role: string, query: string, variables?: object, reset = false): Promise<{ data?: any; errors?: { message: string; extensions?: { code?: string } }[] }> {
  const res = await fetch("graphql", { method: "POST", headers: { "content-type": "application/json", "x-role": role, "x-session": session, ...(reset ? { "x-reset": "1" } : {}) }, body: JSON.stringify({ query, variables }) });
  return res.json();
}

const LIST = "{ version audit applications { id amount purpose step stepName owner borrower income creditScore taxIdLast4 underwriterNotes } }";
const TOUR = [
  { at: "apps", text: "1 of 4. These are made-up loan applications, each waiting at a step of a BPMN process. You start as the engineer, so borrower data is withheld by the server." },
  { at: "role", text: "2 of 4. Switch role. Each role gets different fields from the same GraphQL query, and can only complete its own tasks." },
  { at: "release", text: "3 of 4. As the engineer, press Check release. Removing the manual step would strand the applications waiting on it, so the release is refused until you say where they go." },
  { at: "api", text: "4 of 4. Send your own GraphQL query as any role and read exactly what comes back." },
];

@Component({
  selector: "app-root",
  standalone: true,
  imports: [FormsModule],
  template: `
  <main>
    <h1>Loan Process Release Desk</h1>
    <p class="note">Change a lending process without stranding applications that are half way through it. All people and figures are made up.</p>
    <div class="bar">
      <button (click)="tourAt.set(0)">Guided tour</button>
      <button (click)="reset()">Reset data</button>
    </div>

    <section [class.lit]="lit('role')">
      <h2>You are</h2>
      <div class="bar">
        @for (r of roles; track r) { <button [attr.aria-pressed]="role() === r" (click)="setRole(r)">{{ r }}</button> }
      </div>
      <p class="note">A demo switch, not a sign-in. The server decides what each role receives.</p>
    </section>

    <section [class.lit]="lit('release')">
      <h2>Release check: live process is version {{ version() }}</h2>
      <div class="bar">
        <select aria-label="Proposed change" [(ngModel)]="kind" (ngModelChange)="preview.set(null); mapTo = ''">
          <option value="AUTOMATE_INCOME">Replace the manual income step with a service</option>
          <option value="SECOND_APPROVAL_LIMIT">Change the second-approval limit</option>
          <option value="ADD_FRAUD_SCREEN">Add a fraud screen before the credit check</option>
        </select>
        @if (kind === "SECOND_APPROVAL_LIMIT") { <label>above $ <input type="number" [(ngModel)]="limit" (ngModelChange)="preview.set(null)" min="1" step="10000"></label> }
        <button class="primary" (click)="checkRelease()">Check release</button>
      </div>
      @if (releaseMsg()) { <p class="msg" role="alert">{{ releaseMsg() }}</p> }
      @if (preview(); as p) {
        <p class="verdict" [class.bad]="!p.canRelease" [class.good]="p.canRelease">Version {{ p.version }}. {{ p.verdict }}</p>
        @if (stranded(p) || mapTo) {
          <div class="bar">
            <label>Move stranded work to
              <select aria-label="Move stranded work to" [(ngModel)]="mapTo" (ngModelChange)="checkRelease()">
                <option value="">choose a step</option>
                @for (t of p.newTasks; track t.id) { <option [value]="t.id">{{ t.name }}</option> }
                <option value="underwrite">Underwriting decision</option>
              </select>
            </label>
          </div>
        }
        <ul class="cards">
          @for (r of p.rows; track r.id) { <li [class]="r.effect"><b>{{ r.id }}</b> at {{ r.waitingAt }}<br>{{ label(r.effect) }}: {{ r.detail }}</li> }
        </ul>
        <div class="bar"><button class="primary" [disabled]="!p.canRelease" (click)="release()">Release version {{ p.version }}</button></div>
      }
    </section>

    <section [class.lit]="lit('apps')">
      <h2>Applications</h2>
      @if (actMsg()) { <p class="msg" role="alert">{{ actMsg() }}</p> }
      <ul class="cards">
        @for (a of loans(); track a.id) {
          <li>
            <b>{{ a.id }}</b> · \${{ a.amount.toLocaleString() }} · {{ a.purpose }}<br>
            Step: <b>{{ a.stepName }}</b>@if (a.owner) { ({{ a.owner }}) }<br>
            @for (f of fields(a); track f.name) { <span [class.hidden-field]="f.value === null">{{ f.name }}: {{ f.value ?? "withheld" }}</span><br> }
            @if (a.owner === role()) {
              <div class="bar">
                <button (click)="act(a.id, true)">Complete {{ a.id }}</button>
                @if (role() !== "applicant") { <button (click)="act(a.id, false)">Decline</button> }
              </div>
            }
          </li>
        }
      </ul>
      @if (audit().length) { <p class="note">Recent: {{ audit().join(" · ") }}</p> }
    </section>

    <section [class.lit]="lit('api')">
      <h2>GraphQL, as the {{ role() }}</h2>
      <textarea aria-label="GraphQL query" rows="4" [(ngModel)]="query"></textarea>
      <div class="bar"><button (click)="send()">Send query</button> <a href="loan-v7.bpmn">The BPMN file (version 7)</a></div>
      @if (answer()) { <pre>{{ answer() }}</pre> }
      <p class="note">Built with Angular, TypeScript, Node and Apollo Server. The process is a BPMN 2.0 file read by a small engine written for this demo, not by Camunda. Nothing is stored after the server restarts.</p>
    </section>

    @if (tourAt() !== null) {
      <div class="tour" role="dialog" aria-label="Guided tour">
        <p>{{ tour[tourAt()!].text }}</p>
        <div class="bar">
          <button (click)="step(1)">{{ tourAt() === tour.length - 1 ? "Finish" : "Next" }}</button>
          <button (click)="tourAt.set(null)">Close</button>
        </div>
      </div>
    }
  </main>`,
})
class App {
  roles = ["engineer", "officer", "underwriter", "applicant"];
  tour = TOUR;
  role = signal("engineer");
  loans = signal<Loan[]>([]);
  version = signal(7);
  audit = signal<string[]>([]);
  preview = signal<Preview | null>(null);
  actMsg = signal("");
  releaseMsg = signal("");
  answer = signal("");
  tourAt = signal<number | null>(null);
  kind = "AUTOMATE_INCOME";
  limit = 250000;
  mapTo = "";
  query = "{ applications { id stepName borrower income creditScore } }";

  constructor() { void this.load(); }

  async load(reset = false) {
    const { data } = await gql(this.role(), LIST, undefined, reset);
    this.loans.set(data.applications);
    this.version.set(data.version);
    this.audit.set(data.audit);
  }
  setRole(r: string) { this.role.set(r); this.actMsg.set(""); this.releaseMsg.set(""); this.preview.set(null); this.answer.set(""); void this.load(); }
  reset() { this.preview.set(null); this.actMsg.set(""); this.releaseMsg.set(""); this.answer.set(""); this.mapTo = ""; void this.load(true); }
  private change() { return { change: { kind: this.kind, ...(this.kind === "SECOND_APPROVAL_LIMIT" ? { limit: Math.trunc(Number(this.limit)) } : {}) }, mapTo: this.mapTo || null }; }
  async checkRelease() {
    const r = await gql(this.role(), "query($change: ChangeInput!, $mapTo: ID) { preview(change: $change, mapTo: $mapTo) { version verdict canRelease rows { id effect waitingAt detail } newTasks { id name } } }", this.change());
    this.releaseMsg.set(r.errors?.[0]?.message ?? "");
    this.preview.set(r.data?.preview ?? null);
  }
  async release() {
    const r = await gql(this.role(), "mutation($change: ChangeInput!, $mapTo: ID) { release(change: $change, mapTo: $mapTo) }", this.change());
    this.preview.set(null);
    this.mapTo = "";
    this.releaseMsg.set(r.errors?.[0]?.message ?? `Released version ${r.data.release}.`);
    await this.load();
  }
  async act(id: string, approve: boolean) {
    const r = await gql(this.role(), "mutation($id: ID!, $approve: Boolean!) { act(id: $id, approve: $approve) { id } }", { id, approve });
    this.actMsg.set(r.errors?.[0]?.message ?? "");
    this.preview.set(null);
    await this.load();
  }
  async send() { this.answer.set(JSON.stringify(await gql(this.role(), this.query).catch((e) => ({ errors: [{ message: String(e) }] })), null, 2)); }
  stranded(p: Preview) { return p.rows.some((r) => r.effect === "STRANDED"); }
  label(e: string) { return ({ SAME: "Unchanged", PATH_CHANGES: "Path changes", MISSES_NEW_CHECK: "Misses the new check", STRANDED: "Stranded", MOVED: "Moved" } as Record<string, string>)[e]; }
  fields(a: Loan) {
    return [
      { name: "Borrower", value: a.borrower }, { name: "Income", value: a.income === null ? null : "$" + a.income.toLocaleString() },
      { name: "Credit score", value: a.creditScore }, { name: "Tax ID ends", value: a.taxIdLast4 }, { name: "Underwriter note", value: a.underwriterNotes },
    ];
  }
  lit(k: string) { const i = this.tourAt(); return i !== null && TOUR[i]!.at === k; }
  step(n: number) {
    const i = this.tourAt()! + n;
    this.tourAt.set(i < TOUR.length ? i : null);
    if (i < TOUR.length) setTimeout(() => document.querySelector("section.lit")?.scrollIntoView({ block: "start", behavior: "smooth" }));
  }
}

bootstrapApplication(App, { providers: [provideExperimentalZonelessChangeDetection()] });
