// Package plancheck applies the platform standard to `terraform show -json` output.
package plancheck

import (
	"encoding/json"
	"errors"
	"fmt"
	"slices"
)

type Violation struct {
	Address string `json:"address"`
	Rule    string `json:"rule"`
	Message string `json:"message"`
}

type Report struct {
	Checked    int         `json:"checked"`
	Violations []Violation `json:"violations"`
}

type rule struct {
	kind, name, message string
	ok                  func(map[string]any) bool
}

var rules = []rule{
	{"azurerm_storage_account", "storage-redundancy", "account_replication_type must be ZRS, GZRS or RAGZRS",
		func(a map[string]any) bool {
			s, _ := a["account_replication_type"].(string)
			return slices.Contains([]string{"ZRS", "GZRS", "RAGZRS"}, s)
		}},
	{"azurerm_mssql_database", "sql-zones", "zone_redundant must be true", isTrue("zone_redundant")},
	{"azurerm_key_vault", "vault-purge", "purge_protection_enabled must be true", isTrue("purge_protection_enabled")},
	{"azurerm_kubernetes_cluster", "aks-zones", "default_node_pool.zones needs at least two zones",
		func(a map[string]any) bool {
			pools, _ := a["default_node_pool"].([]any)
			if len(pools) == 0 {
				return false
			}
			pool, _ := pools[0].(map[string]any)
			zones, _ := pool["zones"].([]any)
			return len(zones) >= 2
		}},
	{"azurerm_virtual_network_gateway", "vpn-active", "active_active must be true", isTrue("active_active")},
}

func isTrue(key string) func(map[string]any) bool {
	return func(a map[string]any) bool { b, _ := a[key].(bool); return b }
}

var tagged = []string{"tier", "owner"}

// Check reads a plan and reports every created or changed Azure resource that breaks a rule.
func Check(plan []byte) (Report, error) {
	var p struct {
		Changes []struct {
			Address string `json:"address"`
			Type    string `json:"type"`
			Change  struct {
				After map[string]any `json:"after"`
			} `json:"change"`
		} `json:"resource_changes"`
	}
	if err := json.Unmarshal(plan, &p); err != nil {
		return Report{}, fmt.Errorf("not a JSON plan: %w", err)
	}
	if p.Changes == nil {
		return Report{}, errors.New("no resource_changes: pass the output of terraform show -json")
	}
	r := Report{Violations: []Violation{}}
	for _, c := range p.Changes {
		after := c.Change.After
		if after == nil {
			continue
		}
		known := false
		for _, rl := range rules {
			if rl.kind != c.Type {
				continue
			}
			known = true
			if !rl.ok(after) {
				r.Violations = append(r.Violations, Violation{c.Address, rl.name, rl.message})
			}
		}
		if !known {
			continue
		}
		r.Checked++
		tags, _ := after["tags"].(map[string]any)
		for _, t := range tagged {
			if v, _ := tags[t].(string); v == "" {
				r.Violations = append(r.Violations, Violation{c.Address, "tag-" + t, "missing tag " + t})
			}
		}
	}
	return r, nil
}
