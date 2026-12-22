// Package server is the JSON API and the single page over it. State is in memory and shared.
package server

import (
	"context"
	"crypto/sha256"
	"embed"
	"encoding/hex"
	"encoding/json"
	"errors"
	"io/fs"
	"net/http"
	"slices"
	"strings"
	"sync"
	"time"

	"guardrailadoption/engine"
	"guardrailadoption/estate"
)

//go:embed static
var static embed.FS

// These need the whole cluster, so a single change cannot be judged on them.
var clusterWide = map[string]bool{"default-deny-network": true, "workload-identity": true}

type Exception struct {
	Team     string    `json:"team"`
	Control  string    `json:"control"`
	Approver string    `json:"approver"`
	Reason   string    `json:"reason"`
	Expires  time.Time `json:"expires"`
}

type Entry struct {
	At   time.Time `json:"at"`
	What string    `json:"what"`
	Hash string    `json:"hash"`
}

type Cell struct {
	Team      string             `json:"team"`
	Control   string             `json:"control"`
	Status    string             `json:"status"`
	Findings  []engine.Violation `json:"findings"`
	Exception *Exception         `json:"exception,omitempty"`
}

type State struct {
	PolicySHA  string           `json:"policy_sha"`
	Controls   []engine.Control `json:"controls"`
	Teams      []estate.Team    `json:"teams"`
	Paved      map[string]bool  `json:"paved"`
	Cells      []Cell           `json:"cells"`
	Passing    int              `json:"passing"`
	Applicable int              `json:"applicable"`
	Excepted   int              `json:"excepted"`
	Identities []Identity       `json:"identities"`
	Approvers  []string         `json:"approvers"`
	Issued     []Credential     `json:"issued"`
	Log        []Entry          `json:"log"`
}

type Server struct {
	eng *engine.Engine
	ca  *authority

	mu         sync.Mutex
	paved      map[string]bool
	exceptions []Exception
	issued     []Credential
	log        []Entry
}

func New() (http.Handler, error) {
	eng, err := engine.New(estate.Released())
	if err != nil {
		return nil, err
	}
	ca, err := newAuthority()
	if err != nil {
		return nil, err
	}
	s := &Server{eng: eng, ca: ca, paved: map[string]bool{}}
	pages, err := fs.Sub(static, "static")
	if err != nil {
		return nil, err
	}
	m := http.NewServeMux()
	m.Handle("GET /", http.FileServerFS(pages))
	m.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { write(w, 200, map[string]string{"status": "ok"}) })
	m.HandleFunc("GET /api/state", s.getState)
	m.HandleFunc("GET /api/files", s.getFiles)
	m.HandleFunc("GET /api/policy", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "text/plain; charset=utf-8")
		_, _ = w.Write([]byte(engine.Policy))
	})
	m.HandleFunc("GET /api/evidence", s.evidence)
	m.HandleFunc("POST /api/adopt", s.adopt)
	m.HandleFunc("POST /api/exception", s.exception)
	m.HandleFunc("POST /api/reset", s.reset)
	m.HandleFunc("POST /api/check", s.check)
	m.HandleFunc("POST /api/credential", s.credential)
	m.HandleFunc("POST /api/verify", s.verify)
	m.HandleFunc("POST /admit", s.admit)
	return m, nil
}

func write(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, code int, err error) {
	write(w, code, map[string]string{"error": err.Error()})
}

func read(w http.ResponseWriter, r *http.Request, v any) bool {
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 64<<10)).Decode(v); err != nil {
		fail(w, 400, errors.New("send a JSON body under 64 KB"))
		return false
	}
	return true
}

// record appends to a hash-chained log. Callers hold the lock.
func (s *Server) record(what string) {
	prev := ""
	if n := len(s.log); n > 0 {
		prev = s.log[n-1].Hash
	}
	at := time.Now().UTC().Truncate(time.Second)
	h := sha256.Sum256([]byte(prev + at.Format(time.RFC3339) + what))
	s.log = append(s.log, Entry{at, what, hex.EncodeToString(h[:8])})
	if len(s.log) > 200 {
		s.log = s.log[1:]
	}
}

func load(team string, paved bool) (engine.Input, error) {
	tf, k8s := estate.Files(team, paved)
	res, err := engine.ParseTerraform(team+".tf", tf)
	if err != nil {
		return engine.Input{}, err
	}
	objs, err := engine.ParseKubernetes(k8s)
	return engine.Input{TF: res, K8s: objs}, err
}

func applies(control string, in engine.Input) bool {
	types := map[string][]string{
		"customer-managed-keys": {"aws_s3_bucket", "google_storage_bucket", "azurerm_storage_account"},
		"no-public-admin-ports": {"aws_security_group", "google_compute_firewall", "azurerm_network_security_rule"},
	}[control]
	if types == nil {
		return true
	}
	return slices.ContainsFunc(in.TF, func(r engine.Resource) bool { return slices.Contains(types, r.Type) })
}

