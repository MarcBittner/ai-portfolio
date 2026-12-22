// Package plan reads `terraform show -json` of a plan or a state and keeps what
// is declared about ElastiCache.
package plan

import (
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"maps"
	"slices"
	"strconv"
	"strings"
)

const (
	groupType = "aws_elasticache_replication_group"
	paramType = "aws_elasticache_parameter_group"
)

type Declared struct {
	Kind   string  `json:"kind"` // "plan" or "state"
	Groups []Group `json:"replication_groups"`
	Other  []Other `json:"other_caches,omitempty"`
}

// Other is a cache resource of a type this tool does not review.
type Other struct {
	Address string   `json:"address"`
	Type    string   `json:"type"`
	Actions []string `json:"actions,omitempty"`
}

func otherCache(t string) bool {
	switch t {
	case "aws_elasticache_cluster", "aws_elasticache_serverless_cache", "aws_elasticache_global_replication_group", "aws_memorydb_cluster":
		return true
	}
	return false
}

type Group struct {
	Address       string            `json:"address"`
	Actions       []string          `json:"actions,omitempty"`
	ReplacePaths  []string          `json:"replace_paths,omitempty"`
	Changed       []Change          `json:"changes,omitempty"`
	Shards        *int              `json:"shards,omitempty"`
	Replicas      *int              `json:"replicas_per_shard,omitempty"`
	NodeType      string            `json:"node_type,omitempty"`
	Engine        string            `json:"engine,omitempty"`
	EngineVersion string            `json:"engine_version,omitempty"`
	AutoFailover  *bool             `json:"automatic_failover_enabled,omitempty"`
	MultiAZ       *bool             `json:"multi_az_enabled,omitempty"`
	Zones         []string          `json:"preferred_zones,omitempty"`
	ParamGroup    string            `json:"parameter_group_name,omitempty"`
	Params        map[string]string `json:"parameters,omitempty"`
	ParamsFound   bool              `json:"parameter_group_in_file"`
	ParamChanges  []Change          `json:"parameter_changes,omitempty"`
}

type Change struct {
	Name string `json:"name"`
	From string `json:"from"`
	To   string `json:"to"`
}

type change struct {
	Actions      []string       `json:"actions"`
	Before       map[string]any `json:"before"`
	After        map[string]any `json:"after"`
	Unknown      map[string]any `json:"after_unknown"`
	ReplacePaths [][]any        `json:"replace_paths"`
}

type resource struct {
	Address string         `json:"address"`
	Type    string         `json:"type"`
	Values  map[string]any `json:"values"`
}

type module struct {
	Resources []resource `json:"resources"`
	Children  []module   `json:"child_modules"`
}

type file struct {
	FormatVersion   string `json:"format_version"`
	ResourceChanges []struct {
		Address string `json:"address"`
		Type    string `json:"type"`
		Mode    string `json:"mode"`
		Change  change `json:"change"`
	} `json:"resource_changes"`
	Values *struct {
		Root module `json:"root_module"`
	} `json:"values"`
}

// watched names the attributes reported even when their new value is only known after apply.
var watched = []string{"num_node_groups", "replicas_per_node_group", "num_cache_clusters", "node_type", "engine", "engine_version",
	"automatic_failover_enabled", "multi_az_enabled", "parameter_group_name", "transit_encryption_enabled", "at_rest_encryption_enabled",
	"replication_group_id", "subnet_group_name", "port"}

func value(v any) string {
	switch x := v.(type) {
	case []any:
		if len(x) == 0 {
			return ""
		}
	case map[string]any:
		if len(x) == 0 {
			return ""
		}
	}
	return str(v)
}

// changes lists every attribute the plan alters.
func changes(c change) []Change {
	names := map[string]bool{}
	for k := range c.Before {
		names[k] = true
	}
	for k := range c.After {
		names[k] = true
	}
	var out []Change
	for _, k := range slices.Sorted(maps.Keys(names)) {
		from, to := value(c.Before[k]), value(c.After[k])
		switch {
		case c.Unknown[k] == true:
			if !slices.Contains(watched, k) || from == "" {
				continue
			}
			to = "(known after apply)"
		case from == to:
			continue
		case to == "":
			to = "(unset)"
		}
		out = append(out, Change{Name: k, From: from, To: to})
	}
	return out
}

