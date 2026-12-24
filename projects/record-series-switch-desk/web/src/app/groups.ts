import { Component, input, output, signal } from '@angular/core';
import { Group, Option } from './types';

export interface Decide { id: string; decision: 'USE_SPARE' | 'CARRY_DAMAGED'; reason: string }

const FIRST = 8;

@Component({
  selector: 'app-groups',
  templateUrl: './groups.html',
})
export class Groups {
  readonly groups = input.required<Group[]>();
  readonly editable = input(false);
  readonly busy = input(false);
  readonly copyStopped = input(false);
  readonly rule = output<Option>();
  readonly decide = output<Decide>();
  readonly goOn = output<void>();
  readonly find = output<string>();
  readonly all = signal<ReadonlySet<string>>(new Set());

  shown(group: Group) {
    return this.all().has(group.cause) ? group.records : group.records.slice(0, FIRST);
  }

  showAll(cause: string) {
    this.all.update((s) => new Set([...s, cause]));
  }

  /** Older damage lies between two moments of the old system, not between the two systems. */
  sides(group: Group): [string, string] {
    return group.cause === 'FILE_DAMAGED' ? ['When it arrived', 'In the old system now'] : ['Old system', 'New system'];
  }

  effect(o: Option): string {
    return `repairs ${o.fixes} of ${o.of}, ${o.breaks === 0 ? 'breaks none' : `breaks ${o.breaks}`}`;
  }

  /** Control codes have no shape on screen, and that is exactly the fault to show. */
  visible(text: string): string {
    return text.replace(/[\u0080-\u009f]/g, (c) => `[${c.charCodeAt(0).toString(16).toUpperCase()}]`);
  }
}
