package preflight

import "slices"

const goodValues = `global:
  imageRegistry: registry.internal/ci
  trustedCAs: [corp-root-ca]
persistence:
  storageClass: fast-ssd
securityContext:
  runAsNonRoot: true
telemetry:
  otlpEndpoint: http://otel-collector.observability.svc:4317
`

// Baseline is a healthy air-gapped upgrade; samples and eval cases are faults injected into it.
func Baseline() Install {
	return Install{
		ID: "healthy", Name: "Prepared cluster (control)", From: "4.7",
		Situation: "Air-gapped upgrade from 4.7 with everything in place.",
		Cluster: Cluster{KubeMinor: 34, AirGapped: true, Mirror: "registry.internal/ci", MirrorImages: slices.Clone(Target.Images), StorageClasses: []string{"fast-ssd"},
			FreeMemoryGi: 40, RestrictedPods: true, StoreIssuer: privCA, BackupAgeHours: 3},
		Values:  goodValues,
		Rollout: healthyRollout(),
	}
}

func healthyRollout() []Status {
	var out []Status
	for _, c := range []string{"postgres", "migrator", "api", "web", "scheduler", "artifacts", "dispatcher", "otel-collector"} {
		state := "Running"
		if c == "migrator" {
			state = "Completed"
		}
		out = append(out, Status{c, true, state, ""})
	}
	return out
}

// Fail marks one workload as failed in a rollout.
func Fail(in *Install, component, state, log string) {
	for i := range in.Rollout {
		if in.Rollout[i].Component == component {
			in.Rollout[i] = Status{component, false, state, log}
		}
	}
}

func Samples() []Install {
	bank := Baseline()
	bank.ID, bank.Name, bank.From = "regulated", "Regulated bank, failed upgrade", "4.5"
	bank.Situation = "Air-gapped. Upgrade from 4.5 timed out and seven workloads are in trouble. Where do you start?"
	bank.Cluster.BackupAgeHours = 70
	// The required stop at 4.7 supports nothing newer than 1.33, so this cluster can make both hops.
	bank.Cluster.KubeMinor = 33
	bank.Values = `global:
  imageRegistry: registry.internal/ci
  trustedCAs: []
persistence:
  storageClass: fast-ssd
securityContext:
  runAsNonRoot: true
telemetry:
  otlpEndpoint: https://ingest.vendor-telemetry.example:4317
`
	Fail(&bank, "migrator", "Error (BackoffLimitExceeded)", `ERROR: relation "pipeline_runs_v2" does not exist (SQLSTATE 42P01)`)
	Fail(&bank, "api", "Init:CrashLoopBackOff", "waiting for schema migration to complete")
	Fail(&bank, "web", "CrashLoopBackOff", "upstream api: connection refused")
	Fail(&bank, "scheduler", "CrashLoopBackOff", "dial tcp api:8080: connection refused")
	Fail(&bank, "artifacts", "CrashLoopBackOff", "x509: certificate signed by unknown authority")
	Fail(&bank, "dispatcher", "CrashLoopBackOff", "artifact service unavailable")
	Fail(&bank, "otel-collector", "Running, not exporting", "otlp export failed: context deadline exceeded")

	odd := Baseline()
	odd.ID, odd.Name, odd.From = "unfamiliar", "Unfamiliar cluster shape", ""
	odd.Situation = "First install on a cluster nobody on the vendor side has seen: different storage class, restricted pods, one image never mirrored."
	odd.Cluster.StorageClasses = []string{"ceph-block"}
	odd.Cluster.MirrorImages = slices.DeleteFunc(odd.Cluster.MirrorImages, func(s string) bool { return s == "dispatcher:4.8" })
	odd.Values = `global:
  imageRegistry: registry.internal/ci
  trustedCAs: [corp-root-ca]
persistence:
  storageClass: fast-ssd
securityContext:
  runAsNonRoot: true
telemetry:
  otlpEndpoint: http://otel-collector.observability.svc:4317
`
	Fail(&odd, "postgres", "Pending", "0/6 nodes available: pod has unbound immediate PersistentVolumeClaims")
	Fail(&odd, "migrator", "Pending", "waiting for postgres")
	Fail(&odd, "api", "Init:0/1", "waiting for schema migration to complete")
	Fail(&odd, "dispatcher", "ImagePullBackOff", "failed to pull registry.internal/ci/dispatcher:4.8: manifest unknown")

	mystery := Baseline()
	mystery.ID, mystery.Name = "unexplained", "Every check passes, still failing"
	mystery.Situation = "The cluster looks right but one workload keeps restarting. The tool should not guess."
	Fail(&mystery, "scheduler", "CrashLoopBackOff", "exit code 139")

	return []Install{bank, odd, mystery, Baseline()}
}

func Find(id string) (Install, bool) {
	for _, s := range Samples() {
		if s.ID == id {
			return s, true
		}
	}
	return Install{}, false
}

const SampleService = `name: test-insights
images: [insights-api:4.8, insights-worker:4.8]
offlineBundleImages: [insights-api:4.8]
memoryRequestMi: 512
runAsNonRoot: true
openTelemetry: false
requiredEgress: [api.model-provider.example]
migrations:
  - name: drop-legacy-results-table
    worksWithPreviousRelease: false
`

const FixedService = `name: test-insights
images: [insights-api:4.8, insights-worker:4.8]
offlineBundleImages: [insights-api:4.8, insights-worker:4.8]
memoryRequestMi: 512
runAsNonRoot: true
openTelemetry: true
requiredEgress: []
migrations:
  - name: add-results-v2-table
    worksWithPreviousRelease: true
`
