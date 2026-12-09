package sim

import "fmt"

const slo = 0.999

// Guided lists the four scenarios shown first in the page.
func Guided() []Spec {
	return []Spec{
		{
			ID: "canary-bad-image", Title: "Canary on a new booking API image fails bookings", Service: "booking-api", SLO: slo, Seed: 11, BaseRPM: 900,
			Blurb:  "A GitOps sync put a new booking-api image on 20% of patient booking requests 14 minutes ago. Unrelated changes sit nearby.",
			Phases: []Phase{{Minutes - 14, Minutes, 0.40, "canary"}},
			Canary: &Canary{Minutes - 14, Minutes, 0.20},
			Events: []Event{
				ev("E1", 14, "gitops_sync", "booking-api", "canary", "Argo CD sync booking-api -> image v2.14.0 (canary 20%)"),
				ev("E2", 95, "config_merge", "marketing-site", "all", "Merge: marketing-site banner text"),
				ev("E3", 400, "scale", "booking-api", "all", "HPA raised booking-api max replicas 12 -> 16"),
				ev("E4", 6, "gitops_sync", "provider-calendar-sync", "all", "Argo CD sync provider-calendar-sync -> image v9.2.1"),
			},
			Truth: Truth{"page", "E1", "rollback", []string{"E2", "E3", "E4"}},
		},
		{
			ID: "node-drain-blip", Title: "Seven-minute spike while nodes are patched", Service: "booking-api", SLO: slo, Seed: 22, BaseRPM: 900,
			Blurb:  "Booking errors jump to 5% for seven minutes while a node pool drains for patching. The short window screams; the long one does not.",
			Phases: []Phase{{Minutes - 7, Minutes, 0.05, "all"}},
			Events: []Event{
				ev("E1", 8, "infra_event", "booking-api", "all", "Node pool np-2 drained for monthly OS patching"),
				ev("E2", 120, "gitops_sync", "booking-api", "all", "Argo CD sync booking-api -> image v2.13.4"),
				ev("E3", 700, "config_merge", "booking-api", "all", "Merge: booking-api request timeout 5s -> 8s"),
			},
			Truth: Truth{"none", "E1", "none", []string{"E2", "E3"}},
		},
		{
			ID: "slow-config-leak", Title: "Slow burn from an edge config change 36 hours ago", Service: "booking-api", SLO: slo, Seed: 33, BaseRPM: 900,
			Blurb:  "Nothing pages, but 0.4% of booking requests have failed for a day and a half. A newer deploy is not the cause.",
			Phases: []Phase{{Minutes - 2160, Minutes, 0.004, "all"}},
			Events: []Event{
				ev("E1", 2159, "config_merge", "booking-api", "all", "Merge: Terraform edge route for booking-api, upstream connections 40 -> 12"),
				ev("E2", 2400, "config_merge", "insurance-eligibility", "all", "Merge: insurance-eligibility retry backoff"),
				ev("E3", 130, "gitops_sync", "booking-api", "all", "Argo CD sync booking-api -> image v2.13.4"),
				ev("E4", 3000, "scale", "booking-api", "all", "HPA lowered booking-api min replicas 6 -> 4"),
			},
			Truth: Truth{"ticket", "E1", "none", []string{"E2", "E3", "E4"}},
		},
		{
			ID: "full-rollout-migration", Title: "Full rollout with a bad appointment-slot migration", Service: "booking-api", SLO: slo, Seed: 44, BaseRPM: 900,
			Blurb:  "An appointment-slot schema change rolled to 100% twenty minutes ago and 15% of bookings fail. There is no baseline pod left to compare with.",
			Phases: []Phase{{Minutes - 20, Minutes, 0.15, "all"}},
			Events: []Event{
				ev("E1", 20, "gitops_sync", "booking-api", "all", "Argo CD sync booking-api -> image v2.15.0 + slot migration 0042 (100%)"),
				ev("E2", 18, "config_merge", "marketing-site", "all", "Merge: marketing-site nav links"),
				ev("E3", 300, "gitops_sync", "insurance-eligibility", "all", "Argo CD sync insurance-eligibility -> image v4.1.0"),
				ev("E4", 5, "scale", "booking-api", "all", "HPA raised booking-api max replicas 16 -> 20 (reacting to the incident)"),
			},
			Truth: Truth{"page", "E1", "revert", []string{"E2", "E3", "E4"}},
		},
	}
}

