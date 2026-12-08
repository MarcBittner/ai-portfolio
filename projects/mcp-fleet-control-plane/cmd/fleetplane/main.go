package main

import (
	"context"
	"embed"
	"encoding/json"
	"errors"
	"fmt"
	"log"
	"net/http"
	"os"
	"strings"
	"time"

	"fleetplane/internal/fleet"
	"fleetplane/internal/llm"
)

//go:embed web
var webFS embed.FS

type server struct {
	llm llm.Chatter
	mux *http.ServeMux
}

func newServer(c llm.Chatter) *server {
	s := &server{llm: c, mux: http.NewServeMux()}
	m := s.mux
	m.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { fmt.Fprint(w, "ok") })
	m.HandleFunc("GET /api/scenarios", s.scenarios)
	m.HandleFunc("POST /api/state", s.state)
	m.HandleFunc("POST /api/propose", s.propose)
	m.HandleFunc("POST /api/export", s.export)
	m.HandleFunc("GET /api/eval", s.eval)
	m.Handle("GET /", http.FileServerFS(subFS()))
	return s
}

func (s *server) ServeHTTP(w http.ResponseWriter, r *http.Request) { s.mux.ServeHTTP(w, r) }

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	json.NewEncoder(w).Encode(v)
}

type req struct {
	Scenario string   `json:"scenario"`
	Applied  []string `json:"applied"`
	Mode     string   `json:"mode"`
}

func load(w http.ResponseWriter, r *http.Request) (req, fleet.Scenario, *fleet.Cluster, bool) {
	var q req
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<16)).Decode(&q); err != nil || len(q.Applied) > 12 {
		writeJSON(w, 400, map[string]string{"error": "bad request"})
		return q, fleet.Scenario{}, nil, false
	}
	sc, ok := fleet.Find(q.Scenario)
	if !ok {
		writeJSON(w, 404, map[string]string{"error": "unknown scenario"})
		return q, sc, nil, false
	}
	c, err := sc.WithApplied(q.Applied)
	if err != nil {
		writeJSON(w, 409, map[string]string{"error": "refused: " + err.Error()})
		return q, sc, nil, false
	}
	return q, sc, c, true
}

func (s *server) scenarios(w http.ResponseWriter, _ *http.Request) {
	type item struct {
		ID, Name, Class string
		Log             []string
	}
	var out []item
	for _, sc := range fleet.Scenarios() {
		out = append(out, item{sc.ID, sc.Name, sc.Class, sc.Log})
	}
	writeJSON(w, 200, out)
}

type nodeView struct {
	fleet.Node
	UsedCPU   int      `json:"used_cpu"`
	UsedMem   int      `json:"used_mem"`
	Instances []string `json:"instances"`
}

func (s *server) state(w http.ResponseWriter, r *http.Request) {
	_, sc, c, ok := load(w, r)
	if !ok {
		return
	}
	var nodes []nodeView
	byNode := map[string][]string{}
	for k, n := range c.Assign {
		byNode[n] = append(byNode[n], k)
	}
	for _, n := range c.Nodes {
		v := nodeView{Node: n, Instances: append([]string{}, byNode[n.ID]...)}
		for _, k := range v.Instances {
			wid := k[:strings.LastIndexByte(k, '#')]
			v.UsedCPU += c.Workload(wid).CPU
			v.UsedMem += c.Workload(wid).Mem
		}
		sortStrings(v.Instances)
		nodes = append(nodes, v)
	}
	unplaced := []string{}
	for _, in := range c.Instances() {
		if _, ok := c.Assign[in.Key]; !ok {
			unplaced = append(unplaced, in.Key)
		}
	}
	writeJSON(w, 200, map[string]any{"scenario": sc.Name, "log": sc.Log, "nodes": nodes, "workloads": c.Workloads,
		"violations": c.Check(), "unplaced": unplaced, "fragile": c.Headroom(), "max_blast": fleet.MaxBlast})
}

func visitor(r *http.Request) string {
	if f := r.Header.Get("x-forwarded-for"); f != "" {
		return strings.TrimSpace(strings.Split(f, ",")[0])
	}
	return r.RemoteAddr
}

