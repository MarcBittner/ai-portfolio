import { Component, inject, input, signal } from '@angular/core';
import { DeskApi } from './desk-api';
import { Groups } from './groups';
import { ExportVerdict } from './types';

@Component({ selector: 'app-exports', imports: [Groups], templateUrl: './exports.html' })
export class Exports {
  private readonly api = inject(DeskApi);
  readonly series = input.required<string>();
  readonly was = signal('');
  readonly now = signal('');
  readonly result = signal<ExportVerdict | undefined>(undefined);
  readonly problem = signal('');
  readonly busy = signal(false);

  async file(event: Event, side: 'was' | 'now') {
    const picked = (event.target as HTMLInputElement).files?.[0];
    if (!picked) return;
    if (picked.size > 900_000) {
      this.problem.set('That file is larger than 900 KB. Take a part of the series.');
      return;
    }
    this[side].set(await picked.text());
  }

  fill() {
    return this.run(async () => {
      this.was.set(await this.api.text(`/api/series/${this.series()}/export?from=old`));
      this.now.set(await this.api.text(`/api/series/${this.series()}/export?from=new`));
    });
  }

  compare() {
    return this.run(async () => this.result.set(await this.api.compare(this.was(), this.now())));
  }

  private async run(work: () => Promise<void>) {
    this.busy.set(true);
    this.problem.set('');
    this.result.set(undefined);
    try {
      await work();
    } catch (e) {
      this.problem.set((e as Error).message);
    } finally {
      this.busy.set(false);
    }
  }
}
