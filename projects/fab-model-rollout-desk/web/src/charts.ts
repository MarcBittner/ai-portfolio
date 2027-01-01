import { ChangeDetectionStrategy, Component, DestroyRef, ElementRef, computed, inject, input, signal } from '@angular/core';
import { Score, WaferTrace } from './api';
import { decades, linear, nearest } from './view';

/** Drawn in real pixels, so that text stays readable on a phone. */
function width() {
  const el = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  const w = signal(600);
  const watch = new ResizeObserver(e => w.set(Math.max(260, Math.floor(e[0].contentRect.width))));
  watch.observe(el);
  inject(DestroyRef).onDestroy(() => watch.disconnect());
  return w;
}

const SENSORS = ['Chamber pressure, mTorr', 'Reflected RF power, W', 'Helium flow, sccm'];

@Component({
  selector: 'trace-chart',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="switch" role="group" aria-label="Sensor">
      @for (s of sensors; track s; let i = $index) {
        <button type="button" [class.active]="i === sensor()" [attr.aria-pressed]="i === sensor()" (click)="picked.set(i)">{{ s }}</button>
      }
    </div>
    <svg [attr.width]="w()" height="250" role="img" [attr.aria-label]="label()" (pointermove)="move($event)" (pointerleave)="at.set(null)">
      <rect class="band" [attr.x]="x()(trace().product_window[0])" y="52" [attr.width]="x()(trace().product_window[1]) - x()(trace().product_window[0])" height="164" />
      <text class="ink" [attr.x]="left" y="12">Notebook reads {{ trace().readings.notebook }} readings</text>
      <line class="nb" [attr.x1]="x()(trace().notebook_window[0])" [attr.x2]="x()(trace().notebook_window[1])" y1="20" y2="20" />
      <text class="ink" [attr.x]="left" y="38">Product reads {{ trace().readings.product }} readings (shaded)</text>
      <line class="pr" [attr.x1]="x()(trace().product_window[0])" [attr.x2]="x()(trace().product_window[1])" y1="46" y2="46" />
      @for (y of yTicks(); track y) {
        <line class="grid" [attr.x1]="left" [attr.x2]="w() - 8" [attr.y1]="y.at" [attr.y2]="y.at" />
        <text class="tick" [attr.x]="left - 6" [attr.y]="y.at + 4" text-anchor="end">{{ y.label }}</text>
      }
      @for (s of steps; track s.name) {
        <line class="step" [attr.x1]="x()(s.end)" [attr.x2]="x()(s.end)" y1="52" y2="216" />
        <text class="tick" [attr.x]="x()((s.start + s.end) / 2)" y="232" text-anchor="middle">{{ w() < 420 ? s.brief : s.name }}</text>
      }
      <text class="tick" [attr.x]="w() - 8" y="247" text-anchor="end">seconds 0 to 50</text>
      <path class="trace" [attr.d]="path()" />
      @if (point(); as p) {
        <line class="cross" [attr.x1]="p.x" [attr.x2]="p.x" y1="52" y2="216" />
        <circle class="dot" [attr.cx]="p.x" [attr.cy]="p.y" r="4" />
      }
    </svg>
    <p class="read" aria-live="off">{{ point()?.text ?? 'Point at the line to read a value.' }}</p>`,
})
export class TraceChart {
  trace = input.required<WaferTrace>();
  sensors = SENSORS;
  steps = [{ name: 'stabilise', brief: '', start: 0, end: 5 }, { name: 'main etch', brief: 'main etch', start: 5, end: 35 },
    { name: 'over etch', brief: 'over etch', start: 35, end: 50 }];
  left = 44;
  w = width();
  picked = signal<number | null>(null);
  at = signal<number | null>(null);
  sensor = computed(() => this.picked() ?? this.trace().sensor);
  values = computed(() => this.trace().values[this.sensor()]);
  x = computed(() => linear(0, 50, this.left, this.w() - 8));
  range = computed(() => {
    const v = this.values(), low = Math.min(...v), high = Math.max(...v), pad = (high - low) * 0.06;
    return [low - pad, high + pad];
  });
  y = computed(() => linear(this.range()[0], this.range()[1], 216, 54));
  path = computed(() => this.values().map((v, i) => `${i ? 'L' : 'M'}${this.x()(this.trace().t[i]).toFixed(1)} ${this.y()(v).toFixed(1)}`).join(''));
  yTicks = computed(() => {
    const [a, b] = this.range();
    return [0.1, 0.5, 0.9].map(f => a + f * (b - a)).map(v => ({ at: this.y()(v), label: v.toFixed(1) }));
  });
  point = computed(() => {
    const i = this.at();
    if (i === null || i >= this.values().length) return null;
    const t = this.trace().t[i], v = this.values()[i];
    return { x: this.x()(t), y: this.y()(v), text: `At ${t.toFixed(1)} s: ${v.toFixed(2)} (${SENSORS[this.sensor()]})` };
  });
  label = computed(() => `${SENSORS[this.sensor()]} of wafer ${this.trace().label} over the etch recipe. Mean in the notebook's window ` +
    `${this.trace().means.notebook[this.sensor()]}, in the product's window ${this.trace().means.product[this.sensor()]}.`);

  move(e: PointerEvent) {
    const box = (e.currentTarget as SVGElement).getBoundingClientRect();
    this.at.set(nearest(this.trace().t.map(t => this.x()(t)), e.clientX - box.left));
  }
}