type proposal struct {
	Action  string        `json:"action"`
	Source  string        `json:"source"`
	Note    string        `json:"note"`
	Model   *modelReply   `json:"model,omitempty"`
	Verdict fleet.Verdict `json:"verdict"`
	Rules   string        `json:"rules"`
}

type modelReply struct {
	Text  string `json:"text"`
	Tier  string `json:"tier"`
	Label string `json:"label"`
}

func (s *server) propose(w http.ResponseWriter, r *http.Request) {
	q, sc, c, ok := load(w, r)
	if !ok {
		return
	}
	rules := fleet.Rules(c)
	p := proposal{Rules: rules.String()}
	var act fleet.Action
	switch {
	case strings.HasPrefix(q.Mode, "bad:"):
		act = badAction(c, strings.TrimPrefix(q.Mode, "bad:"))
		p.Source, p.Note = "injected", "A deliberately wrong proposal, to show the checker refusing it."
	case q.Mode == "rules" || s.llm == nil:
		act, p.Source = rules, "rules"
		p.Note = "Built-in rule planner (no model gateway configured)."
		if q.Mode == "rules" {
			p.Note = "Built-in rule planner, as selected."
		}
	default:
		act, p = s.askModel(r, sc, c, rules, p)
	}
	p.Action = act.String()
	p.Verdict = fleet.Judge(c, act)
	writeJSON(w, 200, p)
}

func (s *server) askModel(r *http.Request, sc fleet.Scenario, c *fleet.Cluster, rules fleet.Action, p proposal) (fleet.Action, proposal) {
	ctx, cancel := context.WithTimeout(r.Context(), 55*time.Second)
	defer cancel()
	rep, err := s.llm.Chat(ctx, fleet.SystemPrompt, fleet.Summary(c, sc.Log), visitor(r), 40)
	p.Source = "rules"
	if err != nil {
		p.Note = "Model unavailable (" + briefErr(err) + "); showing the rule planner."
		return rules, p
	}
	p.Model = &modelReply{rep.Text, rep.Tier, rep.Label}
	a, err := fleet.ParseAction(rep.Text)
	if err != nil {
		p.Note = "The model's reply was not an action (" + err.Error() + "); showing the rule planner."
		return rules, p
	}
	if v := fleet.Judge(c, a); !v.OK {
		p.Note = "The model proposed \"" + a.String() + "\" and the checker refused it (" + v.Reason + "); showing the rule planner."
		return rules, p
	}
	p.Source, p.Note = "model", "Proposed by the model; the checker simulated it and found it safe."
	return a, p
}

func briefErr(err error) string {
	if errors.Is(err, llm.ErrBusy) {
		return "gateway busy"
	}
	return "gateway error"
}

func badAction(c *fleet.Cluster, kind string) fleet.Action {
	switch kind {
	case "ghost":
		return fleet.Action{Kind: "drain", Target: "n99"}
	case "huge":
		return fleet.Action{Kind: "scale", Target: "t-acme/github-mcp", N: 40}
	}
	count := map[string]int{}
	for _, nid := range c.Assign {
		count[nid]++
	}
	busiest := ""
	for _, n := range c.Nodes {
		if n.Up && count[n.ID] > count[busiest] {
			busiest = n.ID
		}
	}
	return fleet.Action{Kind: "drain", Target: busiest}
}

func (s *server) export(w http.ResponseWriter, r *http.Request) {
	_, _, c, ok := load(w, r)
	if !ok {
		return
	}
	writeJSON(w, 200, map[string]string{"nomad": fleet.Nomad(c), "terraform": fleet.Terraform(c)})
}

func (s *server) eval(w http.ResponseWriter, _ *http.Request) {
	rep := fleet.Eval()
	writeJSON(w, 200, map[string]any{"report": rep, "text": rep.Text()})
}

func main() {
	if len(os.Args) > 1 && os.Args[1] == "eval" {
		rep := fleet.Eval()
		fmt.Print(rep.Text())
		if !rep.Pass {
			os.Exit(1)
		}
		return
	}
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	var c llm.Chatter
	if cl := llm.New(os.Getenv("LLM_GATEWAY_URL")); cl != nil {
		c = cl
	}
	log.Println("listening on :" + port)
	log.Fatal(http.ListenAndServe(":"+port, newServer(c)))
}