// state evaluates every team against the standard. Callers hold the lock.
func (s *Server) state(ctx context.Context) (State, error) {
	st := State{PolicySHA: engine.PolicyHash(), Controls: engine.Controls, Teams: estate.Teams, Paved: s.paved,
		Identities: identities, Approvers: approvers, Issued: s.issued, Log: s.log, Cells: []Cell{}}
	for _, team := range estate.Teams {
		in, err := load(team.ID, s.paved[team.ID])
		if err != nil {
			return st, err
		}
		vs, err := s.eng.Evaluate(ctx, in)
		if err != nil {
			return st, err
		}
		for _, c := range engine.Controls {
			cell := Cell{Team: team.ID, Control: c.ID, Status: "pass", Findings: []engine.Violation{}}
			for _, v := range vs {
				if v.Control == c.ID {
					cell.Findings = append(cell.Findings, v)
				}
			}
			switch {
			case !applies(c.ID, in):
				cell.Status = "n/a"
			case len(cell.Findings) > 0:
				cell.Status = "fail"
				for i, e := range s.exceptions {
					if e.Team == team.ID && e.Control == c.ID && time.Now().Before(e.Expires) {
						cell.Status, cell.Exception = "exception", &s.exceptions[i]
					}
				}
			}
			if cell.Status != "n/a" {
				st.Applicable++
			}
			switch cell.Status {
			case "pass":
				st.Passing++
			case "exception":
				st.Excepted++
			}
			st.Cells = append(st.Cells, cell)
		}
	}
	return st, nil
}

func (s *Server) reply(w http.ResponseWriter, r *http.Request) {
	st, err := s.state(r.Context())
	if err != nil {
		fail(w, 500, err)
		return
	}
	write(w, 200, st)
}

func (s *Server) getState(w http.ResponseWriter, r *http.Request) {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.reply(w, r)
}

func team(id string) (estate.Team, bool) {
	for _, t := range estate.Teams {
		if t.ID == id {
			return t, true
		}
	}
	return estate.Team{}, false
}

func (s *Server) getFiles(w http.ResponseWriter, r *http.Request) {
	id := r.URL.Query().Get("team")
	if _, ok := team(id); !ok {
		fail(w, 404, errors.New("unknown team"))
		return
	}
	s.mu.Lock()
	paved := s.paved[id]
	s.mu.Unlock()
	tf, k8s := estate.Files(id, paved)
	ptf, pk8s := estate.Files(id, true)
	write(w, 200, map[string]string{"terraform": string(tf), "kubernetes": string(k8s), "paved_terraform": string(ptf), "paved_kubernetes": string(pk8s)})
}

