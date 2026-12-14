import { stringify } from "yaml";
import { LOSS_UTIL, NODE_TYPE, POD_STREAMS, type RegionPlan, type Spec } from "./model.js";

const labels = { app: "media-relay" };

export function manifests(r: RegionPlan, s: Spec): string {
  const docs = [
    {
      apiVersion: "apps/v1", kind: "Deployment",
      metadata: { name: "media-relay", namespace: "relay", labels },
      spec: {
        replicas: r.minPods,
        strategy: { type: "RollingUpdate", rollingUpdate: { maxSurge: "25%", maxUnavailable: 0 } },
        selector: { matchLabels: labels },
        template: {
          metadata: { labels, annotations: { "cluster-autoscaler.kubernetes.io/safe-to-evict": "false" } },
          spec: {
            terminationGracePeriodSeconds: s.drainSec,
            nodeSelector: { "cloud.google.com/gke-nodepool": "relay-pool" },
            topologySpreadConstraints: [{ maxSkew: 1, topologyKey: "topology.kubernetes.io/zone", whenUnsatisfiable: "DoNotSchedule", labelSelector: { matchLabels: labels } }],
            containers: [{
              name: "relay", image: `${r.region}-docker.pkg.dev/media-prod/relay/relay-node:22-ts`,
              ports: [{ containerPort: 8080, name: "http" }, { containerPort: 3478, protocol: "UDP", name: "media" }],
              resources: { requests: { cpu: "2", memory: "3Gi" }, limits: { memory: "3Gi" } },
              readinessProbe: { httpGet: { path: "/ready", port: "http" }, periodSeconds: 3, failureThreshold: 2 },
              lifecycle: { preStop: { exec: { command: ["node", "dist/drain.js", "--stop-accepting", `--wait=${Math.max(s.drainSec - 10, 5)}`] } } },
            }],
          },
        },
      },
    },
    {
      apiVersion: "autoscaling/v2", kind: "HorizontalPodAutoscaler",
      metadata: { name: "media-relay", namespace: "relay" },
      spec: {
        scaleTargetRef: { apiVersion: "apps/v1", kind: "Deployment", name: "media-relay" },
        minReplicas: r.minPods, maxReplicas: r.maxPods,
        metrics: [{ type: "Pods", pods: { metric: { name: "active_streams" }, target: { type: "AverageValue", averageValue: String(r.perPodTarget) } } }],
        behavior: {
          scaleUp: { stabilizationWindowSeconds: 0, policies: [{ type: "Percent", value: 100, periodSeconds: 15 }] },
          scaleDown: { stabilizationWindowSeconds: 600, policies: [{ type: "Pods", value: 2, periodSeconds: 120 }] },
        },
      },
    },
    { apiVersion: "policy/v1", kind: "PodDisruptionBudget", metadata: { name: "media-relay", namespace: "relay" }, spec: { maxUnavailable: "10%", selector: { matchLabels: labels } } },
    {
      apiVersion: "v1", kind: "Service", metadata: { name: "media-relay-udp", namespace: "relay" },
      spec: { type: "LoadBalancer", externalTrafficPolicy: "Local", selector: labels, ports: [{ name: "media", port: 3478, protocol: "UDP" }] },
    },
  ];
  return docs.map((d) => stringify(d)).join("---\n");
}

export function nodePool(r: RegionPlan): string {
  return [
    `gcloud container node-pools create relay-pool --cluster=relay-${r.region} --region=${r.region}`,
    `  --machine-type=${NODE_TYPE} --enable-autoscaling --total-min-nodes=${Math.ceil(r.minPods / 3)} --total-max-nodes=${r.nodes}`,
    `  --node-locations=${r.region}-a,${r.region}-b,${r.region}-c --max-surge-upgrade=1 --max-unavailable-upgrade=0`,
    `  --node-taints=dedicated=relay:NoSchedule`,
  ].join(" \\\n");
}

export const exporterSource = `import { createServer } from "node:http";
import { sessions } from "./sessions.js";

const CAP = ${POD_STREAMS};
createServer((req, res) => {
  if (req.url === "/metrics") {
    res.end(\`active_streams \${sessions.size}\\nstream_capacity \${CAP}\\n\`);
  } else if (req.url === "/ready") {
    res.writeHead(sessions.size < CAP * ${LOSS_UTIL} && !sessions.draining ? 200 : 503).end();
  } else res.writeHead(404).end();
}).listen(8080);
`;
