export const TOPICS = ['School stress', 'Friends or family', 'Sleep', 'Finding ongoing care'] as const;
export type Topic = (typeof TOPICS)[number];

export interface NewRequest {
  topic: Topic;
  message: string;
  language?: string;
}

export interface CoachingRequest extends NewRequest {
  id: string;
  key: string;
  assignedTo: 'Coach' | 'Care Navigator';
  urgent: boolean;
  attempts: number;
  createdAt: number;
  reply?: string;
}

export interface Health {
  release: '2.3.0' | '2.4.0';
  window: number;
  errors: number;
  errorRate: number;
  p95Ms: number;
  duplicatesStopped: number;
  alert: boolean;
  log: { at: number; text: string }[];
}

export interface Snapshot {
  requests: CoachingRequest[];
  health: Health;
}
