import { Incident } from './api';

export interface Verdict {
  tone: 'stuck' | 'busy' | 'fixed';
  headline: string;
  detail: string;
}

export function clock(iso: string | null): string {
  if (!iso) {
    return 'just now';
  }
  const d = new Date(iso);
  return [d.getHours(), d.getMinutes(), d.getSeconds()].map((n) => String(n).padStart(2, '0')).join(':');
}

export function verdict(i: Incident | null): Verdict {
  if (!i || i.phase === 'STARTING') {
    return { tone: 'busy', headline: 'Starting the lab feed', detail: 'A new queue and storing program are starting.' };
  }
  if (i.phase === 'FAILED') {
    return { tone: 'stuck', headline: 'This incident could not run', detail: 'Press Reset sample data to start again.' };
  }
  if (i.phase === 'REPAIRING') {
    return { tone: 'busy', headline: 'Replaying: the waiting results are being stored', detail: 'The lab has paused so that everything can be counted.' };
  }
  if (i.phase === 'PROVEN' && i.proof) {
    const p = i.proof;
    const sum = `${p.sent} sent = ${p.stored} stored + ${p.setAside} set aside. Stored twice: ${p.doubles}.`;
    return p.balanced
      ? { tone: 'fixed', headline: 'Fixed: nothing waiting, nothing lost, nothing doubled', detail: sum }
      : { tone: 'stuck', headline: 'The count does not balance', detail: `${sum} Missing: ${p.missing}.` };
  }
  const tail = `since ${clock(i.since)}, ${i.waiting} results waiting`;
  switch (i.cause) {
    case 'BAD_RECORD': {
      const partition = i.stuckPartitions[0];
      return {
        tone: 'stuck',
        headline: `Stuck: partition ${partition} has not moved ${tail}`,
        detail: `One record cannot be stored: ${i.record?.field ?? 'a field'} holds ${i.record?.found ?? 'the wrong type'} where ${i.record?.expected ?? 'something else'} belongs.`,
      };
    }
    case 'CONSUMER_DOWN':
      return {
        tone: 'stuck',
        headline: `Stuck: nothing has moved ${tail}`,
        detail: `The program that stores the results is not running: the queue has no reader${
          i.exitCode === null ? '' : `, and its process ended with code ${i.exitCode}, which means killed`
        }.`,
      };
    case 'DATABASE_BLOCKED':
      return {
        tone: 'stuck',
        headline: `Stuck: nothing has moved ${tail}`,
        detail: `The database is not taking writes: a ${i.blocker?.application ?? 'second'} session holds a lock that every write needs.`,
      };
    case 'UNKNOWN':
      return { tone: 'stuck', headline: `Stuck: results have waited ${tail}`, detail: 'The cause is not clear yet from the logs.' };
    default:
      return { tone: 'busy', headline: 'Checking the queue…', detail: 'A new run is under way. Where it stops shows within about ten seconds.' };
  }
}

export function repairLabel(i: Incident | null): string {
  switch (i?.cause) {
    case 'BAD_RECORD':
      return 'Set this record aside and replay';
    case 'CONSUMER_DOWN':
      return 'Restart the storing program and replay';
    case 'DATABASE_BLOCKED':
      return 'End the blocking session and replay';
    default:
      return 'Repair and replay';
  }
}

export function whyNot(i: Incident | null): string {
  if (i?.canRepair) {
    return '';
  }
  switch (i?.phase) {
    case 'REPAIRING':
      return 'The repair is running.';
    case 'PROVEN':
      return 'Done. Break it again below, or reset.';
    default:
      return 'No stop found yet, so there is nothing to repair.';
  }
}

export function pretty(body: string | null): string {
  if (!body) {
    return '';
  }
  try {
    return JSON.stringify(JSON.parse(body), null, 2);
  } catch {
    return body;
  }
}
