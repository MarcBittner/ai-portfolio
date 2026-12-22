// Package promo promotes a release across a multi-region fleet and keeps each cluster on the version it was given.
package promo

import (
	"errors"
	"fmt"
	"strings"
)

const (
	PhaseHealthy     = "Healthy"
	PhaseOutOfSync   = "OutOfSync"
	PhaseProgressing = "Progressing"
	PhaseDegraded    = "Degraded"

	StatusAwaiting   = "AwaitingApproval"
	StatusRolling    = "Rolling"
	StatusHalted     = "Halted"
	StatusFrozen     = "Frozen"
	StatusComplete   = "Complete"
	StatusRolledBack = "RolledBack"
)

var Stages = []string{"dev", "staging", "prod"}

// MaxParallel bounds how many clusters of one wave change at the same time.
const MaxParallel = 2

type Cluster struct {
	Name     string `json:"name"`
	Region   string `json:"region"`
	Stage    string `json:"stage"`
	Wave     int    `json:"wave"`
	Desired  string `json:"desired"`
	Live     string `json:"live"`
	Phase    string `json:"phase"`
	Message  string `json:"message"`
	Attempts int    `json:"attempts"`
}

type Promotion struct {
	ID          int64  `json:"id"`
	Version     string `json:"version"`
	Stage       string `json:"stage"`
	Status      string `json:"status"`
	Reason      string `json:"reason"`
	RequestedBy string `json:"requestedBy"`
	ApprovedBy  string `json:"approvedBy"`
}

func (p Promotion) Open() bool {
	return p.Status != StatusComplete && p.Status != StatusRolledBack
}

var ErrRefused = errors.New("refused")

func refuse(format string, a ...any) error {
	return fmt.Errorf("%w: "+format, append([]any{ErrRefused}, a...)...)
}

// CanPromote is the gate a request must pass before a promotion exists.
func CanPromote(version, stage string, fleet []Cluster, open []Promotion) error {
	idx := -1
	for i, s := range Stages {
		if s == stage {
			idx = i
		}
	}
	if idx < 0 {
		return refuse("unknown stage %q", stage)
	}
	for _, p := range open {
		if p.Stage == stage && p.Open() {
			return refuse("%s already has an open promotion of %s; finish or roll it back first", stage, p.Version)
		}
	}
	behind := false
	for _, c := range fleet {
		if c.Stage == stage && c.Desired != version {
			behind = true
		}
	}
	if !behind {
		return refuse("every %s cluster is already on %s", stage, version)
	}
	if idx == 0 {
		return nil
	}
	prev := Stages[idx-1]
	var missing []string
	for _, c := range fleet {
		if c.Stage == prev && (c.Live != version || c.Phase != PhaseHealthy) {
			missing = append(missing, c.Name)
		}
	}
	if len(missing) > 0 {
		return refuse("%s is not verified in %s yet (%s)", version, prev, strings.Join(missing, ", "))
	}
	return nil
}

// NeedsApproval is true where a change reaches customers.
func NeedsApproval(stage string) bool { return stage == "prod" }

func CanApprove(p Promotion, actor string) error {
	if p.Status != StatusAwaiting {
		return refuse("promotion %d is not waiting for approval", p.ID)
	}
	if actor == p.RequestedBy {
		return refuse("the person who requested a production change cannot approve it")
	}
	return nil
}

type Step struct {
	Status string
	Reason string
	Apply  []string
}

// Plan decides the next move of a promotion from observed state only, so it is safe to run any number of times.
func Plan(p Promotion, fleet []Cluster, frozen map[string]bool) Step {
	var target []Cluster
	for _, c := range fleet {
		if c.Stage == p.Stage {
			target = append(target, c)
		}
	}
	for _, c := range target {
		if c.Desired == p.Version && c.Phase == PhaseDegraded {
			return Step{Status: StatusHalted, Reason: fmt.Sprintf("%s failed its health check: %s. No further cluster will be changed.", c.Name, c.Message)}
		}
	}
	wave := 0
	for _, c := range target {
		done := c.Desired == p.Version && c.Live == p.Version && c.Phase == PhaseHealthy
		if !done && (wave == 0 || c.Wave < wave) {
			wave = c.Wave
		}
	}
	if wave == 0 {
		return Step{Status: StatusComplete, Reason: "every " + p.Stage + " cluster is healthy on " + p.Version}
	}
	busy := 0
	var next []Cluster
	for _, c := range target {
		if c.Wave != wave {
			continue
		}
		if c.Desired != p.Version {
			next = append(next, c)
		} else if c.Phase != PhaseHealthy || c.Live != p.Version {
			busy++
		}
	}
	step := Step{Status: StatusRolling, Reason: fmt.Sprintf("wave %d in progress", wave)}
	for _, c := range next {
		if frozen[c.Region] {
			step.Status, step.Reason = StatusFrozen, fmt.Sprintf("change freeze on %s holds wave %d", c.Region, wave)
			continue
		}
		if busy+len(step.Apply) < MaxParallel {
			step.Apply = append(step.Apply, c.Name)
		}
	}
	return step
}

// HealthCheck stands in for readiness probes: one seeded release is missing a setting that only EU clusters read.
func HealthCheck(version, region string) (bool, string) {
	if version == "v2.4.0" && strings.HasPrefix(region, "eu-") {
		return false, "readiness probe failed, EU_TAX_ENDPOINT is not set"
	}
	return true, ""
}

// Manifest is the Argo CD Application that states what a cluster should run.
func Manifest(c Cluster) string {
	return fmt.Sprintf(`apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: payments-api-%[1]s
  namespace: argocd
spec:
  project: %[2]s
  source:
    repoURL: https://git.example.com/platform/deployments.git
    path: apps/payments-api/overlays/%[1]s
    targetRevision: %[3]s
  destination:
    name: %[1]s
    namespace: payments
  syncPolicy:
    automated:
      prune: true
      selfHeal: true
`, c.Name, c.Stage, c.Desired)
}