func (s *Server) adopt(w http.ResponseWriter, r *http.Request) {
	var req struct{ Team string }
	if !read(w, r, &req) {
		return
	}
	t, ok := team(req.Team)
	if !ok {
		fail(w, 404, errors.New("unknown team"))
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if !s.paved[t.ID] {
		s.paved[t.ID] = true
		s.record(t.Name + " moved to the paved road")
	}
	s.reply(w, r)
}

func (s *Server) exception(w http.ResponseWriter, r *http.Request) {
	var req struct {
		Team, Control, Approver, Reason string
		Days                            int
	}
	if !read(w, r, &req) {
		return
	}
	req.Reason = strings.TrimSpace(req.Reason)
	switch {
	case !known(req.Approver):
		fail(w, 422, errors.New("an exception needs a named approver"))
	case len(req.Reason) < 10 || len(req.Reason) > 200:
		fail(w, 422, errors.New("give a reason of 10 to 200 characters"))
	case req.Days < 1 || req.Days > 90:
		fail(w, 422, errors.New("an exception lasts 1 to 90 days"))
	default:
		s.mu.Lock()
		defer s.mu.Unlock()
		st, err := s.state(r.Context())
		if err != nil {
			fail(w, 500, err)
			return
		}
		if !slices.ContainsFunc(st.Cells, func(c Cell) bool {
			return c.Team == req.Team && c.Control == req.Control && c.Status == "fail"
		}) {
			fail(w, 409, errors.New("only a failing control can get an exception"))
			return
		}
		s.exceptions = append(s.exceptions, Exception{req.Team, req.Control, req.Approver, req.Reason,
			time.Now().UTC().AddDate(0, 0, req.Days).Truncate(time.Second)})
		s.record("exception for " + req.Team + " on " + req.Control + " approved by " + req.Approver + ": " + req.Reason)
		s.reply(w, r)
	}
}

func (s *Server) reset(w http.ResponseWriter, r *http.Request) {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.paved, s.exceptions, s.issued, s.log = map[string]bool{}, nil, nil, nil
	s.reply(w, r)
}

func (s *Server) judge(ctx context.Context, in engine.Input) ([]engine.Violation, error) {
	vs, err := s.eng.Evaluate(ctx, in)
	return slices.DeleteFunc(vs, func(v engine.Violation) bool { return clusterWide[v.Control] }), err
}

func (s *Server) check(w http.ResponseWriter, r *http.Request) {
	var req struct{ Kind, Text string }
	if !read(w, r, &req) {
		return
	}
	var in engine.Input
	var err error
	switch req.Kind {
	case "terraform":
		in.TF, err = engine.ParseTerraform("change.tf", []byte(req.Text))
	case "kubernetes":
		in.K8s, err = engine.ParseKubernetes([]byte(req.Text))
	default:
		err = errors.New("kind must be terraform or kubernetes")
	}
	if err == nil && len(in.TF)+len(in.K8s) == 0 {
		err = errors.New("nothing to check: no resource found")
	}
	if err != nil {
		fail(w, 422, err)
		return
	}
	vs, err := s.judge(r.Context(), in)
	if err != nil {
		fail(w, 500, err)
		return
	}
	// A storage bucket's key can be set in another file, so say what was looked at.
	write(w, 200, map[string]any{"merge": len(vs) == 0, "findings": vs, "resources": len(in.TF) + len(in.K8s)})
}

// admit is a Kubernetes validating admission webhook over the same rules.
func (s *Server) admit(w http.ResponseWriter, r *http.Request) {
	var review struct {
		APIVersion string `json:"apiVersion"`
		Kind       string `json:"kind"`
		Request    struct {
			UID    string          `json:"uid"`
			Object json.RawMessage `json:"object"`
		} `json:"request"`
	}
	if !read(w, r, &review) {
		return
	}
	// The page posts YAML as a string; a cluster posts the object itself.
	raw := []byte(review.Request.Object)
	var text string
	if json.Unmarshal(raw, &text) == nil {
		raw = []byte(text)
	}
	objs, err := engine.ParseKubernetes(raw)
	if err != nil || len(objs) != 1 {
		fail(w, 422, errors.New("request.object must be one Kubernetes object"))
		return
	}
	vs, err := s.judge(r.Context(), engine.Input{K8s: objs})
	if err != nil {
		fail(w, 500, err)
		return
	}
	resp := map[string]any{"uid": review.Request.UID, "allowed": len(vs) == 0}
	if len(vs) > 0 {
		var why []string
		for _, v := range vs {
			why = append(why, v.Message)
		}
		resp["status"] = map[string]any{"code": 403, "message": strings.Join(why, "; ")}
	}
	write(w, 200, map[string]any{"apiVersion": "admission.k8s.io/v1", "kind": "AdmissionReview", "response": resp})
}

func (s *Server) credential(w http.ResponseWriter, r *http.Request) {
	var req Request
	if !read(w, r, &req) {
		return
	}
	cred, err := s.ca.issue(req)
	s.mu.Lock()
	defer s.mu.Unlock()
	if err != nil {
		s.record("refused " + clip(req.Scope) + " for " + clip(req.Identity) + ": " + err.Error())
		fail(w, 403, err)
		return
	}
	s.issued = append(s.issued, cred)
	if len(s.issued) > 20 {
		s.issued = s.issued[1:]
	}
	what := "issued " + cred.Scope + " certificate to " + cred.Identity + " until " + cred.NotAfter.Format(time.RFC3339)
	if cred.Approver != "" {
		what += ", approved by " + cred.Approver
	}
	s.record(what)
	write(w, 200, cred)
}

func clip(s string) string {
	if len(s) > 30 {
		return s[:30]
	}
	return s
}

func (s *Server) verify(w http.ResponseWriter, r *http.Request) {
	var req struct {
		PEM          string
		MinutesLater int `json:"minutes_later"`
	}
	if !read(w, r, &req) {
		return
	}
	id, err := s.ca.verify(req.PEM, time.Now().Add(time.Duration(req.MinutesLater)*time.Minute))
	if err != nil {
		write(w, 200, map[string]any{"accepted": false, "reason": err.Error()})
		return
	}
	write(w, 200, map[string]any{"accepted": true, "spiffe_id": id})
}

func (s *Server) evidence(w http.ResponseWriter, r *http.Request) {
	s.mu.Lock()
	defer s.mu.Unlock()
	st, err := s.state(r.Context())
	if err != nil {
		fail(w, 500, err)
		return
	}
	issued := []Credential{}
	for _, c := range st.Issued {
		c.PEM = ""
		issued = append(issued, c)
	}
	w.Header().Set("Content-Disposition", `attachment; filename="audit-evidence.json"`)
	write(w, 200, map[string]any{
		"generated": time.Now().UTC().Truncate(time.Second), "policy_sha": st.PolicySHA,
		"passing": st.Passing, "applicable": st.Applicable, "excepted": st.Excepted,
		"results": st.Cells, "credentials": issued, "log": st.Log,
	})
}
