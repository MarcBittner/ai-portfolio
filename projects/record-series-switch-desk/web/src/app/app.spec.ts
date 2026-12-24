import { TestBed } from '@angular/core/testing';
import axe from 'axe-core';
import { App } from './app';
import { DeskApi } from './desk-api';
import { View } from './types';

const rules = { text: 'ISO_8859_1', year: 'PIVOT_30', files: 'TEXT', codes: { O: 'OPEN' } };
const view: View = {
  series: [{ code: 'HP', name: 'Pilot files', from: 1898, to: 1962, ready: false, answering: 'OLD', status: '1 record in the way' }, { code: 'LS', name: 'Levee photographs', from: 1934, to: 1951, ready: true, answering: 'OLD', status: 'May move' }],
  selected: {
    code: 'HP', name: 'Pilot files', answering: 'OLD', ready: false, clear: false, verdict: 'No. 1 closed record would open to the public.', detail: 'The record count matches.',
    check: { oldCount: 2, newCount: 2, same: 1, accepted: 0, editedSince: 0, different: 1, missing: 0, extra: 0 },
    groups: [
      {
        cause: 'OPENED', heading: 'Closed records would open', harm: 'Readers would see them.', total: 1, records: [{ id: 'HP-000002', cause: 'OPENED', oldValue: 'closed', newValue: 'open' }],
        options: [{ rule: 'code W', value: 'CLOSED', label: 'Load code W as closed', fixes: 1, of: 1, breaks: 0, allFixes: 1, rules }],
      },
      { cause: 'FILE_DAMAGED', heading: 'Files were damaged', harm: 'No rule repairs it.', total: 1, records: [{ id: 'HP-000001', cause: 'FILE_DAMAGED', oldValue: 'a', newValue: 'b' }], options: [] },
      { cause: 'TITLE_CHARS', heading: 'Broken characters', harm: 'Hard to find.', total: 1, records: [{ id: 'HP-000001', cause: 'TITLE_CHARS', oldValue: 'Pilot’s', newValue: 'Pilot\u0092s' }], options: [] },
    ],
    rules, codes: [{ value: 'O', label: 'Open' }, { value: 'W', label: 'Withdrawn' }], copy: { state: 'DONE' }, waiting: [], oldSystemTakesEdits: true, decisions: [],
    events: [{ at: '2027-01-11T14:00:00Z', text: 'All records were copied once.' }], oldAccess: [{ value: 'O', label: 'Open' }], newAccess: [{ value: 'OPEN', label: 'Open' }],
  },
};
const answer = { id: 'HP-000010', title: 'Pilot log', date: '1911', access: 'OPEN' as const, sha256: 'a'.repeat(64) };

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });

