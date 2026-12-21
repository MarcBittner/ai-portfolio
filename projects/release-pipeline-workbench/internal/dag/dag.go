// Package dag models an Argo-style workflow template: tasks with dependencies,
// fan-out items, retries and timeouts, scheduled on a limited pool of runners.
package dag

import (
	"fmt"
	"sort"
	"strings"
)

type Task struct {
	Name        string   `json:"name"`
	Kind        string   `json:"kind"`
	Deps        []string `json:"deps"`
	Secs        int      `json:"secs"`
	Items       int      `json:"items"`
	Retries     int      `json:"retries"`
	TimeoutSecs int      `json:"timeoutSecs"`
	Image       string   `json:"image"`
	Cached      bool     `json:"cached"`
}

type Spec struct {
	Name        string `json:"name"`
	Parallelism int    `json:"parallelism"`
	Tasks       []Task `json:"tasks"`
}

type Finding struct {
	Level string `json:"level"`
	Task  string `json:"task"`
	Rule  string `json:"rule"`
	Text  string `json:"text"`
}

func (t Task) items() int {
	if t.Items < 1 {
		return 1
	}
	return t.Items
}

func Lint(s Spec) []Finding {
	var out []Finding
	add := func(level, task, rule, text string) {
		out = append(out, Finding{level, task, rule, text})
	}
	seen := map[string]bool{}
	for _, t := range s.Tasks {
		if seen[t.Name] {
			add("error", t.Name, "duplicate-name", "two tasks share this name, so dependencies cannot name one of them")
		}
		seen[t.Name] = true
	}
	for _, t := range s.Tasks {
		for _, d := range t.Deps {
			if !seen[d] {
				add("error", t.Name, "unknown-dependency", fmt.Sprintf("depends on %q, which is not in the template", d))
			}
		}
	}
	if cyc := cycle(s); len(cyc) > 0 {
		add("error", cyc[0], "cycle", fmt.Sprintf("dependency cycle: %v; the workflow can never start these tasks", cyc))
	}
	for _, t := range s.Tasks {
		if (t.Kind == "deploy" || t.Kind == "test") && t.TimeoutSecs == 0 {
			add("warn", t.Name, "no-timeout", "no timeout: a hung step holds a runner until someone notices")
		}
		if t.Kind == "test" && t.items() > 1 && t.Retries == 0 {
			add("warn", t.Name, "no-retry", "sharded tests with no retry: one lost runner fails the whole run")
		}
		if t.Kind == "deploy" && t.Retries > 0 {
			add("warn", t.Name, "retried-deploy", "a deploy retried blindly can double-apply; retry the health gate instead")
		}
		if t.Image != "" && mutable(t.Image) {
			add("error", t.Name, "mutable-image", fmt.Sprintf("image %q is not pinned to a digest or version", t.Image))
		}
	}
	return out
}

func mutable(img string) bool {
	if strings.Contains(img, "@sha256:") {
		return false
	}
	last := img[strings.LastIndex(img, "/")+1:]
	tag, ok := strings.CutPrefix(last[strings.Index(last+":", ":"):], ":")
	return !ok || tag == "" || tag == "latest"
}

func cycle(s Spec) []string {
	idx := map[string]int{}
	for i, t := range s.Tasks {
		idx[t.Name] = i
	}
	state := make([]int, len(s.Tasks))
	var stack []string
	var found []string
	var visit func(i int) bool
	visit = func(i int) bool {
		state[i] = 1
		stack = append(stack, s.Tasks[i].Name)
		for _, d := range s.Tasks[i].Deps {
			j, ok := idx[d]
			if !ok {
				continue
			}
			if state[j] == 1 {
				for k, n := range stack {
					if n == d {
						found = append(append([]string{}, stack[k:]...), d)
					}
				}
				return true
			}
			if state[j] == 0 && visit(j) {
				return true
			}
		}
		stack = stack[:len(stack)-1]
		state[i] = 2
		return false
	}
	for i := range s.Tasks {
		if state[i] == 0 && visit(i) {
			return found
		}
	}
	return nil
}

type Unit struct {
	Task  string `json:"task"`
	Item  int    `json:"item"`
	Start int    `json:"start"`
	End   int    `json:"end"`
	Slot  int    `json:"slot"`
}

type Plan struct {
	Wall         int      `json:"wall"`
	CriticalSecs int      `json:"criticalSecs"`
	Critical     []string `json:"critical"`
	QueueSecs    int      `json:"queueSecs"`
	Units        []Unit   `json:"units"`
}

