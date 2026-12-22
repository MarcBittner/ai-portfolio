package lab

import (
	"encoding/json"
	"fmt"
	"reflect"
	"sort"
	"strconv"
	"strings"
)

type Event struct {
	Level string `json:"level"`
	Text  string `json:"text"`
}

type Row struct {
	Resource string `json:"resource"`
	Sync     string `json:"sync"`
	Git      string `json:"git"`
	Cluster  string `json:"cluster"`
}

type Result struct {
	Sync   string  `json:"sync"`
	Health string  `json:"health"`
	Passed bool    `json:"passed"`
	Goal   string  `json:"goal"`
	Events []Event `json:"events"`
	Rows   []Row   `json:"rows"`
}

type cluster struct {
	app        Application
	live       map[string]Resource
	namespaces map[string]bool
	events     []Event
	syncFailed bool
	degraded   map[string]bool
}

func (c *cluster) log(level, format string, a ...any) {
	c.events = append(c.events, Event{level, fmt.Sprintf(format, a...)})
}

func clone(r Resource) Resource {
	b, _ := json.Marshal(r)
	var out Resource
	_ = json.Unmarshal(b, &out)
	return out
}

// normal gives YAML ints and JSON floats the same shape before comparing.
func normal(v any) any {
	b, _ := json.Marshal(v)
	var out any
	_ = json.Unmarshal(b, &out)
	return out
}

func lookup(v any, path ...string) (any, bool) {
	for _, p := range path {
		switch t := v.(type) {
		case Resource:
			v = map[string]any(t)[p]
		case map[string]any:
			v = t[p]
		case []any:
			i, err := strconv.Atoi(p)
			if err != nil || i < 0 || i >= len(t) {
				return nil, false
			}
			v = t[i]
		default:
			return nil, false
		}
		if v == nil {
			return nil, false
		}
	}
	return v, true
}

func pointerParts(p string) []string {
	parts := strings.Split(strings.TrimPrefix(p, "/"), "/")
	for i := range parts {
		parts[i] = strings.ReplaceAll(strings.ReplaceAll(parts[i], "~1", "/"), "~0", "~")
	}
	return parts
}

func (c *cluster) ignored(r Resource) []string {
	var out []string
	group := ""
	if v, _ := r["apiVersion"].(string); strings.Contains(v, "/") {
		group = strings.Split(v, "/")[0]
	}
	for _, rule := range c.app.Spec.IgnoreDifferences {
		if rule.Kind == r.Kind() && rule.Group == group && (rule.Name == "" || rule.Name == r.Name()) {
			out = append(out, rule.JSONPointers...)
		}
	}
	return out
}

func remove(v any, parts []string) {
	m, ok := v.(map[string]any)
	if !ok {
		return
	}
	if len(parts) == 1 {
		delete(m, parts[0])
		return
	}
	remove(m[parts[0]], parts[1:])
}

func set(v any, parts []string, val any) {
	m, ok := v.(map[string]any)
	if !ok {
		return
	}
	if len(parts) == 1 {
		m[parts[0]] = val
		return
	}
	if m[parts[0]] == nil {
		m[parts[0]] = map[string]any{}
	}
	set(m[parts[0]], parts[1:], val)
}

// covers reports whether every field Git declares has the same value in the cluster.
// Fields only the cluster has are not a difference.
func covers(live, git any) bool {
	switch g := git.(type) {
	case map[string]any:
		l, ok := live.(map[string]any)
		if !ok {
			return false
		}
		for k, v := range g {
			if !covers(l[k], v) {
				return false
			}
		}
		return true
	case []any:
		l, ok := live.([]any)
		if !ok || len(l) != len(g) {
			return false
		}
		for i := range g {
			if !covers(l[i], g[i]) {
				return false
			}
		}
		return true
	}
	return reflect.DeepEqual(live, git)
}

func (c *cluster) differs(git Resource) bool {
	live, ok := c.live[git.ID()]
	if !ok {
		return true
	}
	g, l := normal(git), normal(live)
	for _, p := range c.ignored(git) {
		remove(g, pointerParts(p))
		remove(l, pointerParts(p))
	}
	return !covers(l, g)
}

func isHook(r Resource) bool { return r.Annotation("argocd.argoproj.io/hook") != "" }

func wave(r Resource) int {
	n, _ := strconv.Atoi(r.Annotation("argocd.argoproj.io/sync-wave"))
	return n
}

var kindOrder = map[string]int{"Namespace": 0, "ConfigMap": 1, "Service": 2, "Deployment": 3, "Job": 4}

func phase(r Resource) int {
	if r.Annotation("argocd.argoproj.io/hook") == "PreSync" {
		return 0
	}
	return 1
}

