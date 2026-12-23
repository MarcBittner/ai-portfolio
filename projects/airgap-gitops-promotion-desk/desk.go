package main

import (
	"errors"
	"fmt"
	"strings"
)

type Env struct {
	ID       string `json:"id"`
	Name     string `json:"name"`
	Platform string `json:"platform"`
	Airgap   bool   `json:"airgap"`
}

var envs = []Env{
	{"dev", "Development", "EKS, connected", false},
	{"staging", "Staging", "EKS, connected", false},
	{"prod", "Restricted production", "RKE2, air-gapped", true},
	{"bcp", "Business continuity", "RKE2, air-gapped", true},
}

// State lives in the browser so visitors never change each other's demo. Build 0 means release 4.1.
type State struct {
	Latest  int            `json:"latest"`
	Running map[string]int `json:"running"`
	Drift   string         `json:"drift"` // "", "kept" or "reverted"
	Rolling bool           `json:"rolling"`
}

func Start() State {
	return State{Latest: 1, Running: map[string]int{"dev": 1, "staging": 1, "prod": 0, "bcp": 0}}
}

type Check struct {
	Title  string   `json:"title"`
	Status string   `json:"status"` // pass, block or warn
	Detail []string `json:"detail"`
}

type Drift struct {
	Object string `json:"object"`
	Field  string `json:"field"`
	Git    string `json:"git"`
	Live   string `json:"live"`
	Effect string `json:"effect"`
}

type Node struct {
	Name string `json:"name"`
	Free int    `json:"freeCpu"`
}

type Capacity struct {
	Surge  int    `json:"surge"`
	PodCPU int    `json:"podCpu"`
	Nodes  []Node `json:"nodes"`
	Fits   int    `json:"fits"`
}

type View struct {
	Env      Env      `json:"env"`
	Envs     []Env    `json:"envs"`
	State    State    `json:"state"`
	Ready    bool     `json:"ready"`
	Deployed bool     `json:"deployed"`
	Checks   []Check  `json:"checks"`
	Report   Report   `json:"report"`
	Drift    []Drift  `json:"drift"`
	Capacity Capacity `json:"capacity"`
	Zarf     string   `json:"zarf"`
	Chart    string   `json:"manifests"`
}

func find(id string) (int, error) {
	for i, e := range envs {
		if e.ID == id {
			return i, nil
		}
	}
	return 0, fmt.Errorf("unknown environment %q", id)
}

func drift(s State, id string) []Drift {
	if id != "prod" || s.Drift != "" {
		return []Drift{}
	}
	return []Drift{
		{"Deployment/tile-server", "resources.limits.memory", "8Gi", "12Gi", "Raised by hand after out-of-memory restarts. Syncing Git as it stands undoes the fix."},
		{"ConfigMap/tasking-api", "data.LOG_LEVEL", "info", "debug", "Left on after an incident. Fills the log volume."},
	}
}

func capacity(s State, id string) Capacity {
	free := map[string][]int{"dev": {6, 6, 5}, "staging": {6, 5, 5}, "prod": {3, 3, 2}, "bcp": {5, 4, 2}}[id]
	c := Capacity{Surge: 2, PodCPU: 4}
	if s.Rolling && (id == "prod" || id == "bcp") {
		c.Surge = 0
	}
	for i, f := range free {
		c.Nodes = append(c.Nodes, Node{fmt.Sprintf("%s-node-%d", id, i+1), f})
		c.Fits += f / c.PodCPU
	}
	return c
}

func Evaluate(s State, id string) (View, error) {
	i, err := find(id)
	if err != nil {
		return View{}, err
	}
	if s.Latest < 1 || s.Latest > 2 || s.Running == nil {
		return View{}, errors.New("invalid state")
	}
	e := envs[i]
	v := View{Env: e, Envs: envs, State: s, Zarf: Zarf(s.Latest), Chart: Manifests(s.Latest), Drift: drift(s, id), Capacity: capacity(s, id)}
	v.Deployed = s.Running[id] == s.Latest
	if v.Report, err = Analyze(v.Chart, v.Zarf); err != nil {
		return View{}, err
	}
	add := func(title string, problems []string, soft bool, ok string) {
		c := Check{Title: title, Status: "pass", Detail: []string{ok}}
		if len(problems) > 0 {
			c.Status, c.Detail = "block", problems
			if soft {
				c.Status = "warn"
				c.Detail = append([]string{"Works here because this cluster has internet. It will fail at the disconnected site."}, problems...)
			}
		}
		v.Checks = append(v.Checks, c)
	}
	if i > 0 {
		prev := envs[i-1]
		var p []string
		if got := s.Running[prev.ID]; got != s.Latest {
			p = []string{fmt.Sprintf("%s runs %s. Promote build %d there first.", prev.Name, label(got), s.Latest)}
		}
		add("The environment before this one runs the same build", p, false, prev.Name+" runs "+label(s.Latest)+".")
	}
	add("Every image is in the air-gapped package", v.Report.Missing, !e.Airgap, fmt.Sprintf("All %d images are packaged, including the one the operator starts.", len(v.Report.Images)))
	add("Images are pinned by digest", v.Report.Unpinned, !e.Airgap, "Every image is named by its sha256 digest.")
	add("Nothing calls the internet", v.Report.Internet, !e.Airgap, "Every address is inside the cluster.")
	add("Definitions sync before the objects that use them", v.Report.Order, !e.Airgap, "Argo CD sync waves are in order.")
	var d []string
	for _, x := range v.Drift {
		d = append(d, x.Object+" "+x.Field+": Git says "+x.Git+", cluster has "+x.Live)
	}
	add("The cluster matches Git", d, false, "No drift.")
	var c []string
	if v.Capacity.Fits < v.Capacity.Surge {
		c = []string{fmt.Sprintf("The upgrade starts %d extra tile-server pods of %d CPU each. The nodes have room for %d.", v.Capacity.Surge, v.Capacity.PodCPU, v.Capacity.Fits)}
	}
	ok := "The extra pods fit."
	if v.Capacity.Surge == 0 {
		ok = "Pods are replaced one at a time: 3 of 4 keep serving and no extra CPU is needed."
	}
	add("There is room to upgrade without downtime", c, false, ok)
	v.Ready = true
	for _, x := range v.Checks {
		if x.Status == "block" {
			v.Ready = false
		}
	}
	return v, nil
}

func label(build int) string {
	if build == 0 {
		return "release 4.1"
	}
	return fmt.Sprintf("4.2 build %d", build)
}

// Act applies one button press, refusing anything the checks do not allow.
func Act(s State, action, id string) (State, error) {
	v, err := Evaluate(s, id)
	if err != nil {
		return s, err
	}
	running := map[string]int{}
	for k, n := range s.Running {
		running[k] = n
	}
	s.Running = running
	switch action {
	case "rebuild":
		s.Latest = 2
	case "keep", "revert":
		if len(v.Drift) == 0 {
			return s, errors.New("there is no drift to resolve here")
		}
		s.Drift = map[string]string{"keep": "kept", "revert": "reverted"}[action]
	case "rolling":
		s.Rolling = true
	case "promote":
		if v.Deployed {
			return s, errors.New(v.Env.Name + " already runs this build")
		}
		if !v.Ready {
			var why []string
			for _, c := range v.Checks {
				if c.Status == "block" {
					why = append(why, c.Title)
				}
			}
			return s, errors.New("held: " + strings.Join(why, "; "))
		}
		s.Running[id] = s.Latest
	default:
		return s, fmt.Errorf("unknown action %q", action)
	}
	return s, nil
}
