package fleet

import (
	"fmt"
	"strings"
)

// Facts returns what a model may say about this environment and the template used when no model answers.
func (e *Environment) Facts(kind string) (facts, fallback string, ok bool) {
	s := e.Intake.Spec
	switch kind {
	case "rca":
		i := e.Incident
		if i == nil {
			return "", "", false
		}
		facts = fmt.Sprintf("Upgrade from Kubernetes %s to %s. The probe error rate reached %.1f percent against a limit of %.1f percent after %d of %d nodes moved. Cause: %s. Workloads were rolled back to the old node pool. Corrective action: the upgrade precheck will start one new node and require a passing mutual TLS call before any drain.",
			i.From, i.To, i.ErrorPct, i.LimitPct, i.NodesMoved, i.NodesTotal, i.Cause)
		fallback = fmt.Sprintf("During the upgrade from %s to %s the error rate reached %.1f%% (limit %.1f%%) after %d of %d nodes moved, and the rollout rolled itself back. Cause: %s. Fix: the precheck will now prove a mutual TLS call from one new node before any drain.",
			i.From, i.To, i.ErrorPct, i.LimitPct, i.NodesMoved, i.NodesTotal, i.Cause)
		return facts, fallback, true
	case "security":
		var open []string
		for _, f := range e.Plan.Findings {
			open = append(open, f.Detail+" "+f.Fix)
		}
		need := "We need nothing from you except approval of this plan."
		if len(open) > 0 {
			need = "Before we can apply anything: " + strings.Join(open, " ")
		}
		where := "a dedicated deployment in your own " + strings.ToUpper(s.Cloud) + " account"
		if !e.dedicated() {
			where = "a tenant on our shared " + strings.ToUpper(s.Cloud) + " platform"
		}
		var guard map[string]string
		for _, m := range e.Plan.Modules {
			if m.Name == "guardrails" {
				guard = m.Vars
			}
		}
		build := fmt.Sprintf("We will build %s in %s from %d standard modules.", where, s.Region, len(e.Plan.Modules))
		safe := fmt.Sprintf("Network traffic is denied by default, data is encrypted with a %s-managed key, and audit logs are kept for %s days.", guard["kms_key"], guard["audit_retention_days"])
		fallback = build + " " + safe + " " + need
		return fallback, fallback, true
	}
	return "", "", false
}