// Schedule places every unit on the earliest free runner once its dependencies
// have finished. Ties go to the task listed first, so the plan is deterministic.
func Schedule(s Spec) (Plan, error) {
	for _, f := range Lint(s) {
		if f.Rule == "cycle" || f.Rule == "unknown-dependency" || f.Rule == "duplicate-name" {
			return Plan{}, fmt.Errorf("%s: %s", f.Rule, f.Text)
		}
	}
	slots := s.Parallelism
	if slots < 1 {
		slots = 1
	}
	free := make([]int, slots)
	done := map[string]int{}
	remaining := map[string]bool{}
	for _, t := range s.Tasks {
		remaining[t.Name] = true
	}
	var plan Plan
	for len(remaining) > 0 {
		progressed := false
		for _, t := range s.Tasks {
			if !remaining[t.Name] {
				continue
			}
			ready, ok := 0, true
			for _, d := range t.Deps {
				e, fin := done[d]
				if !fin {
					ok = false
					break
				}
				if e > ready {
					ready = e
				}
			}
			if !ok {
				continue
			}
			end := ready
			for it := 0; it < t.items(); it++ {
				k := 0
				for i := range free {
					if free[i] < free[k] {
						k = i
					}
				}
				start := free[k]
				if start < ready {
					start = ready
				}
				free[k] = start + t.Secs
				plan.Units = append(plan.Units, Unit{t.Name, it, start, free[k], k})
				if free[k] > end {
					end = free[k]
				}
			}
			done[t.Name] = end
			delete(remaining, t.Name)
			progressed = true
			break
		}
		if !progressed {
			return Plan{}, fmt.Errorf("no task is ready")
		}
	}
	for _, e := range done {
		if e > plan.Wall {
			plan.Wall = e
		}
	}
	plan.Critical, plan.CriticalSecs = critical(s)
	plan.QueueSecs = plan.Wall - plan.CriticalSecs
	if plan.QueueSecs < 0 {
		plan.QueueSecs = 0
	}
	sort.SliceStable(plan.Units, func(i, j int) bool { return plan.Units[i].Start < plan.Units[j].Start })
	return plan, nil
}

func critical(s Spec) ([]string, int) {
	best := map[string]int{}
	prev := map[string]string{}
	byName := map[string]Task{}
	for _, t := range s.Tasks {
		byName[t.Name] = t
	}
	var walk func(n string) int
	walk = func(n string) int {
		if v, ok := best[n]; ok {
			return v
		}
		best[n] = 0
		t := byName[n]
		m := 0
		for _, d := range t.Deps {
			if _, ok := byName[d]; !ok {
				continue
			}
			if v := walk(d); v > m {
				m, prev[n] = v, d
			}
		}
		best[n] = m + t.Secs
		return best[n]
	}
	end, total := "", 0
	for _, t := range s.Tasks {
		if v := walk(t.Name); v > total {
			total, end = v, t.Name
		}
	}
	var path []string
	for n := end; n != ""; n = prev[n] {
		path = append([]string{n}, path...)
	}
	return path, total
}

type Option struct {
	ID    string `json:"id"`
	Title string `json:"title"`
	Text  string `json:"text"`
}

var Options = []Option{
	{"cache", "Restore the build cache", "Mark the build as cache-restored; dependency download and compilation drop to 30%."},
	{"shard", "Double the test shards", "Twice as many test shards, each half as long. Needs runners to be useful."},
	{"scan-early", "Scan beside the tests", "The image scan needs the image, not the test result. Start it right after the build."},
	{"runners", "Add four runners", "Raise the runner pool by four."},
}

func Apply(s Spec, ids []string) Spec {
	out := Spec{Name: s.Name, Parallelism: s.Parallelism, Tasks: make([]Task, len(s.Tasks))}
	for i, t := range s.Tasks {
		t.Deps = append([]string{}, t.Deps...)
		out.Tasks[i] = t
	}
	for _, id := range ids {
		switch id {
		case "runners":
			out.Parallelism += 4
		case "cache":
			for i, t := range out.Tasks {
				if t.Kind == "build" && !t.Cached {
					out.Tasks[i].Secs = (t.Secs*3 + 9) / 10
					out.Tasks[i].Cached = true
				}
			}
		case "shard":
			for i, t := range out.Tasks {
				if t.Kind == "test" && t.items() > 1 {
					out.Tasks[i].Items = t.items() * 2
					out.Tasks[i].Secs = (t.Secs + 1) / 2
				}
			}
		case "scan-early":
			var build string
			for _, t := range out.Tasks {
				if t.Kind == "build" {
					build = t.Name
				}
			}
			for i, t := range out.Tasks {
				if t.Kind == "scan" && build != "" {
					out.Tasks[i].Deps = []string{build}
				}
			}
		}
	}
	return out
}

type Saving struct {
	Option
	Saved int `json:"saved"`
	Wall  int `json:"wall"`
}

// Rank applies each option alone and reports the wall-clock minutes it removes.
func Rank(s Spec) ([]Saving, error) {
	base, err := Schedule(s)
	if err != nil {
		return nil, err
	}
	var out []Saving
	for _, o := range Options {
		p, err := Schedule(Apply(s, []string{o.ID}))
		if err != nil {
			return nil, err
		}
		out = append(out, Saving{o, base.Wall - p.Wall, p.Wall})
	}
	sort.SliceStable(out, func(i, j int) bool { return out[i].Saved > out[j].Saved })
	return out, nil
}
