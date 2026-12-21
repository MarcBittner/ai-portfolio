export interface Fact { id: number; key: string; label: string; currentValue: string }
export interface Suggestion {
  id: number; lessonId: number; lessonTitle: string; courseTitle: string; kind: string;
  factLabel: string; foundValue: string; newValue: string; before: string; draft: string;
  draftSource: string; draftLabel: string; status: string;
}
export interface Lesson { id: number; kind: string; title: string; body: string; pending: number }
export interface Course { id: number; title: string; lessons: Lesson[]; pending: number }
export interface Audit { id: number; action: string; lessonTitle: string; note: string }
export interface Job { id: number; kind: string; status: string; result: string }
export interface Desk {
  facts: Fact[]; suggestions: Suggestion[]; courses: Course[]; audit: Audit[]; jobs: Job[];
}