// Corpus is the labelled evaluation set: the four guided cases plus generated variants of every class.
func Corpus() []Spec {
	out := Guided()
	for i := 0; i < 4; i++ {
		frac := []float64{0.10, 0.15, 0.25, 0.30}[i]
		rate := []float64{0.60, 0.50, 0.30, 0.25}[i]
		ago := []int{16, 14, 17, 25}[i]
		out = append(out, Spec{
			ID: fmt.Sprintf("gen-canary-%d", i+1), Title: "generated bad canary", Service: "booking-api", SLO: slo, Seed: uint32(100 + i), BaseRPM: 700 + float64(i)*150,
			Phases: []Phase{{Minutes - ago, Minutes, rate, "canary"}},
			Canary: &Canary{Minutes - ago, Minutes, frac},
			Events: []Event{
				ev("E1", ago, "gitops_sync", "booking-api", "canary", "sync booking-api canary"),
				ev("E2", ago-3, "gitops_sync", "provider-search", "all", "sync provider-search (after onset, other service)"),
				ev("E3", ago+240, "config_merge", "booking-api", "all", "older booking-api config merge"),
			},
			Truth: Truth{"page", "E1", "rollback", []string{"E2", "E3"}},
		})
	}
	for i := 0; i < 3; i++ {
		rate := []float64{0.20, 0.12, 0.08}[i]
		ago := []int{18, 25, 40}[i]
		out = append(out, Spec{
			ID: fmt.Sprintf("gen-full-%d", i+1), Title: "generated full rollout", Service: "booking-api", SLO: slo, Seed: uint32(200 + i), BaseRPM: 800,
			Phases: []Phase{{Minutes - ago, Minutes, rate, "all"}},
			Events: []Event{
				ev("E1", ago, "gitops_sync", "booking-api", "all", "sync booking-api full"),
				ev("E2", ago+60, "config_merge", "booking-api", "all", "booking-api config merge"),
				ev("E3", ago-4, "scale", "booking-api", "all", "HPA reaction after onset"),
			},
			Truth: Truth{"page", "E1", "revert", []string{"E2", "E3"}},
		})
	}
	for i := 0; i < 3; i++ {
		rate := []float64{0.0035, 0.005, 0.0045}[i]
		ago := []int{1800, 2400, 2700}[i]
		out = append(out, Spec{
			ID: fmt.Sprintf("gen-leak-%d", i+1), Title: "generated slow leak", Service: "booking-api", SLO: slo, Seed: uint32(300 + i), BaseRPM: 800,
			Phases: []Phase{{Minutes - ago, Minutes, rate, "all"}},
			Events: []Event{
				ev("E1", ago, "config_merge", "booking-api", "all", "booking-api config merge"),
				ev("E2", ago-600, "gitops_sync", "booking-api", "all", "booking-api sync after onset"),
				ev("E3", ago+200, "config_merge", "insurance-eligibility", "all", "insurance-eligibility config merge"),
			},
			Truth: Truth{"ticket", "E1", "none", []string{"E2", "E3"}},
		})
	}
	for i := 0; i < 3; i++ {
		mins := []int{4, 6, 8}[i]
		rate := []float64{0.08, 0.05, 0.03}[i]
		out = append(out, Spec{
			ID: fmt.Sprintf("gen-blip-%d", i+1), Title: "generated short blip", Service: "booking-api", SLO: slo, Seed: uint32(400 + i), BaseRPM: 800,
			Phases: []Phase{{Minutes - mins, Minutes, rate, "all"}},
			Events: []Event{
				ev("E1", mins+1, "infra_event", "booking-api", "all", "node drain"),
				ev("E2", 150, "gitops_sync", "booking-api", "all", "booking-api sync 2h earlier"),
			},
			Truth: Truth{"none", "E1", "none", []string{"E2"}},
		})
	}
	for i := 0; i < 2; i++ {
		out = append(out, Spec{
			ID: fmt.Sprintf("gen-healthy-%d", i+1), Title: "generated healthy control", Service: "booking-api", SLO: slo, Seed: uint32(500 + i), BaseRPM: 800,
			Events: []Event{ev("E1", 60, "gitops_sync", "booking-api", "all", "routine booking-api sync"), ev("E2", 300, "config_merge", "booking-api", "all", "routine config merge")},
			Truth:  Truth{"none", "", "none", []string{"E1", "E2"}},
		})
	}
	return out
}
