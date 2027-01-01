import { Injectable } from '@angular/core';

export type Fault = 'BAD_RECORD' | 'CONSUMER_DIES' | 'SLOW_DATABASE';
export type Cause = 'HEALTHY' | 'BAD_RECORD' | 'CONSUMER_DOWN' | 'DATABASE_BLOCKED' | 'UNKNOWN';
export type Phase = 'STARTING' | 'LIVE' | 'REPAIRING' | 'PROVEN' | 'FAILED';

export interface Sample {
  time: string;
  lag: number[];
}

export interface Incident {
  phase: Phase;
  cause: Cause;
  canRepair: boolean;
  since: string | null;
  waiting: number;
  stuckPartitions: number[];
  partitions: { partition: number; lag: number; stuck: boolean }[];
  history: Sample[];
  record: {
    correlationId: string;
    partition: number;
    offset: number;
    field: string;
    expected: string;
    found: string;
    body: string | null;
  } | null;
  blocker: { application: string; state: string; seconds: number } | null;
  exitCode: number | null;
  evidence: {
    query: string;
    matches: number;
    lines: string[];
    follow: string | null;
    followMatches: number | null;
  } | null;
  aside: { messageId: string; member: string; partition: number; offset: number; reason: string }[] | null;
  proof: {
    sent: number;
    stored: number;
    setAside: number;
    held: number;
    redelivered: number;
    doubles: number;
    missing: number;
    balanced: boolean;
  } | null;
  runbook: { title: string; text: string }[] | null;
}

const FIELDS = `phase cause canRepair since waiting stuckPartitions
  partitions { partition lag stuck }
  history { time lag }
  record { correlationId partition offset field expected found body }
  blocker { application state seconds }
  exitCode
  evidence { query matches lines follow followMatches }
  aside { messageId member partition offset reason }
  proof { sent stored setAside held redelivered doubles missing balanced }
  runbook { title text }`;

@Injectable({ providedIn: 'root' })
export class Api {
  private async post<T>(query: string, variables: Record<string, unknown>): Promise<T> {
    const response = await fetch('graphql', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query, variables }),
    });
    const result = await response.json();
    if (!response.ok || result.errors) {
      throw new Error('the server could not answer');
    }
    return result.data as T;
  }

  async incident(session: string): Promise<Incident | null> {
    const data = await this.post<{ incident: Incident | null }>(
      `query($s: ID!) { incident(session: $s) { ${FIELDS} } }`,
      { s: session },
    );
    return data.incident;
  }

  async open(fault: Fault, previous: string | null): Promise<{ session: string | null; busy: string | null }> {
    const data = await this.post<{ open: { session: string | null; busy: string | null } }>(
      'mutation($f: Fault!, $p: ID) { open(fault: $f, previous: $p) { session busy } }',
      { f: fault, p: previous },
    );
    return data.open;
  }

  async repair(session: string): Promise<Incident | null> {
    const data = await this.post<{ repair: Incident | null }>(
      `mutation($s: ID!) { repair(session: $s) { ${FIELDS} } }`,
      { s: session },
    );
    return data.repair;
  }
}