@Component({
  selector: 'score-chart',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p class="legend">
      <span><i class="key good"></i>Good wafer</span><span><i class="key bad"></i>Bad wafer</span>
      <span><i class="key missed"></i>Bad wafer, no alarm</span>
    </p>
    <svg [attr.width]="w()" height="250" role="img" [attr.aria-label]="label()" (pointermove)="move($event)" (pointerleave)="at.set(null)">
      @for (t of ticks(); track t) {
        <line class="grid" [attr.x1]="left" [attr.x2]="w() - 8" [attr.y1]="y()(t)" [attr.y2]="y()(t)" />
        <text class="tick" [attr.x]="left - 6" [attr.y]="y()(t) + 4" text-anchor="end">{{ t }}</text>
      }
      @for (d of dots(); track d.i) {
        @if (d.missed) {
          <path class="missed" [attr.d]="'M' + (d.x - 4) + ' ' + (d.y - 4) + 'l8 8m0 -8l-8 8'" />
        } @else {
          <circle [class]="d.bad ? 'bad' : 'good'" [attr.cx]="d.x" [attr.cy]="d.y" [attr.r]="d.bad ? 4.5 : 3" />
        }
      }
      <line class="limit" [attr.x1]="left" [attr.x2]="w() - 8" [attr.y1]="y()(limit())" [attr.y2]="y()(limit())" />
      <text class="ink halo" [attr.x]="w() - 10" [attr.y]="y()(limit()) - 5" text-anchor="end">alarm limit {{ limit() }}</text>
      <text class="tick" [attr.x]="left" y="246">{{ scores().length }} judged wafers, in the order they ran</text>
      @if (point(); as p) { <circle class="ring" [attr.cx]="p.x" [attr.cy]="p.y" r="8" /> }
    </svg>
    <p class="read">{{ point()?.text ?? 'Point at a wafer to read its score.' }}</p>`,
})
export class ScoreChart {
  scores = input.required<Score[]>();
  limit = input.required<number>();
  left = 44;
  w = width();
  at = signal<number | null>(null);
  ticks = computed(() => decades([...this.scores().map(s => s.score), this.limit()]));
  x = computed(() => linear(0, this.scores().length - 1, this.left + 6, this.w() - 14));
  y = computed(() => {
    const t = this.ticks(), f = linear(Math.log10(t[0]), Math.log10(t[t.length - 1]), 224, 10);
    return (v: number) => f(Math.log10(Math.max(v, t[0])));
  });
  dots = computed(() => this.scores().map((s, i) => ({ i, x: this.x()(i), y: this.y()(s.score), bad: s.bad, missed: s.bad && !s.alarm }))
    .sort((a, b) => Number(a.bad) - Number(b.bad)));
  point = computed(() => {
    const i = this.at(), s = i === null ? undefined : this.scores()[i];
    return s ? { x: this.x()(i!), y: this.y()(s.score), text: `${s.wafer}, ${s.bad ? 'bad' : 'good'} wafer: score ${s.score}, ${s.alarm ? 'alarm' : 'no alarm'}` } : null;
  });
  label = computed(() => `Product score of ${this.scores().length} wafers against the alarm limit ${this.limit()}. ` +
    `${this.scores().filter(s => s.bad && !s.alarm).length} bad wafers raise no alarm.`);

  move(e: PointerEvent) {
    const box = (e.currentTarget as SVGElement).getBoundingClientRect(), px = e.clientX - box.left, py = e.clientY - box.top;
    const far = this.scores().map((s, i) => Math.hypot(this.x()(i) - px, this.y()(s.score) - py));
    this.at.set(nearest(far, 0));
  }
}
