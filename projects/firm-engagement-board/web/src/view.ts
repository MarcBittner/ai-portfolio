import type { Engagement, Stage, Task } from "./types";

export const STAGES: Stage[] = ["Waiting on client", "In progress", "In review", "Complete"];

export const byStage = (list: Engagement[]) =>
  STAGES.map((stage) => ({ stage, items: list.filter((e) => e.stage === stage) }));

export const missing = (e: Engagement) => e.documents.filter((d) => !d.received);

export const nextTask = (e: Engagement): Task | undefined => e.tasks.find((t) => !t.done);

export const blocked = (e: Engagement) => Boolean(nextTask(e)?.needs_documents) && missing(e).length > 0;

export const money = (n: number) => n.toLocaleString("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
