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
		var mods, asks []string
		for _, m := range e.Plan.Modules {
			mods = append(mods, m.Name)
		}
		for _, f := range e.Plan.Findings {
			asks = append(asks, f.Code+": "+f.Fix)
		}
		open := "none"
		if len(asks) > 0 {
			open = strings.Join(asks, " ")
		}
		model := "a dedicated deployment in your own cloud account"
		if !e.dedicated() {
			model = "a tenant on the shared platform"
		}
		facts = fmt.Sprintf("We will provision %s on %s in region %s. Standard modules, in order: %s. Open items: %s",
			model, strings.ToUpper(s.Cloud), s.Region, strings.Join(mods, ", "), open)
		fallback = fmt.Sprintf("We plan %s on %s in %s, built from %d standard modules. Open items before we can apply: %s",
			model, strings.ToUpper(s.Cloud), s.Region, len(mods), open)
		return facts, fallback, true
	}
	return "", "", false
}
