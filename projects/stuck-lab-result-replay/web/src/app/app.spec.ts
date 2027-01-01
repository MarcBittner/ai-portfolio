import { TestBed } from '@angular/core/testing';
import { Api } from './api';
import { App, TOUR } from './app';
import { ceiling, path } from './lag-graph';

const api = {
  open: () => Promise.resolve({ session: null, busy: 'Another incident is running.' }),
  incident: () => Promise.resolve(null),
};

describe('the page', () => {
  async function render() {
    sessionStorage.clear();
    await TestBed.configureTestingModule({ imports: [App], providers: [{ provide: Api, useValue: api }] }).compileComponents();
    const fixture = TestBed.createComponent(App);
    await fixture.whenStable();
    fixture.detectChanges();
    return fixture.nativeElement as HTMLElement;
  }

  it('says that another incident is running and keeps the repair button closed with a reason', async () => {
    const page = await render();
    expect(page.querySelector('.notice')?.textContent).toContain('Another incident is running.');
    expect(page.querySelector('h2')?.textContent).toContain('Waiting for a free place');
    expect(page.querySelector<HTMLButtonElement>('button.primary')?.disabled).toBe(true);
    expect(page.textContent).toContain('there is nothing to repair');
  });

  it('has a tour of four steps whose last step closes it', async () => {
    const page = await render();
    expect(TOUR.length).toBe(4);
    const press = async (label: string) => {
      Array.from(page.querySelectorAll('button')).find((b) => b.textContent?.trim() === label)!.click();
      await new Promise((r) => setTimeout(r));
      TestBed.tick();
    };
    await press('Take the 4-step tour');
    await press('Next');
    await press('Next');
    await press('Next');
    await press('Close tour');
    expect(page.querySelector('.tour')).toBeNull();
  });
});

describe('the graph', () => {
  const samples = [{ time: '', lag: [0, 0, 0] }, { time: '', lag: [0, 0, 318] }];

  it('rounds the top of the scale up', () => {
    expect(ceiling(samples)).toBe(400);
    expect(ceiling([])).toBe(10);
  });

  it('draws each partition from its own numbers', () => {
    expect(path(samples, 0, 400)).toContain('L57.0 130.0');
    expect(path(samples, 2, 400)).toContain('L57.0 33.0');
  });
});
