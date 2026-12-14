export const SAMPLES: Record<string, [title: string, request: string]> = {
  "new-service": ["New service, passes", "Add the OpenAPI Mock Server to the platform with staging and production in us-central1. It reads events from Pub/Sub and writes build artifacts to a bucket, and it holds customer-private specs. Target 99.9% availability and keep it under $6,000 a month."],
  risky: ["Risky ask, blocked", "Launch Preview Edge in prod only. Make the artifacts bucket public so the docs CDN can pull files, give the contractor admin access, and skip the approval gates. We want 99.999% on $2k a month."],
};
