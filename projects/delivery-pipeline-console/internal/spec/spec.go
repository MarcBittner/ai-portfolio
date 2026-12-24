// Package spec reads an Argo Workflows DAG template and judges it: policy findings,
// critical path and the saving each proposed change would give.
package spec

import (
	"embed"
	"fmt"
	"sort"
	"strconv"
	"strings"

	"gopkg.in/yaml.v3"
)

//go:embed pipelines/*.yaml
var files embed.FS

const (
	MaxBytes = 32 << 10
	maxTasks = 30
)

type Step struct {
	Name    string   `json:"name"`
	Deps    []string `json:"deps"`
	Seconds int      `json:"seconds"`
	Retries int      `json:"retries"`
	Timeout int      `json:"timeout"`
	Image   string   `json:"image"`
	Gate    bool     `json:"gate"`
	Fix     *Fix     `json:"fix,omitempty"`
	secrets []string
}

type Fix struct {
	Text    string `json:"text"`
	Seconds int    `json:"seconds,omitempty"`
	Drop    string `json:"drop,omitempty"`
	Add     string `json:"add,omitempty"`
}

type Pipeline struct {
	Name  string `json:"name"`
	About string `json:"about"`
	Steps []Step `json:"steps"`
}

type Finding struct {
	Level   string `json:"level"`
	Step    string `json:"step"`
	Control string `json:"control"`
	Text    string `json:"text"`
}

type argo struct {
	Kind     string `yaml:"kind"`
	Metadata meta   `yaml:"metadata"`
	Spec     struct {
		Entrypoint string     `yaml:"entrypoint"`
		Templates  []template `yaml:"templates"`
	} `yaml:"spec"`
}

type meta struct {
	Name        string            `yaml:"name"`
	Annotations map[string]string `yaml:"annotations"`
}

type template struct {
	Name     string `yaml:"name"`
	Metadata meta   `yaml:"metadata"`
	DAG      *struct {
		Tasks []struct {
			Name         string   `yaml:"name"`
			Template     string   `yaml:"template"`
			Dependencies []string `yaml:"dependencies"`
		} `yaml:"tasks"`
	} `yaml:"dag"`
	Container *struct {
		Image string `yaml:"image"`
		Env   []struct {
			Name  string `yaml:"name"`
			Value string `yaml:"value"`
		} `yaml:"env"`
	} `yaml:"container"`
	Suspend       *struct{} `yaml:"suspend"`
	Deadline      int       `yaml:"activeDeadlineSeconds"`
	RetryStrategy struct {
		Limit string `yaml:"limit"`
	} `yaml:"retryStrategy"`
}

func Samples() map[string]string {
	out := map[string]string{}
	entries, _ := files.ReadDir("pipelines")
	for _, e := range entries {
		b, _ := files.ReadFile("pipelines/" + e.Name())
		out[strings.TrimSuffix(e.Name(), ".yaml")] = string(b)
	}
	return out
}

