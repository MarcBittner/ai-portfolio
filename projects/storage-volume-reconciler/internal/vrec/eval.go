package vrec

import "fmt"

type Check struct {
	Name string `json:"name"`
	OK   bool   `json:"ok"`
	Note string `json:"note"`
}

// Eval drives the seeded scenario end to end and states what must hold after each step.
func Eval() []Check {
	var out []Check
	add := func(name string, ok bool, f string, a ...any) {
		out = append(out, Check{name, ok, fmt.Sprintf(f, a...)})
	}
	c := NewCluster()
	p := c.Plan()
	add("empty cluster plans one create per claim", len(p.Actions) == 5 && p.Actions[0].Op == "create", "%d actions", len(p.Actions))
	_, rest := c.Apply(false)
	add("reconcile converges", len(rest.Actions) == 0 && len(rest.Errors) == 0, "%d actions left", len(rest.Actions))
	_, rest = c.Apply(false)
	add("second reconcile changes nothing", len(rest.Actions) == 0, "idempotent")

	for _, k := range []struct{ drift, vol, op string }{
		{"drop-export", "dataset-text", "repair-export"},
		{"shrink-quota", "ckpt-train-a", "expand"},
		{"orphan", "", "orphan"},
	} {
		_ = c.Drift(k.drift, k.vol)
		got := c.Plan()
		add("drift "+k.drift+" is detected", len(got.Actions) == 1 && got.Actions[0].Op == k.op, "plan: %v", got.Actions)
		_, rest = c.Apply(false)
		if k.op == "orphan" {
			add("orphan is not deleted without prune", len(rest.Actions) == 1, "kept")
			_, rest = c.Apply(true)
		}
		add("drift "+k.drift+" is healed", len(rest.Actions) == 0, "converged")
	}

	f := c.Diagnose()
	var sat *Finding
	for i := range f {
		if f[i].Rule == "backend-saturated" {
			sat = &f[i]
		}
	}
	add("checkpoint bursts saturate the flash backend", sat != nil && sat.Subject == "flash-1" && len(sat.Patches) == 2, "%d findings", len(f))
	if sat != nil {
		for _, pt := range sat.Patches {
			_ = c.Patch(pt)
		}
		_, rest = c.Apply(false)
		after := c.Diagnose()
		add("QoS cap from the diagnosis clears the saturation", len(rest.Actions) == 0 && len(after) == 0, "%d findings after", len(after))
	}

	_ = c.Drift("fill", "dataset-text")
	f = c.Diagnose()
	add("a full quota is diagnosed with a grow patch", len(f) == 1 && f[0].Rule == "quota-near-full" && len(f[0].Patches) == 1, "%v", f)
	_ = c.Patch(f[0].Patches[0])
	_, rest = c.Apply(false)
	add("growing the quota converges and clears the finding", len(rest.Actions) == 0 && len(c.Diagnose()) == 0, "")
	return out
}
