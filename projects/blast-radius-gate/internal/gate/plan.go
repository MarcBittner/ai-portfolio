// Package gate reads Terraform plan JSON, works out what each identity can reach and applies the Rego policy.
package gate

import (
	"encoding/json"
	"errors"
)

type Resource struct {
	Address string         `json:"address"`
	Type    string         `json:"type"`
	Values  map[string]any `json:"values"`
	unknown map[string]any
}

type Plan struct {
	After  []Resource
	Before []Resource
}

func Parse(raw []byte) (Plan, error) {
	var doc struct {
		Changes []struct {
			Address string `json:"address"`
			Mode    string `json:"mode"`
			Type    string `json:"type"`
			Change  struct {
				Before  map[string]any `json:"before"`
				After   map[string]any `json:"after"`
				Unknown map[string]any `json:"after_unknown"`
			} `json:"change"`
		} `json:"resource_changes"`
	}
	if err := json.Unmarshal(raw, &doc); err != nil {
		return Plan{}, errors.New("not JSON: paste the output of terraform show -json plan.bin")
	}
	var p Plan
	for _, c := range doc.Changes {
		if c.Mode == "data" {
			continue
		}
		if c.Change.After != nil {
			p.After = append(p.After, Resource{c.Address, c.Type, c.Change.After, c.Change.Unknown})
		}
		if c.Change.Before != nil {
			p.Before = append(p.Before, Resource{Address: c.Address, Type: c.Type, Values: c.Change.Before})
		}
	}
	if len(p.After) == 0 {
		return Plan{}, errors.New("no resource_changes found: paste the output of terraform show -json plan.bin")
	}
	return p, nil
}

func str(m map[string]any, k string) string {
	s, _ := m[k].(string)
	return s
}
