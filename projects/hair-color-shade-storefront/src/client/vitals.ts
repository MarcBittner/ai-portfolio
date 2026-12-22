import { reactive } from "vue";
import { onCLS, onFCP, onINP, onLCP, onTTFB, type Metric } from "web-vitals";

export const vitals = reactive<Record<string, { value: number; rating: string }>>({});

export function watchVitals() {
  const keep = (m: Metric) => {
    vitals[m.name] = { value: m.value, rating: m.rating };
  };
  onTTFB(keep);
  onFCP(keep);
  onLCP(keep, { reportAllChanges: true });
  onCLS(keep, { reportAllChanges: true });
  onINP(keep, { reportAllChanges: true });
}
