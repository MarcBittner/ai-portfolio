import { Component, OnInit, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { DomSanitizer, SafeResourceUrl } from '@angular/platform-browser';

interface Result { credential: string; status: string; creditHours: number; countedHours: number; shortHours: number; }
interface Difference { id: string; name: string; code: string; legacy: Result; port: Result; causes: string[]; }
interface Fix { id: string; title: string; detail: string; }
interface Regression { total: number; differences: Difference[]; fixes: Fix[]; }
interface Course { title: string; hours: number; completed: string; }
interface Detail { record: { id: string; name: string; code: string; courses: Course[] }; result: Result; }
interface Summary { id: string; name: string; code: string; }

@Component({ selector: 'app-root', templateUrl: './app.component.html' })
export class AppComponent implements OnInit {
  private http = inject(HttpClient);
  private sanitizer = inject(DomSanitizer);

  readonly tabs = ['1 Regression run', '2 Old and new screen', '3 Components', '4 SQL tuning'];
  tab = signal(0);
  applied = signal<string[]>([]);
  regression = signal<Regression | null>(null);
  records = signal<Summary[]>([]);
  detail = signal<Detail | null>(null);
  legacyScreen = signal<SafeResourceUrl | null>(null);
  sql = signal<{ name: string; text: string }[]>([]);
  error = signal('');
  selected = 'SM-101';

  readonly components = [
    { old: 'Rules.evaluate (Java)', next: 'Port.Evaluate (C#)', needs: 'Occupation code pathways, five-year window, credit hour arithmetic, level 20 waiver', check: 'Regression run over every record' },
    { old: 'LegacyServer.screen (Java, string-built HTML)', next: 'Training record view (Angular) and /api/records/{id}', needs: 'Rules output, course list', check: 'Old and new screen side by side' },
    { old: 'LegacyServer.evaluate (Java batch endpoint)', next: '/api/regression (ASP.NET Core)', needs: 'Line format: id|name|code|courses', check: 'Kept until the last caller moves' },
    { old: 'Current-hours report query (T-SQL)', next: 'Tuned query and two indexes', needs: 'ServiceMember, TrainingCourse', check: 'Same rows, fewer logical reads' },
  ];

  ngOnInit() {
    this.run();
    this.http.get<Summary[]>('/api/records').subscribe(r => this.records.set(r));
  }

  private fail = () => this.error.set('The server did not answer. Press the tab again.');

  run() {
    this.http.get<Regression>('/api/regression', { params: { fixes: this.applied().join(',') } })
      .subscribe({ next: r => { this.error.set(''); this.regression.set(r); }, error: this.fail });
  }

  toggle(id: string) {
    this.applied.update(a => a.includes(id) ? a.filter(x => x !== id) : [...a, id]);
    this.run();
  }

  reset() {
    this.applied.set([]);
    this.run();
  }

  show(tab: number) {
    this.tab.set(tab);
    if (tab === 1) this.open(this.selected);
    if (tab === 3 && !this.sql().length) {
      for (const name of ['02_query_before.sql', '04_query_after.sql', '03_indexes.sql']) {
        this.http.get('/api/sql/' + name, { responseType: 'text' }).subscribe({
          next: text => this.sql.update(s => [...s, { name, text }].sort((a, b) => a.name.localeCompare(b.name))),
          error: this.fail,
        });
      }
    }
  }

  open(id: string) {
    this.selected = id;
    this.tab.set(1);
    this.legacyScreen.set(this.sanitizer.bypassSecurityTrustResourceUrl(`/api/records/${encodeURIComponent(id)}/legacy-screen`));
    this.http.get<Detail>('/api/records/' + id, { params: { fixes: this.applied().join(',') } })
      .subscribe({ next: d => this.detail.set(d), error: this.fail });
  }

  same(a: Result, b: Result) { return JSON.stringify(a) === JSON.stringify(b); }

  title(id: string) { return this.regression()?.fixes.find(f => f.id === id)?.title ?? id; }

  legacyOf(id: string) { return this.regression()?.differences.find(d => d.id === id)?.legacy; }
}
