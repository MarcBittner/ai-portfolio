// Package gate decides promote, hold or rollback for a canary by comparing canary pods with baseline pods.
package gate

import (
	"fmt"
	"math"

	"rolloutgate/internal/burn"
)

const (
	MinCanaryRequests = 300
	RollbackZ         = 3.0
	HoldZ             = 1.5
)

type Decision struct {
	Action     string  `json:"action"` // promote, hold, rollback, revert, none
	Reason     string  `json:"reason"`
	CanaryPct  float64 `json:"canaryErrPct"`
	BasePct    float64 `json:"baselineErrPct"`
	Z          float64 `json:"z"`
	CanaryReqs int     `json:"canaryRequests"`
}

func sum(s burn.Series, from, to int) (t, e int) {
	for i := from; i <= to; i++ {
		t += s.Total[i]
		e += s.Err[i]
	}
	return
}

func pct(x float64) float64 { return math.Round(x*10000) / 100 }

// Decide runs a one-sided two-proportion z test over the trailing window. paging says whether the SLO rules fire.
func Decide(canary, base *burn.Series, end, window int, paging bool) Decision {
	if canary == nil {
		if paging {
			return Decision{Action: "revert", Reason: "no baseline pods are left to compare with; revert the change through Git"}
		}
		return Decision{Action: "none", Reason: "no rollout in progress"}
	}
	from := end - window + 1
	ct, ce := sum(*canary, from, end)
	bt, be := sum(*base, from, end)
	d := Decision{CanaryReqs: ct}
	if ct > 0 {
		d.CanaryPct = pct(float64(ce) / float64(ct))
	}
	if bt > 0 {
		d.BasePct = pct(float64(be) / float64(bt))
	}
	if ct < MinCanaryRequests || bt == 0 {
		d.Action, d.Reason = "hold", fmt.Sprintf("only %d canary requests so far, need %d", ct, MinCanaryRequests)
		return d
	}
	p1, p2 := float64(ce)/float64(ct), float64(be)/float64(bt)
	p := float64(ce+be) / float64(ct+bt)
	se := math.Sqrt(p * (1 - p) * (1/float64(ct) + 1/float64(bt)))
	if se > 0 {
		d.Z = math.Round((p1-p2)/se*10) / 10
	}
	switch {
	case d.Z >= RollbackZ:
		d.Action, d.Reason = "rollback", fmt.Sprintf("canary errors are significantly above baseline (z=%.1f, limit %.1f)", d.Z, RollbackZ)
	case d.Z >= HoldZ:
		d.Action, d.Reason = "hold", fmt.Sprintf("canary looks worse than baseline but not conclusively (z=%.1f)", d.Z)
	default:
		d.Action, d.Reason = "promote", fmt.Sprintf("canary matches baseline (z=%.1f)", d.Z)
	}
	return d
}