describe('the desk', () => {
  let calls: { path: string; body: any }[];
  let answers: (path: string) => Response;

  beforeEach(() => {
    localStorage.clear();
    history.replaceState(null, '', '/');
    calls = [];
    answers = (path) => (path.includes('/records/') ? json({ answeredBy: 'OLD', answer, rev: 1, access: 'O', oldAnswer: answer }) : json(view));
    vi.stubGlobal('fetch', async (path: string, init: RequestInit) => {
      calls.push({ path, body: init.body ? JSON.parse(init.body as string) : undefined });
      return answers(path);
    });
  });

  async function open() {
    const page = TestBed.createComponent(App);
    document.body.replaceChildren(page.nativeElement);
    await settle(page);
    return page;
  }
  async function settle(page: { whenStable(): Promise<unknown> }) {
    for (let i = 0; i < 3; i++) {
      await new Promise((r) => setTimeout(r));
      await page.whenStable();
    }
  }
  const press = (label: string) => [...document.querySelectorAll('button')].find((b) => b.textContent!.trim().startsWith(label))!.click();

  it('has no accessibility fault that axe can find in the markup, with a record open', async () => {
    const page = await open();
    press('Look up');
    await settle(page);
    expect(document.body.textContent).toContain('HP-000010 in both systems');
    document.querySelectorAll('details').forEach((d) => (d.open = true));
    document.documentElement.lang = 'en';
    document.title = 'Desk';
    const result = await axe.run(document, { runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'], rules: { 'color-contrast': { enabled: false } } });
    expect(result.violations.map((v) => v.id + ': ' + v.nodes[0].html)).toEqual([]);
  });

  it('shows the invisible control code that breaks a title', async () => {
    await open();
    expect(document.body.textContent).toContain('Pilot[92]s');
  });

  it('sends only the changed field with the revision that was read', async () => {
    const page = await open();
    press('Look up');
    await settle(page);
    const title = document.querySelector<HTMLInputElement>('#title')!;
    title.value = 'New title';
    title.dispatchEvent(new Event('input'));
    answers = (path) => (path === '/api/actions' ? json({ done: true, headline: 'Saved', steps: [] }) : path.includes('/records/') ? json({ answeredBy: 'OLD', answer, rev: 2, access: 'O', oldAnswer: answer }) : json(view));
    press('Save edit');
    await settle(page);
    expect(calls.find((c) => c.path === '/api/actions')!.body).toEqual({ type: 'EDIT', series: 'HP', id: 'HP-000010', rev: 1, change: { title: 'New title' } });
  });

  it('builds a lost sample again from the steps kept in the browser, and asks again', async () => {
    const api = TestBed.inject(DeskApi);
    answers = () => json({ done: false, headline: 'Not switched', steps: ['x'] }, 409);
    expect((await api.act({ type: 'SWITCH', series: 'HP' })).done).toBe(false);
    let lost = true;
    answers = (path) => {
      if (path === '/api/workspace') lost = false;
      return path === '/api/workspace' ? new Response(null) : lost ? json({ message: 'gone' }, 410) : json(view);
    };
    await api.view('HP');
    expect(calls.map((c) => c.path)).toEqual(['/api/actions', '/api/series/HP', '/api/workspace', '/api/series/HP']);
    expect(calls[2].body.actions).toEqual([{ type: 'SWITCH', series: 'HP' }]);
    expect(api.repeated).toBe(1);
  });

  it('keeps the steps of a second tab in the same browser', async () => {
    const one = TestBed.runInInjectionContext(() => new DeskApi());
    const two = TestBed.runInInjectionContext(() => new DeskApi());
    answers = () => json({ done: true, headline: 'Done', steps: [] });
    await one.act({ type: 'COPY', series: 'SI' });
    await two.act({ type: 'COPY', series: 'LS' });
    await one.act({ type: 'COPY', series: 'HP' });
    const kept = JSON.parse(localStorage.getItem('record-series-switch-desk')!).actions;
    expect(kept.map((a: { series: string }) => a.series)).toEqual(['SI', 'LS', 'HP']);
  });

  it('sends one action when a button is pressed twice', async () => {
    const page = await open();
    answers = (path) => (path === '/api/actions' ? json({ done: true, headline: 'Done', steps: [] }) : json(view));
    press('Switch to');
    press('Switch to');
    await settle(page);
    expect(calls.filter((c) => c.path === '/api/actions').length).toBe(1);
  });

  it('opens the page and the series named in the address, and follows Back', async () => {
    location.hash = 'LS';
    const page = await open();
    expect(calls[0].path).toBe('/api/series/LS');
    press('Compare your own');
    await settle(page);
    expect(location.hash).toBe('#compare');
    expect(document.querySelector('app-exports')).not.toBeNull();
    history.back();
    await new Promise((r) => setTimeout(r, 50));
    await settle(page);
    expect(document.querySelector('app-exports')).toBeNull();
  });

  it('refuses an export file that is not UTF-8 instead of comparing broken titles', async () => {
    const page = await open();
    press('Compare your own');
    await settle(page);
    const input = document.querySelector<HTMLInputElement>('#wasfile')!;
    Object.defineProperty(input, 'files', { value: [{ size: 5, arrayBuffer: async () => new Uint8Array([0x53, 0x65, 0xf1, 0x61, 0x6c]).buffer }] });
    input.dispatchEvent(new Event('change'));
    await new Promise((r) => setTimeout(r, 20));
    await settle(page);
    expect(document.body.textContent).toContain('not UTF-8');
  });

  it('goes on with the series on the screen when another one does not load, and can try again', async () => {
    const page = await open();
    answers = () => new Response('', { status: 503 });
    press('Levee');
    await settle(page);
    await new Promise((r) => setTimeout(r, 20));
    await settle(page);
    expect(document.body.textContent).toContain('status 503');
    expect(page.componentInstance.series()).toBe('HP');
    calls = [];
    answers = () => json({ ...view, selected: { ...view.selected, code: 'LS' } });
    press('Levee');
    await settle(page);
    expect(calls.map((c) => c.path)).toEqual(['/api/series/LS']);
    expect(page.componentInstance.series()).toBe('LS');
  });

  it('explains what a record number looks like without asking the server', async () => {
    const page = await open();
    calls = [];
    for (const wrong of ['', '../..', 'HP-1']) {
      page.componentInstance.recordId.set(wrong);
      await page.componentInstance.find();
      await settle(page);
      expect(document.body.textContent).toContain('A record number looks like HP-000010.');
    }
    expect(calls).toEqual([]);
  });
});