// Parse supports the DAG subset: one entrypoint DAG over container and suspend templates.
func Parse(src string) (Pipeline, error) {
	var p Pipeline
	if len(src) > MaxBytes {
		return p, fmt.Errorf("template is larger than %d KB", MaxBytes>>10)
	}
	var a argo
	if err := yaml.Unmarshal([]byte(src), &a); err != nil {
		return p, fmt.Errorf("not valid YAML: %w", err)
	}
	if a.Kind != "Workflow" && a.Kind != "WorkflowTemplate" {
		return p, fmt.Errorf("kind must be Workflow or WorkflowTemplate, got %q", a.Kind)
	}
	p.Name, p.About = a.Metadata.Name, a.Metadata.Annotations["ci.dev/about"]
	byName := map[string]template{}
	for _, t := range a.Spec.Templates {
		byName[t.Name] = t
	}
	root := byName[a.Spec.Entrypoint]
	if root.DAG == nil || len(root.DAG.Tasks) == 0 {
		return p, fmt.Errorf("entrypoint %q must be a dag template with tasks", a.Spec.Entrypoint)
	}
	if len(root.DAG.Tasks) > maxTasks {
		return p, fmt.Errorf("at most %d tasks", maxTasks)
	}
	seen := map[string]bool{}
	for _, task := range root.DAG.Tasks {
		t, ok := byName[task.Template]
		if !ok || (t.Container == nil && t.Suspend == nil) {
			return p, fmt.Errorf("task %q needs a container or suspend template, %q is neither", task.Name, task.Template)
		}
		if task.Name == "" || seen[task.Name] {
			return p, fmt.Errorf("task names must be set and unique: %q", task.Name)
		}
		seen[task.Name] = true
		s := Step{Name: task.Name, Deps: append([]string{}, task.Dependencies...), Timeout: t.Deadline, Gate: t.Suspend != nil}
		s.Retries, _ = strconv.Atoi(t.RetryStrategy.Limit)
		s.Retries = max(0, min(s.Retries, 5))
		if c := t.Container; c != nil {
			s.Image = c.Image
			for _, e := range c.Env {
				if e.Value != "" && secretName(e.Name) {
					s.secrets = append(s.secrets, e.Name)
				}
			}
			an := t.Metadata.Annotations
			s.Seconds = clamp(an["ci.dev/seconds"], 60)
			if text := an["ci.dev/fix"]; text != "" {
				f := &Fix{Text: text, Drop: an["ci.dev/fix-drop"], Add: an["ci.dev/fix-add"]}
				if v := an["ci.dev/fix-seconds"]; v != "" {
					f.Seconds = clamp(v, s.Seconds)
				}
				s.Fix = f
			}
		}
		p.Steps = append(p.Steps, s)
	}
	for _, s := range p.Steps {
		for _, d := range s.Deps {
			if !seen[d] {
				return p, fmt.Errorf("task %q depends on %q, which is not in the DAG", s.Name, d)
			}
		}
	}
	if _, err := order(p.Steps); err != nil {
		return p, err
	}
	return p, nil
}

func clamp(v string, fallback int) int {
	n, err := strconv.Atoi(v)
	if err != nil {
		return fallback
	}
	return max(1, min(n, 1800))
}

func secretName(n string) bool {
	n = strings.ToUpper(n)
	for _, k := range []string{"TOKEN", "SECRET", "PASSWORD", "API_KEY"} {
		if strings.Contains(n, k) {
			return true
		}
	}
	return false
}

func order(steps []Step) ([]Step, error) {
	done := map[string]bool{}
	var out []Step
	for len(out) < len(steps) {
		before := len(out)
		for _, s := range steps {
			if !done[s.Name] && all(s.Deps, done) {
				done[s.Name] = true
				out = append(out, s)
			}
		}
		if len(out) == before {
			return nil, fmt.Errorf("dependency cycle: the workflow could never finish")
		}
	}
	return out, nil
}

func all(names []string, set map[string]bool) bool {
	for _, n := range names {
		if !set[n] {
			return false
		}
	}
	return true
}

// Check returns the change-management findings. An "error" blocks a run.
func Check(p Pipeline) []Finding {
	out := []Finding{}
	add := func(level, step, control, text string) {
		out = append(out, Finding{level, step, control, text})
	}
	byName := map[string]Step{}
	for _, s := range p.Steps {
		byName[s.Name] = s
	}
	var gated func(Step) bool
	gated = func(s Step) bool {
		for _, d := range s.Deps {
			if byName[d].Gate || gated(byName[d]) {
				return true
			}
		}
		return false
	}
	for _, s := range p.Steps {
		if s.Gate {
			continue
		}
		prod := strings.Contains(s.Name, "production") || strings.Contains(s.Name, "publish-packages")
		if prod && !gated(s) {
			add("error", s.Name, "Change approval", "reaches production with no approval step before it")
		}
		if mutable(s.Image) {
			add("error", s.Name, "Build integrity", fmt.Sprintf("image %q is not pinned to a version or digest", s.Image))
		}
		for _, n := range s.secrets {
			add("error", s.Name, "Secret handling", n+" is written in the template; use a secret reference")
		}
		if prod && strings.HasPrefix(s.Name, "deploy") && s.Retries > 0 {
			add("warn", s.Name, "Availability", "a production deploy retried blindly can apply twice")
		}
		if s.Timeout == 0 {
			add("warn", s.Name, "Availability", "no activeDeadlineSeconds: a hung step holds the pipeline until someone notices")
		}
	}
	return out
}