func Read(r io.Reader) (*Declared, error) {
	var f file
	if err := json.NewDecoder(r).Decode(&f); err != nil {
		return nil, fmt.Errorf("not valid JSON: %w", err)
	}
	if f.FormatVersion == "" {
		return nil, errors.New("not the output of `terraform show -json` (no format_version)")
	}
	d := &Declared{Kind: "plan"}
	params := map[string]map[string]string{}
	paramChanges := map[string][]Change{}
	var paramNames []string
	if len(f.ResourceChanges) > 0 {
		for _, rc := range f.ResourceChanges {
			if rc.Mode == "data" || rc.Type != paramType {
				continue
			}
			after := rc.Change.After
			if after == nil {
				continue
			}
			name := str(after["name"])
			params[name] = paramMap(after)
			paramNames = append(paramNames, name)
			if rc.Change.Before != nil {
				paramChanges[name] = diffParams(paramMap(rc.Change.Before), params[name])
			}
		}
		for _, rc := range f.ResourceChanges {
			if rc.Mode == "data" || rc.Type != groupType {
				continue
			}
			vals := rc.Change.After
			if vals == nil {
				vals = rc.Change.Before
			}
			g := group(rc.Address, vals)
			g.Actions = rc.Change.Actions
			for _, p := range rc.Change.ReplacePaths {
				var parts []string
				for _, x := range p {
					parts = append(parts, fmt.Sprint(x))
				}
				g.ReplacePaths = append(g.ReplacePaths, strings.Join(parts, "."))
			}
			if rc.Change.Before != nil && rc.Change.After != nil {
				g.Changed = changes(rc.Change)
			}
			d.Groups = append(d.Groups, g)
		}
		for _, rc := range f.ResourceChanges {
			if rc.Mode != "data" && otherCache(rc.Type) {
				d.Other = append(d.Other, Other{Address: rc.Address, Type: rc.Type, Actions: rc.Change.Actions})
			}
		}
	} else if f.Values != nil {
		d.Kind = "state"
		var all []resource
		var walk func(m module)
		walk = func(m module) {
			all = append(all, m.Resources...)
			for _, c := range m.Children {
				walk(c)
			}
		}
		walk(f.Values.Root)
		for _, r := range all {
			if r.Type == paramType {
				params[str(r.Values["name"])] = paramMap(r.Values)
				paramNames = append(paramNames, str(r.Values["name"]))
			}
		}
		for _, r := range all {
			if r.Type == groupType {
				d.Groups = append(d.Groups, group(r.Address, r.Values))
			}
			if otherCache(r.Type) {
				d.Other = append(d.Other, Other{Address: r.Address, Type: r.Type})
			}
		}
	}
	if len(d.Groups) == 0 {
		return nil, fmt.Errorf("no %s in this file", groupType)
	}
	for i := range d.Groups {
		g := &d.Groups[i]
		name := g.ParamGroup
		if _, ok := params[name]; !ok && name == "" && len(paramNames) == 1 && len(d.Groups) == 1 {
			name = paramNames[0]
		}
		if p, ok := params[name]; ok {
			g.Params, g.ParamsFound, g.ParamChanges = p, true, paramChanges[name]
		}
	}
	return d, nil
}

func group(addr string, v map[string]any) Group {
	g := Group{Address: addr, NodeType: str(v["node_type"]), Engine: str(v["engine"]), EngineVersion: str(v["engine_version"]),
		ParamGroup: str(v["parameter_group_name"]), AutoFailover: boolp(v["automatic_failover_enabled"]), MultiAZ: boolp(v["multi_az_enabled"])}
	g.Shards, g.Replicas = intp(v["num_node_groups"]), intp(v["replicas_per_node_group"])
	if n := intp(v["num_cache_clusters"]); n != nil && *n > 0 && (g.Shards == nil || *g.Shards <= 1) {
		one, reps := 1, *n-1
		g.Shards, g.Replicas = &one, &reps
	}
	if z, ok := v["preferred_cache_cluster_azs"].([]any); ok {
		for _, x := range z {
			g.Zones = append(g.Zones, str(x))
		}
	}
	return g
}

func paramMap(v map[string]any) map[string]string {
	m := map[string]string{}
	list, _ := v["parameter"].([]any)
	for _, e := range list {
		if p, ok := e.(map[string]any); ok {
			m[str(p["name"])] = str(p["value"])
		}
	}
	return m
}

func diffParams(a, b map[string]string) []Change {
	var out []Change
	for k, v := range b {
		if a[k] != v {
			out = append(out, Change{Name: k, From: a[k], To: v})
		}
	}
	for k, v := range a {
		if _, ok := b[k]; !ok {
			out = append(out, Change{Name: k, From: v, To: "(default)"})
		}
	}
	return out
}

func str(v any) string {
	switch x := v.(type) {
	case nil:
		return ""
	case string:
		return x
	case float64:
		return strconv.FormatFloat(x, 'f', -1, 64)
	}
	b, _ := json.Marshal(v)
	return string(b)
}

func intp(v any) *int {
	if f, ok := v.(float64); ok {
		i := int(f)
		return &i
	}
	return nil
}

func boolp(v any) *bool {
	if b, ok := v.(bool); ok {
		return &b
	}
	return nil
}
