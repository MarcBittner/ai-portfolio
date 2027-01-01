import { Component, computed, input, output, signal } from '@angular/core';
import { DecimalPipe } from '@angular/common';
import { CurvePoint, Tally } from './api';
import { money } from './view';

const W = 560, H = 230, LEFT = 72, RIGHT = 14, TOP = 16, BOTTOM = 40;

@Component({
  selector: 'cost-chart',
  imports: [DecimalPipe],
  template: `
    <figure>
      <figcaption>Cost a week at each alarm level{{ once() ? ', once the product gives the same answer' : '' }}</figcaption>
      <svg [attr.viewBox]="'0 0 ' + W + ' ' + H" role="img" aria-label="Cost a week at each alarm level. The same numbers are in the table below.">
        @for (t of ticks(); track t) {
          <line class="grid" [attr.x1]="LEFT" [attr.x2]="W - RIGHT" [attr.y1]="y(t)" [attr.y2]="y(t)" />
          <text class="axis" [attr.x]="LEFT - 8" [attr.y]="y(t) + 4" text-anchor="end">{{ money(t) }}</text>
        }
        @for (x of [0.1, 0.3, 0.5, 0.7, 0.9]; track x) {
          <text class="axis" [attr.x]="this.x(x)" [attr.y]="H - 20" text-anchor="middle">{{ x | number: '1.1-1' }}</text>
        }
        <text class="axis" [attr.x]="(LEFT + W - RIGHT) / 2" [attr.y]="H - 4" text-anchor="middle">Alarm level</text>
        <line class="chosen" [attr.x1]="x(level())" [attr.x2]="x(level())" [attr.y1]="TOP" [attr.y2]="H - BOTTOM" />
        <line class="today" [attr.x1]="LEFT" [attr.x2]="W - RIGHT" [attr.y1]="y(limits().cost_week)" [attr.y2]="y(limits().cost_week)" />
        <polyline [attr.points]="path()" />
        @for (p of points(); track p.level) {
          <circle [class.worse]="p.missed > limits().missed" [attr.cx]="x(p.level)" [attr.cy]="y(p.cost_week)" r="4.5" />
          <rect class="hit" [attr.x]="x(p.level) - 12" [attr.y]="TOP" width="24" [attr.height]="H - TOP - BOTTOM"
            (pointerenter)="over.set(p)" (pointerleave)="over.set(null)" (click)="pick.emit(p.level)" />
        }
      </svg>
      <p class="readout">@if (told(); as p) { <b>Level {{ p.level | number: '1.2-2' }}:</b> {{ money(p.cost_week) }} a week, {{ p.missed }} faulty let through, {{ p.false }} false stops. }
        <b>Today's limits:</b> {{ money(limits().cost_week) }} a week, {{ limits().missed }} let through, {{ limits().false }} false stops.</p>
      <ul class="legend"><li><i class="k-model"></i>Model</li><li><i class="k-worse"></i>Model, lets more faulty wafers through than today</li>
        <li><i class="k-today"></i>Today's limits</li></ul>
      <details><summary>Show as table</summary><div class="scroll"><table>
        <thead><tr><th>Level</th><th>Cost a week</th><th>Let through</th><th>False stops</th></tr></thead>
        <tbody>@for (p of points(); track p.level) { <tr><td>{{ p.level | number: '1.2-2' }}</td><td>{{ money(p.cost_week) }}</td><td>{{ p.missed }}</td><td>{{ p.false }}</td></tr> }</tbody>
      </table></div></details>
    </figure>`,
})
export class CostChart {
  readonly points = input.required<CurvePoint[]>();
  readonly limits = input.required<Tally>();
  readonly level = input.required<number>();
  readonly once = input(false);
  readonly pick = output<number>();
  readonly over = signal<CurvePoint | null>(null);
  readonly W = W; readonly H = H; readonly LEFT = LEFT; readonly RIGHT = RIGHT; readonly TOP = TOP; readonly BOTTOM = BOTTOM;
  readonly money = money;
  readonly told = computed(() => this.over() ?? this.points().find(p => Math.abs(p.level - this.level()) < 1e-6) ?? null);
  readonly top = computed(() => Math.max(1, this.limits().cost_week, ...this.points().map(p => p.cost_week)));
  readonly ticks = computed(() => {
    const rough = this.top() / 4, unit = 10 ** Math.floor(Math.log10(rough));
    const step = [1, 2, 5, 10].map(k => k * unit).find(k => k >= rough)!;
    return [0, 1, 2, 3, 4].map(k => k * step);
  });
  readonly path = computed(() => this.points().map(p => `${this.x(p.level)},${this.y(p.cost_week)}`).join(' '));

  x(level: number): number { return LEFT + level * (W - LEFT - RIGHT); }
  y(cost: number): number { return TOP + (1 - cost / this.ticks()[4]) * (H - TOP - BOTTOM); }
}
