package gate

import (
	"context"
	"crypto/sha256"
	"encoding/json"
	"errors"
	"fmt"
	"slices"
	"sort"
	"time"

	"github.com/open-policy-agent/opa/rego"
)

type Exception struct {
	Rule     string `json:"rule"`
	Resource string `json:"resource"`
	Owner    string `json:"owner"`
	Reason   string `json:"reason"`
	Days     int    `json:"days"`
}

type Finding struct {
	Rule       string   `json:"rule"`
	Severity   string   `json:"severity"`
	Resource   string   `json:"resource"`
	Message    string   `json:"message"`
	Controls   []string `json:"controls"`
	WaivedBy   string   `json:"waived_by"`
	WaivedDays int      `json:"waived_days"`
	Refused    string   `json:"refused"`
}

type Entry struct {
	ID     string   `json:"id"`
	Name   string   `json:"name"`
	Before []string `json:"before"`
	After  []string `json:"after"`
	Added  []string `json:"added"`
}

type Result struct {
	Verdict      string      `json:"verdict"`
	Findings     []Finding   `json:"findings"`
	Entries      []Entry     `json:"entries"`
	Paths        []Path      `json:"new_paths"`
	Jewels       []string    `json:"crown_jewels"`
	Exceptions   []Exception `json:"exceptions"`
	HasBaseline  bool        `json:"has_baseline"`
	EvaluatedAt  string      `json:"evaluated_at"`
	PlanSHA256   string      `json:"plan_sha256"`
	BaseSHA256   string      `json:"baseline_sha256"`
	PolicySHA256 string      `json:"policy_sha256"`
}

type Gate struct {
	query  rego.PreparedEvalQuery
	digest string
}

func New(policy []byte) (*Gate, error) {
	q, err := rego.New(rego.Query("out = {\"verdict\": data.gate.verdict, \"results\": data.gate.results}"),
		rego.Module("gate.rego", string(policy))).PrepareForEval(context.Background())
	if err != nil {
		return nil, err
	}
	return &Gate{q, digest(policy)}, nil
}

func digest(b []byte) string {
	if len(b) == 0 {
		return ""
	}
	return fmt.Sprintf("%x", sha256.Sum256(b))
}

// Evaluate compares planRaw with baseRaw, or with the plan's own prior values when baseRaw is empty.
func (g *Gate) Evaluate(ctx context.Context, planRaw, baseRaw []byte, exceptions []Exception) (Result, error) {
	plan, err := Parse(planRaw)
	if err != nil {
		return Result{}, err
	}
	before := plan.Before
	if len(baseRaw) > 0 {
		base, err := Parse(baseRaw)
		if err != nil {
			return Result{}, fmt.Errorf("baseline: %w", err)
		}
		before = base.After
	}
	after, unknown := build(plan.After)
	old, _ := build(before)
	res := Result{
		HasBaseline: len(before) > 0, Exceptions: exceptions, Paths: []Path{},
		EvaluatedAt: time.Now().UTC().Format(time.RFC3339),
		PlanSHA256:  digest(planRaw), BaseSHA256: digest(baseRaw), PolicySHA256: g.digest,
	}
	had := map[string][]string{}
	for _, p := range old.paths() {
		had[p.EntryID] = append(had[p.EntryID], p.Jewel)
	}
	has := map[string][]string{}
	for _, p := range after.paths() {
		has[p.EntryID] = append(has[p.EntryID], p.Jewel)
		if res.HasBaseline && !slices.Contains(had[p.EntryID], p.Jewel) {
			res.Paths = append(res.Paths, p)
		}
	}
	for _, e := range after.entries() {
		e.Before, e.After, e.Added = had[e.ID], has[e.ID], []string{}
		for _, p := range res.Paths {
			if p.EntryID == e.ID {
				e.Added = append(e.Added, p.Jewel)
			}
		}
		res.Entries = append(res.Entries, e)
	}
	for _, j := range after.jewels {
		res.Jewels = append(res.Jewels, j.name)
	}

	in, err := toJSONValue(map[string]any{
		"resources":  plan.After,
		"new_paths":  res.Paths,
		"unknown":    append([]Unknown{}, unknown...),
		"exceptions": append([]Exception{}, exceptions...),
	})
	if err != nil {
		return Result{}, err
	}
	rs, err := g.query.Eval(ctx, rego.EvalInput(in))
	if err != nil {
		return Result{}, fmt.Errorf("policy: %w", err)
	}
	if len(rs) != 1 {
		return Result{}, errors.New("policy returned no verdict")
	}
	var out struct {
		Verdict string    `json:"verdict"`
		Results []Finding `json:"results"`
	}
	b, err := json.Marshal(rs[0].Bindings["out"])
	if err != nil {
		return Result{}, err
	}
	if err := json.Unmarshal(b, &out); err != nil {
		return Result{}, err
	}
	rank := map[string]int{"critical": 0, "high": 1, "medium": 2}
	sort.Slice(out.Results, func(i, j int) bool {
		a, c := out.Results[i], out.Results[j]
		if rank[a.Severity] != rank[c.Severity] {
			return rank[a.Severity] < rank[c.Severity]
		}
		return a.Rule+a.Resource+a.Message < c.Rule+c.Resource+c.Message
	})
	res.Verdict, res.Findings = out.Verdict, out.Results
	return res, nil
}

func toJSONValue(v any) (any, error) {
	b, err := json.Marshal(v)
	if err != nil {
		return nil, err
	}
	var out any
	err = json.Unmarshal(b, &out)
	return out, err
}