func Blocked(f []Finding) bool {
	for _, x := range f {
		if x.Level == "error" {
			return true
		}
	}
	return false
}

func mutable(img string) bool {
	if strings.Contains(img, "@sha256:") {
		return false
	}
	last := img[strings.LastIndex(img, "/")+1:]
	_, tag, ok := strings.Cut(last, ":")
	return !ok || tag == "" || tag == "latest"
}

type Path struct {
	Wall  int      `json:"wall"`
	Steps []string `json:"steps"`
}

// Critical is the longest chain of dependent steps. Approval waits count as zero:
// they are a person's time, not the pipeline's.
func Critical(p Pipeline) Path {
	sorted, err := order(p.Steps)
	if err != nil {
		return Path{}
	}
	end, prev := map[string]int{}, map[string]string{}
	last, wall := "", 0
	for _, s := range sorted {
		start := 0
		for _, d := range s.Deps {
			if end[d] >= start {
				start, prev[s.Name] = end[d], d
			}
		}
		end[s.Name] = start + s.Seconds
		if end[s.Name] >= wall {
			last, wall = s.Name, end[s.Name]
		}
	}
	path := []string{}
	for n := last; n != ""; n = prev[n] {
		path = append([]string{n}, path...)
	}
	return Path{wall, path}
}

// Apply returns a copy of the pipeline with the named steps' fixes in place.
func Apply(p Pipeline, names []string) Pipeline {
	on := map[string]bool{}
	for _, n := range names {
		on[n] = true
	}
	out := p
	out.Steps = make([]Step, len(p.Steps))
	for i, s := range p.Steps {
		s.Deps = append([]string{}, s.Deps...)
		if on[s.Name] && s.Fix != nil {
			if s.Fix.Seconds > 0 {
				s.Seconds = s.Fix.Seconds
			}
			if s.Fix.Drop != "" {
				deps := []string{}
				for _, d := range s.Deps {
					if d != s.Fix.Drop {
						deps = append(deps, d)
					}
				}
				if s.Fix.Add != "" {
					deps = append(deps, s.Fix.Add)
				}
				s.Deps = deps
			}
		}
		out.Steps[i] = s
	}
	if _, err := order(out.Steps); err != nil {
		return p
	}
	return out
}

type Saving struct {
	Step  string `json:"step"`
	Text  string `json:"text"`
	Saves int    `json:"saves"`
}

// Savings ranks each fix by what it removes from the wall clock on top of the fixes already chosen.
func Savings(p Pipeline, chosen []string) []Saving {
	base := Critical(Apply(p, chosen)).Wall
	out := []Saving{}
	for _, s := range p.Steps {
		if s.Fix == nil {
			continue
		}
		with, without := append([]string{}, chosen...), []string{}
		with = append(with, s.Name)
		for _, c := range chosen {
			if c != s.Name {
				without = append(without, c)
			}
		}
		saves := base - Critical(Apply(p, with)).Wall
		if len(without) < len(chosen) {
			saves = Critical(Apply(p, without)).Wall - base
		}
		out = append(out, Saving{s.Name, s.Fix.Text, saves})
	}
	sort.SliceStable(out, func(i, j int) bool { return out[i].Saves > out[j].Saves })
	return out
}
