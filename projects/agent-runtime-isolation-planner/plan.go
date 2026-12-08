package main

import (
	"fmt"
	"strings"
	"sync"
)

type PlanReq struct {
	Dockerfile string  `json:"dockerfile"`
	Source     string  `json:"source"`
	Caller     string  `json:"caller_region"`
	BudgetMS   float64 `json:"budget_ms"`
	Visitor    string  `json:"-"`
	UseModel   bool    `json:"use_model"`
}

type ModelRead struct {
	Text       string   `json:"text"`
	Tier       string   `json:"tier"`
	Label      string   `json:"label"`
	IDs        []string `json:"ids"`
	Agreed     []string `json:"agreed"`
	ModelOnly  []string `json:"model_only"`
	StaticOnly []string `json:"static_only"`
	Note       string   `json:"note"`
}

type AINote struct {
	Text  string `json:"text"`
	Tier  string `json:"tier"`
	Label string `json:"label"`
}

type Plan struct {
	Analysis  Analysis       `json:"analysis"`
	Layers    []Layer        `json:"layers"`
	ImageMB   float64        `json:"image_mb"`
	Reorder   Reorder        `json:"reorder"`
	Choice    *Choice        `json:"choice"`
	Placement []Placement    `json:"placement"`
	Launch    map[string]any `json:"launch_spec"`
	Verdict   string         `json:"verdict"`
	Read      *ModelRead     `json:"model_read"`
	AINote    *AINote        `json:"ai_note"`
	Errors    []string       `json:"errors"`
}

func MakePlan(req PlanReq, llm *LLM) Plan {
	if req.Caller == "" || rtt[req.Caller] == nil {
		req.Caller = "us-east"
	}
	if req.BudgetMS <= 0 {
		req.BudgetMS = 800
	}
	p := Plan{Errors: []string{}}
	p.Layers = ParseDockerfile(req.Dockerfile)
	p.ImageMB, _ = totalMB(p.Layers)
	p.Reorder = CheckOrder(p.Layers)
	p.Analysis = Analyze(req.Dockerfile, req.Source)
	if len(p.Layers) == 0 || p.Layers[0].Instr != "FROM" {
		p.Errors = append(p.Errors, "the Dockerfile must start with FROM")
		p.Verdict = "invalid"
		return p
	}
	floor := p.Analysis.Floor
	var wg sync.WaitGroup
	if req.UseModel && llm != nil {
		wg.Add(1)
		go func() {
			defer wg.Done()
			p.Read = llm.Read(req, p.Analysis)
		}()
	}
	if floor == TierReject {
		p.Verdict = "reject"
		p.Launch = map[string]any{"decision": "refuse to schedule", "because": p.Analysis.Reasons}
	} else {
		ref := regions[0]
		for _, r := range regions {
			if r.Name == req.Caller {
				ref = r
			}
		}
		gpu := hasFlag(p.Analysis, "gpu")
		opts := Options(p.Layers, ref, floor, gpu)
		ch := Choose(opts, floor, req.BudgetMS)
		p.Choice = &ch
		p.Placement = Place(p.Layers, floor, gpu, ch.Chosen.Tier, ch.Chosen.Snapshotter, req.Caller)
		p.Verdict = ch.Chosen.Tier
		p.Launch = launchSpec(p, req)
	}
	if req.UseModel && llm != nil {
		p.AINote = llm.Note(req, p)
	}
	wg.Wait()
	return p
}

func launchSpec(p Plan, req PlanReq) map[string]any {
	c := p.Choice.Chosen
	region := "none eligible"
	for _, pl := range p.Placement {
		if pl.Eligible {
			region = pl.Region
			break
		}
	}
	egress := any("none")
	if len(p.Analysis.Egress) > 0 {
		egress = p.Analysis.Egress
	}
	dyn := false
	for _, f := range p.Analysis.Flags {
		if f.ID == "dynamic-egress" {
			dyn = true
		}
	}
	spec := map[string]any{
		"region":           region,
		"isolation":        c.Tier,
		"snapshotter":      c.Snapshotter,
		"expected_cold_ms": c.TotalMS,
		"cpu":              "0.5",
		"memory_mb":        256,
		"root_fs":          "read-only, tmpfs /tmp 64 MB",
		"egress_allowlist": egress,
		"block":            []string{"169.254.169.254", "10.0.0.0/8", "172.16.0.0/12"},
		"capabilities":     "all dropped",
	}
	if dyn {
		spec["egress_allowlist"] = "needs review: URLs are chosen at run time; pin hosts or route through the egress proxy"
	}
	if c.Tier == "gvisor" {
		spec["runtime"] = "runsc --network=sandbox --overlay2=root:memory"
	} else {
		spec["runtime"] = "firecracker via jailer, seccomp level 2, 1 vCPU"
	}
	return spec
}

func (p Plan) FactLine() string {
	var ids []string
	for _, f := range p.Analysis.Flags {
		ids = append(ids, f.ID)
	}
	if len(ids) == 0 {
		ids = []string{"no risky calls found"}
	}
	s := fmt.Sprintf("verdict %s; flags: %s", p.Verdict, strings.Join(ids, ", "))
	if p.Choice != nil {
		s += fmt.Sprintf("; %s, %.0f ms cold start", p.Choice.Chosen.Snapshotter, p.Choice.Chosen.TotalMS)
	}
	if p.Reorder.Needed {
		s += "; layer order re-pulls dependencies on every code change"
	}
	return s
}

func hasFlag(a Analysis, id string) bool {
	for _, f := range a.Flags {
		if f.ID == id {
			return true
		}
	}
	return false
}
