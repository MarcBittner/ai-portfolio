import { Component, computed, input, signal } from '@angular/core';
import { Incident, Sample } from './api';
import { clock } from './words';

const WIDTH = 360;
const HEIGHT = 150;
const LEFT = 34;
const TOP = 8;
const BOTTOM = 130;
// The scale spans at least this many seconds, so that a young graph is not stretched out of all proportion.
const FEWEST = 15;

function step(samples: number): number {
  return (WIDTH - LEFT - 4) / (Math.max(samples, FEWEST) - 1);
}

export function ceiling(samples: Sample[]): number {
  const most = Math.max(10, ...samples.flatMap((s) => s.lag));
  const step = 10 ** Math.floor(Math.log10(most));
  return Math.ceil(most / step) * step;
}

export function path(samples: Sample[], partition: number, top: number): string {
  return samples
    .map((s, n) => {
      const x = LEFT + n * step(samples.length);
      const y = BOTTOM - (s.lag[partition] / top) * (BOTTOM - TOP);
      return `${n ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}`;
    })
    .join(' ');
}

@Component({
  selector: 'app-lag-graph',
  template: `
    <figure>
      <figcaption>Results waiting in each of the queue's three lanes (partitions)</figcaption>
      <ul class="legend">
        @for (p of incident()?.partitions ?? []; track p.partition) {
          <li [class.stuck]="p.stuck">
            <span class="key k{{ p.partition }}"></span>partition {{ p.partition }}: <b>{{ p.lag }}</b>
            @if (p.stuck) { <em>stuck</em> }
          </li>
        }
      </ul>
      <svg [attr.viewBox]="'0 0 ' + width + ' ' + height" role="img" aria-label="Line graph of results waiting per partition over the last minute"
        (pointermove)="point($event)" (pointerleave)="hover.set(null)">
        @for (tick of ticks(); track tick.y) {
          <line class="grid" [attr.x1]="left" [attr.x2]="width" [attr.y1]="tick.y" [attr.y2]="tick.y" />
          <text [attr.x]="left - 6" [attr.y]="tick.y + 4" text-anchor="end">{{ tick.label }}</text>
        }
        @for (p of [0, 1, 2]; track p) {
          <path class="line k{{ p }}" [class.stuck]="incident()?.stuckPartitions?.includes(p)" [attr.d]="line(p)" />
        }
        @if (hover(); as h) {
          <line class="cross" [attr.x1]="h.x" [attr.x2]="h.x" y1="8" y2="130" />
        }
        <text [attr.x]="left" y="146">{{ first() }}</text>
        <text [attr.x]="end()" y="146" text-anchor="end">{{ last() }}</text>
      </svg>
      <p class="readout">
        @if (hover(); as h) { {{ h.time }}: {{ h.values }} } @else { One point a second. Point at the graph to read it. }
      </p>
    </figure>
  `,
  styles: `
    figure { margin: 0; }
    figcaption { font-size: 0.85rem; color: #555; }
    .legend { display: flex; flex-wrap: wrap; gap: 4px 14px; padding: 0; margin: 6px 0; list-style: none; font-size: 0.85rem; }
    .legend em { font-style: normal; font-weight: 700; color: #a52222; margin-left: 4px; }
    .key { display: inline-block; width: 14px; height: 4px; margin: 0 5px 3px 0; }
    svg { width: 100%; height: auto; display: block; touch-action: pan-y; }
    text { font-size: 11px; fill: #666; }
    .grid { stroke: #e4e4e0; }
    .cross { stroke: #888; stroke-dasharray: 3 3; }
    .line { fill: none; stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; }
    .line.stuck { stroke-width: 3.5; }
    path.k0 { stroke: #257de0; }
    path.k1 { stroke: #f47230; stroke-dasharray: 6 3; }
    path.k2 { stroke: #00b894; }
    .key.k0 { background: #257de0; }
    .key.k1 { background: #f47230; }
    .key.k2 { background: #00b894; }
    .readout { font-size: 0.75rem; color: #666; margin: 2px 0 0; min-height: 1.2em; }
  `,
})
export class LagGraph {
  readonly incident = input<Incident | null>(null);
  protected readonly width = WIDTH;
  protected readonly height = HEIGHT;
  protected readonly left = LEFT;
  protected readonly hover = signal<{ x: number; time: string; values: string } | null>(null);

  private readonly samples = computed(() => this.incident()?.history ?? []);
  private readonly top = computed(() => ceiling(this.samples()));

  protected readonly ticks = computed(() =>
    [0, 0.5, 1].map((f) => ({ y: BOTTOM - f * (BOTTOM - TOP), label: Math.round(f * this.top()) })),
  );
  protected readonly first = computed(() => (this.samples().length ? clock(this.samples()[0].time) : ''));
  protected readonly last = computed(() => (this.samples().length > 1 ? clock(this.samples().at(-1)!.time) : ''));

  /** Where the newest point sits, kept clear of the first time label. */
  protected readonly end = computed(() => Math.max(LEFT + 100, LEFT + (this.samples().length - 1) * step(this.samples().length)));

  protected line(partition: number): string {
    return path(this.samples(), partition, this.top());
  }

  protected point(event: PointerEvent): void {
    const box = (event.currentTarget as Element).getBoundingClientRect();
    const x = ((event.clientX - box.left) / box.width) * WIDTH;
    const samples = this.samples();
    const n = Math.round((x - LEFT) / step(samples.length));
    if (n < 0 || n >= samples.length) {
      this.hover.set(null);
      return;
    }
    this.hover.set({
      x: LEFT + n * step(samples.length),
      time: clock(samples[n].time),
      values: samples[n].lag.map((v, p) => `partition ${p}: ${v}`).join(', '),
    });
  }
}