// sync applies Git to the cluster in Argo CD order: PreSync hooks, then waves, then kind.
func (c *cluster) sync(git []Resource, revision string) {
	c.syncFailed = false
	ordered := append([]Resource(nil), git...)
	sort.SliceStable(ordered, func(i, j int) bool {
		a, b := ordered[i], ordered[j]
		if phase(a) != phase(b) {
			return phase(a) < phase(b)
		}
		if wave(a) != wave(b) {
			return wave(a) < wave(b)
		}
		return kindOrder[a.Kind()] < kindOrder[b.Kind()]
	})
	ns := c.app.Spec.Destination.Namespace
	c.log("info", "Sync started: revision %s into namespace %s", revision, ns)
	if !c.namespaces[ns] && c.app.option("CreateNamespace=true") {
		c.namespaces[ns] = true
		c.log("good", "Namespace %s created (CreateNamespace=true)", ns)
	}
	for _, r := range ordered {
		if r.Kind() == "Namespace" {
			c.namespaces[r.Name()] = true
		} else if !c.namespaces[ns] {
			c.syncFailed = true
			c.log("bad", "Sync failed on %s: namespaces %q not found", r.ID(), ns)
			return
		}
		next := clone(r)
		if old, ok := c.live[r.ID()]; ok {
			respect := c.app.option("RespectIgnoreDifferences=true")
			for _, p := range c.ignored(r) {
				if v, found := lookup(old, pointerParts(p)...); found && respect {
					set(map[string]any(next), pointerParts(p), v)
				}
			}
			// A field removed from Git is left as the cluster has it (the autoscaler owns replicas).
			if v, found := lookup(old, "spec", "replicas"); found && r.Kind() == "Deployment" {
				if _, declared := lookup(next, "spec", "replicas"); !declared {
					set(map[string]any(next), []string{"spec", "replicas"}, v)
				}
			}
		}
		c.live[r.ID()] = next
		c.log("info", "Applied %s%s", r.ID(), describe(r))
	}
}

func describe(r Resource) string {
	var parts []string
	if h := r.Annotation("argocd.argoproj.io/hook"); h != "" {
		parts = append(parts, h+" hook")
	}
	if w := wave(r); w != 0 {
		parts = append(parts, "wave "+strconv.Itoa(w))
	}
	if len(parts) == 0 {
		return ""
	}
	return " (" + strings.Join(parts, ", ") + ")"
}

func summary(r Resource) string {
	if r == nil {
		return "not there"
	}
	var parts []string
	if v, ok := lookup(r, "spec", "replicas"); ok {
		parts = append(parts, fmt.Sprintf("replicas %v", v))
	}
	if v, ok := lookup(r, "spec", "template", "spec", "containers", "0", "image"); ok {
		parts = append(parts, fmt.Sprint(v))
	}
	if len(parts) == 0 {
		return "present"
	}
	return strings.Join(parts, ", ")
}

func (c *cluster) result(git []Resource) Result {
	res := Result{Sync: "Synced", Health: "Healthy"}
	inGit := map[string]bool{}
	for _, r := range git {
		inGit[r.ID()] = true
		if isHook(r) {
			continue
		}
		row := Row{Resource: r.ID(), Sync: "Synced", Git: summary(r), Cluster: summary(c.live[r.ID()])}
		if _, ok := c.live[r.ID()]; !ok {
			res.Health = "Missing"
		}
		if c.differs(r) {
			row.Sync, res.Sync = "OutOfSync", "OutOfSync"
		}
		res.Rows = append(res.Rows, row)
	}
	var extra []string
	for id, r := range c.live {
		if !inGit[id] && !isHook(r) && r.Kind() != "Namespace" {
			extra = append(extra, id)
		}
	}
	sort.Strings(extra)
	for _, id := range extra {
		res.Sync = "OutOfSync"
		res.Rows = append(res.Rows, Row{Resource: id, Sync: "Requires pruning", Git: "removed", Cluster: summary(c.live[id])})
	}
	if len(c.degraded) > 0 {
		res.Health = "Degraded"
	}
	if c.syncFailed {
		res.Sync = "OutOfSync"
	}
	res.Events = c.events
	return res
}

func (c *cluster) pruneExtra(git []Resource) {
	inGit := map[string]bool{}
	for _, r := range git {
		inGit[r.ID()] = true
	}
	var extra []string
	for id := range c.live {
		if !inGit[id] {
			extra = append(extra, id)
		}
	}
	sort.Strings(extra)
	for _, id := range extra {
		if c.app.prune() {
			delete(c.live, id)
			c.log("good", "Pruned %s", id)
		} else {
			c.log("bad", "%s is no longer in Git but keeps running: pruning is off", id)
		}
	}
}
