package burst;

import java.util.List;
import java.util.Locale;

public final class Sizing {
    public record Input(Integer steadyRps, Integer peakRps, Integer burstSeconds, Integer rpsPerPod,
                        Integer writers, Integer batchSize, Integer batchWriteMs, Integer keyHours) {}

    public record Plan(int minPods, int maxPods, int writerRowsPerSecond, long backlogAtPeak, Long drainSeconds,
                       long idempotencyMegabytes, List<String> warnings, String kubernetes, String k6) {}

    private static final double TARGET = 0.6;
    // Rough per-key cost in Redis: name, value and expiry bookkeeping.
    private static final int BYTES_PER_KEY = 150;

    public static Plan plan(Input in) {
        int steady = BurstRun.range("steadyRps", in.steadyRps(), 1, 100_000, 200);
        int peak = BurstRun.range("peakRps", in.peakRps(), 1, 200_000, 2000);
        int burst = BurstRun.range("burstSeconds", in.burstSeconds(), 1, 3600, 120);
        int perPod = BurstRun.range("rpsPerPod", in.rpsPerPod(), 1, 50_000, 500);
        int writers = BurstRun.range("writers", in.writers(), 1, 64, 2);
        int batch = BurstRun.range("batchSize", in.batchSize(), 1, 100_000, 500);
        int writeMs = BurstRun.range("batchWriteMs", in.batchWriteMs(), 10, 600_000, 1000);
        int hours = BurstRun.range("keyHours", in.keyHours(), 1, 168, 24);
        if (peak < steady) throw new InvalidInput("peakRps", "peakRps must not be below steadyRps");

        int min = Math.max(2, (int) Math.ceil(steady / (perPod * TARGET)));
        int max = Math.max(min, (int) Math.ceil(peak / (perPod * TARGET)));
        int rate = (int) (writers * (double) batch * 1000 / writeMs);
        long backlog = Math.max(0L, (long) (peak - rate) * burst);
        Long drain = backlog == 0 ? Long.valueOf(0) : rate > steady ? (long) Math.ceil(backlog / (double) (rate - steady)) : null;
        long megabytes = Math.max(1, (long) steady * hours * 3600 * BYTES_PER_KEY / 1_000_000);

        List<String> warnings = new java.util.ArrayList<>();
        if (rate <= steady) warnings.add("The writers cannot keep up even with steady traffic: the queue grows without end.");
        else if (drain > 900) warnings.add("After one burst the queue needs over 15 minutes to empty.");
        if (megabytes > 4000) warnings.add("The idempotency keys need more than 4 GB: keep them for fewer hours.");
        if (max > 50) warnings.add("Over 50 pods at peak: check node capacity and Redis connections first.");

        return new Plan(min, max, rate, backlog, drain, megabytes, warnings, kubernetes(min, max), k6(steady, peak, burst, perPod));
    }

    private static String kubernetes(int min, int max) {
        return String.format(Locale.US, """
                apiVersion: apps/v1
                kind: Deployment
                metadata: {name: order-intake}
                spec:
                  selector: {matchLabels: {app: order-intake}}
                  strategy: {rollingUpdate: {maxUnavailable: 0, maxSurge: 1}}
                  template:
                    metadata: {labels: {app: order-intake}}
                    spec:
                      terminationGracePeriodSeconds: 40
                      containers:
                        - name: app
                          image: order-intake:1
                          env:
                            - {name: SERVER_SHUTDOWN, value: graceful}
                            - {name: SPRING_LIFECYCLE_TIMEOUTPERSHUTDOWNPHASE, value: 25s}
                          resources: {requests: {cpu: "1", memory: 768Mi}, limits: {memory: 768Mi}}
                          readinessProbe: {httpGet: {path: /health, port: 8080}, periodSeconds: 5}
                          lifecycle: {preStop: {exec: {command: ["sleep", "10"]}}}
                ---
                apiVersion: autoscaling/v2
                kind: HorizontalPodAutoscaler
                metadata: {name: order-intake}
                spec:
                  scaleTargetRef: {apiVersion: apps/v1, kind: Deployment, name: order-intake}
                  minReplicas: %d
                  maxReplicas: %d
                  metrics:
                    - type: Resource
                      resource: {name: cpu, target: {type: Utilization, averageUtilization: 60}}
                  behavior:
                    scaleUp: {stabilizationWindowSeconds: 0}
                    scaleDown: {stabilizationWindowSeconds: 300}
                """, min, max);
    }

    private static String k6(int steady, int peak, int burst, int perPod) {
        return String.format(Locale.US, """
                import http from 'k6/http';
                import { check } from 'k6';

                const rate = (target, duration) => ({ target, duration });
                export const options = {
                  scenarios: {
                    orders: {
                      executor: 'ramping-arrival-rate', startRate: %1$d, timeUnit: '1s',
                      preAllocatedVUs: %4$d, maxVUs: %5$d,
                      stages: [rate(%1$d, '2m'), rate(%2$d, '10s'), rate(%2$d, '%3$ds'), rate(%1$d, '10s'), rate(%1$d, '3m')],
                    },
                  },
                  thresholds: { http_req_failed: ['rate<0.001'], http_req_duration: ['p(99)<250'] },
                };

                export default function () {
                  const id = `k6-${__VU}-${__ITER}`;
                  const params = { headers: { 'Content-Type': 'application/json', 'Idempotency-Key': id } };
                  const body = JSON.stringify({ orderId: id, cents: 1999 });
                  const first = http.post(`${__ENV.BASE_URL}/api/orders`, body, params);
                  check(first, { accepted: (r) => r.status === 202 });
                  if (__ITER %% 5 === 0) {
                    const again = http.post(`${__ENV.BASE_URL}/api/orders`, body, params);
                    check(again, { 'repeat not queued': (r) => r.status === 200 });
                  }
                }
                """, steady, peak, burst, Math.max(20, steady / 10), Math.max(200, peak));
    }
}
