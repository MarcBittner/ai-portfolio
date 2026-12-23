package main

import (
	"encoding/json"
	"fmt"
	"math"
	"strings"
)

type Plan struct {
	ResourceChanges []struct {
		Address string `json:"address"`
		Type    string `json:"type"`
		Change  struct {
			Actions []string       `json:"actions"`
			Before  map[string]any `json:"before"`
			After   map[string]any `json:"after"`
		} `json:"change"`
	} `json:"resource_changes"`
}

type Finding struct {
	Level string `json:"level"` // block, caution
	Where string `json:"where"`
	Why   string `json:"why"`
	Fix   string `json:"fix"`
}

type Verdict struct {
	Decision string    `json:"decision"` // hold, canary, ship
	Summary  string    `json:"summary"`
	Findings []Finding `json:"findings"`
	Changes  int       `json:"changes"`
}

var stateful = map[string]bool{
	"aws_db_instance": true, "aws_rds_cluster": true, "aws_dynamodb_table": true,
	"aws_s3_bucket": true, "aws_elasticache_replication_group": true, "aws_efs_file_system": true,
}

var gpuHourly = map[string]float64{"g5.xlarge": 1.006, "g5.2xlarge": 1.212, "g5.12xlarge": 5.672}

func ParsePlan(raw []byte) (Plan, error) {
	var p Plan
	if err := json.Unmarshal(raw, &p); err != nil {
		return p, fmt.Errorf("not valid JSON: %w", err)
	}
	if len(p.ResourceChanges) == 0 {
		return p, fmt.Errorf("no resource_changes found; paste the output of `terraform show -json`")
	}
	return p, nil
}

func PlanFindings(p Plan) []Finding {
	var out []Finding
	add := func(level, where, why, fix string) { out = append(out, Finding{level, where, why, fix}) }
	for _, rc := range p.ResourceChanges {
		deletes := false
		for _, a := range rc.Change.Actions {
			deletes = deletes || a == "delete"
		}
		if deletes && stateful[rc.Type] {
			add("block", rc.Address, "The plan deletes or replaces a data store. Live data in it would be lost.",
				"Create the new store beside the old one, move traffic, remove the old one in a later release.")
		}
		after := rc.Change.After
		if after == nil {
			continue
		}
		if rc.Type == "aws_security_group_rule" || rc.Type == "aws_vpc_security_group_ingress_rule" {
			port, _ := after["from_port"].(float64)
			open := after["cidr_ipv4"] == "0.0.0.0/0"
			if list, ok := after["cidr_blocks"].([]any); ok {
				for _, c := range list {
					open = open || c == "0.0.0.0/0"
				}
			}
			if open && after["type"] != "egress" && port != 443 {
				add("block", rc.Address, fmt.Sprintf("Port %d is open to the whole internet.", int(port)),
					"Allow only the service's own security group or the private network range.")
			}
		}
		if policy, ok := after["policy"].(string); ok && wildcard(policy) {
			add("block", rc.Address, "The access policy allows every action of a service, or every action on everything.",
				"List the actions the service calls and the resources it owns.")
		}
		if env, ok := after["environment"].(map[string]any); ok {
			for k, v := range env {
				s, _ := v.(string)
				u := strings.ToUpper(k)
				if (strings.Contains(u, "SECRET") || strings.Contains(u, "PASSWORD") || strings.Contains(u, "TOKEN")) &&
					s != "" && !strings.HasPrefix(s, "arn:aws:secretsmanager:") {
					add("block", rc.Address, "A secret is written in plain text in "+k+".",
						"Store it in Secrets Manager and pass the ARN.")
				}
			}
		}
		if scaling, ok := after["scaling_config"].([]any); ok && len(scaling) > 0 {
			now := nodes(after)
			was := nodes(rc.Change.Before)
			if types, ok := after["instance_types"].([]any); ok && len(types) > 0 && now > was {
				name, _ := types[0].(string)
				if rate, known := gpuHourly[name]; known {
					add("caution", rc.Address, fmt.Sprintf("Adds %d %s GPU nodes, about $%s more per month.",
						int(now-was), name, thousands(math.Round((now-was)*rate*730))),
						"Confirm the capacity plan, or scale on queue depth with a lower floor.")
				}
			}
		}
		if r, ok := after["replicas"].(float64); ok && r < 2 {
			add("caution", rc.Address, "A single replica: one node failure takes the service down.", "Run at least two replicas.")
		}
	}
	return out
}

func nodes(m map[string]any) float64 {
	list, _ := m["scaling_config"].([]any)
	if len(list) == 0 {
		return 0
	}
	c, _ := list[0].(map[string]any)
	n, _ := c["desired_size"].(float64)
	return n
}

func thousands(f float64) string {
	s := fmt.Sprintf("%.0f", f)
	for i := len(s) - 3; i > 0; i -= 3 {
		s = s[:i] + "," + s[i:]
	}
	return s
}

func wildcard(policy string) bool {
	var doc struct {
		Statement []struct {
			Effect   string
			Action   any
			Resource any
		}
	}
	if json.Unmarshal([]byte(policy), &doc) != nil {
		return false
	}
	for _, s := range doc.Statement {
		if s.Effect != "Allow" {
			continue
		}
		for _, a := range strs(s.Action) {
			if a == "*" || strings.HasSuffix(a, ":*") {
				return true
			}
		}
	}
	return false
}

func strs(v any) []string {
	switch t := v.(type) {
	case string:
		return []string{t}
	case []any:
		var out []string
		for _, x := range t {
			if s, ok := x.(string); ok {
				out = append(out, s)
			}
		}
		return out
	}
	return nil
}

// Review combines the plan, the service's error budget and its production readiness.
func Review(p Plan, s Service) Verdict {
	f := PlanFindings(p)
	for _, c := range []struct {
		ok         bool
		what, todo string
	}{
		{s.Runbook, "No runbook for the on-call engineer.", "Write the runbook and link it from the alert."},
		{s.Alerts, "No burn-rate alert, so a bad release would be found by customers.", "Add fast and slow burn-rate alerts."},
		{s.Rollback, "No tested way back.", "Rehearse the rollback in staging."},
	} {
		if !c.ok {
			f = append(f, Finding{"block", s.Name + " readiness", c.what, c.todo})
		}
	}
	left := s.BudgetLeft()
	if left <= 0 {
		f = append(f, Finding{"block", s.Name + " error budget", "The monthly error budget is spent.",
			"Ship reliability fixes only until the budget recovers."})
	} else if left < 0.25 {
		f = append(f, Finding{"caution", s.Name + " error budget",
			fmt.Sprintf("Only %.0f%% of this month's error budget is left.", left*100), "Release in small steps and watch each one."})
	}
	v := Verdict{Decision: "ship", Findings: f, Changes: len(p.ResourceChanges)}
	blocks := 0
	for _, x := range f {
		if x.Level == "block" {
			blocks++
		}
	}
	switch {
	case blocks > 0:
		v.Decision, v.Summary = "hold", fmt.Sprintf("Hold. %d thing(s) must be fixed before this can release.", blocks)
	case len(f) > 0 || s.Tier == 1:
		v.Decision, v.Summary = "canary", "Release in steps: 5%, 25%, 50%, 100%, with automatic rollback."
	default:
		v.Summary = "Safe to release in one step."
	}
	return v
}
