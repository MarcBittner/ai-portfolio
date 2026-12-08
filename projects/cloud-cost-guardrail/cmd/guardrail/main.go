package main

import (
	"context"
	"embed"
	"encoding/json"
	"errors"
	"fmt"
	"html/template"
	"log"
	"net"
	"net/http"
	"net/url"
	"os"
	"strings"
	"time"

	"costguard/internal/costs"
	"costguard/internal/guard"
	"costguard/internal/llm"
)

//go:embed web
var webFS embed.FS

type server struct {
	svc *guard.Service
	llm llm.Chatter
	tpl *template.Template
	mux *http.ServeMux
}

var funcs = template.FuncMap{
	"usd": costs.Dollars,
	"pct": func(a, b int64) int64 {
		if b == 0 {
			return 0
		}
		return a * 100 / b
	},
	"cap100": func(n int64) int64 {
		if n > 100 {
			return 100
		}
		return n
	},
	"join": strings.Join,
	"ts":   func(t time.Time) string { return t.Format("15:04:05") },
}

func newServer(svc *guard.Service, c llm.Chatter) *server {
	s := &server{svc: svc, llm: c, mux: http.NewServeMux()}
	s.tpl = template.Must(template.New("").Funcs(funcs).ParseFS(webFS, "web/*.html"))
	m := s.mux
	m.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { fmt.Fprint(w, "ok") })
	m.HandleFunc("GET /{$}", s.home)
	m.HandleFunc("POST /viewer", s.setViewer)
	m.HandleFunc("GET /findings", s.findings)
	m.HandleFunc("GET /finding/{id}", s.finding)
	m.HandleFunc("POST /finding/{id}/{action}", s.act)
	m.HandleFunc("GET /requests", s.requests)
	m.HandleFunc("POST /requests", s.submit)
	m.HandleFunc("POST /requests/{id}/grant", s.grant)
	m.HandleFunc("GET /eval", s.eval)
	m.HandleFunc("GET /audit", s.audit)
	m.HandleFunc("POST /reset", s.reset)
	m.HandleFunc("GET /api/draft", s.draft)
	m.HandleFunc("GET /static/{file}", s.static)
	return s
}

func (s *server) ServeHTTP(w http.ResponseWriter, r *http.Request) { s.mux.ServeHTTP(w, r) }

func (s *server) static(w http.ResponseWriter, r *http.Request) {
	name := r.PathValue("file")
	b, err := webFS.ReadFile("web/" + name)
	if err != nil || strings.HasSuffix(name, ".html") {
		http.NotFound(w, r)
		return
	}
	if strings.HasSuffix(name, ".css") {
		w.Header().Set("content-type", "text/css")
	} else {
		w.Header().Set("content-type", "text/javascript")
	}
	w.Write(b)
}

// viewer is "all" (finance, sees every team) or one team id.
func viewer(r *http.Request) string {
	if c, err := r.Cookie("viewer"); err == nil {
		if _, ok := costs.Seed().Team(c.Value); ok {
			return c.Value
		}
	}
	return "all"
}

func canSee(v, team string) bool { return v == "all" || v == team }

func (s *server) render(w http.ResponseWriter, r *http.Request, code int, name string, data map[string]any) {
	w.Header().Set("content-type", "text/html; charset=utf-8")
	w.WriteHeader(code)
	data["Page"] = name
	data["Viewer"] = viewer(r)
	data["Teams"] = s.svc.Env().TeamIDs()
	if err := s.tpl.ExecuteTemplate(w, name+".html", data); err != nil {
		log.Println("render", name, err)
	}
}

func (s *server) forbidden(w http.ResponseWriter, r *http.Request, what string) {
	s.render(w, r, http.StatusForbidden, "forbidden", map[string]any{"What": what})
}

func (s *server) home(w http.ResponseWriter, r *http.Request) {
	v := viewer(r)
	var burns []costs.Burn
	for _, b := range s.svc.Burns() {
		if canSee(v, b.Team) {
			burns = append(burns, b)
		}
	}
	s.render(w, r, 200, "home", map[string]any{"Burns": burns, "Hidden": len(s.svc.Env().Teams) - len(burns)})
}

func (s *server) setViewer(w http.ResponseWriter, r *http.Request) {
	http.SetCookie(w, &http.Cookie{Name: "viewer", Value: r.FormValue("as"), Path: "/", SameSite: http.SameSiteLaxMode})
	http.Redirect(w, r, "/", http.StatusSeeOther)
}

func (s *server) visible(r *http.Request) []guard.Finding {
	var out []guard.Finding
	for _, f := range s.svc.Findings() {
		if canSee(viewer(r), f.Team) {
			out = append(out, f)
		}
	}
	return out
}

func (s *server) findings(w http.ResponseWriter, r *http.Request) {
	fs := s.visible(r)
	var save, risk int64
	for _, f := range fs {
		if f.Status != guard.Applied {
			save += f.Saving
			risk += f.AtRisk
		}
	}
	s.render(w, r, 200, "findings", map[string]any{"Findings": fs, "Save": save, "Risk": risk})
}

func (s *server) finding(w http.ResponseWriter, r *http.Request) {
	f, err := s.svc.Get(r.PathValue("id"))
	if err != nil {
		http.NotFound(w, r)
		return
	}
	if !canSee(viewer(r), f.Team) {
		s.forbidden(w, r, "a finding that belongs to team "+f.Team)
		return
	}
	s.render(w, r, 200, "finding", map[string]any{"F": f, "Max": guard.MaxBlast, "Flash": r.URL.Query().Get("msg")})
}

func (s *server) act(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("id")
	f, err := s.svc.Get(id)
	if err != nil {
		http.NotFound(w, r)
		return
	}
	if !canSee(viewer(r), f.Team) {
		s.forbidden(w, r, "a finding that belongs to team "+f.Team)
		return
	}
	var msg string
	switch r.PathValue("action") {
	case "approve":
		err, msg = s.svc.Approve(id, "approver ("+viewer(r)+")"), "Approved. Nothing has changed yet."
	case "apply":
		err, msg = s.svc.Apply(id), "Applied (simulated). The team's forecast was lowered and the step written to the audit log."
	case "split":
		err, msg = s.svc.Split(id), "Split into change sets that fit the blast-radius limit."
	default:
		http.NotFound(w, r)
		return
	}
	target := "/finding/" + url.PathEscape(id)
	if r.PathValue("action") == "split" && err == nil {
		target = "/findings"
	}
	if err != nil {
		msg = "Refused: " + strings.TrimPrefix(err.Error(), "refused: ") + "."
	}
	http.Redirect(w, r, target+"?msg="+url.QueryEscape(msg), http.StatusSeeOther)
}

func (s *server) requests(w http.ResponseWriter, r *http.Request) {
	var ps []*guard.Pending
	for _, p := range s.svc.Pendings() {
		if canSee(viewer(r), p.Req.Team) {
			ps = append(ps, p)
		}
	}
	for i, j := 0, len(ps)-1; i < j; i, j = i+1, j-1 {
		ps[i], ps[j] = ps[j], ps[i]
	}
	s.render(w, r, 200, "requests", map[string]any{"Pending": ps, "Flash": r.URL.Query().Get("msg"), "Err": r.URL.Query().Get("err"), "Samples": samples})
}

var samples = []string{
	"payments needs 12 c6i.2xlarge for 3 days for a load test",
	"platform, 40 r6i.2xlarge for 12 days for a migration",
	"Add 4 g5.2xlarge for 10 days for ml-research",
	"growth wants 2 p4d.24xlarge for 2 weeks",
}

func (s *server) submit(w http.ResponseWriter, r *http.Request) {
	text := strings.TrimSpace(r.FormValue("text"))
	if text == "" || len(text) > 300 {
		http.Redirect(w, r, "/requests?err="+url.QueryEscape("Write a request of up to 300 characters."), http.StatusSeeOther)
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 55*time.Second)
	defer cancel()
	v := viewer(r)
	def := ""
	if v != "all" {
		def = v
	}
	p := guard.Parse(ctx, s.svc.Env(), s.llm, text, def, visitor(r))
	if p.Err != "" {
		http.Redirect(w, r, "/requests?err="+url.QueryEscape("Could not read that request: "+p.Err+". Name a team, a count with an instance type such as m6i.xlarge, and a duration."), http.StatusSeeOther)
		return
	}
	if !canSee(v, p.Req.Team) {
		s.forbidden(w, r, "a budget request for team "+p.Req.Team)
		return
	}
	pend := s.svc.Submit(p.Req)
	s.svc.Note(pend.ID, p.Source+": "+p.Label+" "+p.Note)
	http.Redirect(w, r, "/requests", http.StatusSeeOther)
}

func (s *server) grant(w http.ResponseWriter, r *http.Request) {
	msg := "Granted (simulated). The team's forecast now includes this request."
	err := s.svc.Decide(r.PathValue("id"), "approver ("+viewer(r)+")")
	if errors.Is(err, guard.ErrNotFound) {
		http.NotFound(w, r)
		return
	}
	if err != nil {
		msg = "Refused: " + strings.TrimPrefix(err.Error(), "refused: ") + "."
	}
	http.Redirect(w, r, "/requests?msg="+url.QueryEscape(msg), http.StatusSeeOther)
}

func (s *server) eval(w http.ResponseWriter, r *http.Request) {
	s.render(w, r, 200, "eval", map[string]any{"R": guard.Eval()})
}

func (s *server) audit(w http.ResponseWriter, r *http.Request) {
	if viewer(r) != "all" {
		s.forbidden(w, r, "the audit log, which lists every team's changes (switch to the finance view)")
		return
	}
	s.render(w, r, 200, "audit", map[string]any{"Audit": s.svc.Audit()})
}

func (s *server) reset(w http.ResponseWriter, r *http.Request) {
	s.svc.Reset()
	http.Redirect(w, r, "/", http.StatusSeeOther)
}

func (s *server) draft(w http.ResponseWriter, r *http.Request) {
	f, err := s.svc.Get(r.URL.Query().Get("finding"))
	if err != nil {
		http.NotFound(w, r)
		return
	}
	if !canSee(viewer(r), f.Team) {
		http.Error(w, "forbidden", http.StatusForbidden)
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 55*time.Second)
	defer cancel()
	n := guard.Draft(ctx, s.svc.Env(), s.llm, f, visitor(r))
	w.Header().Set("content-type", "application/json")
	json.NewEncoder(w).Encode(n)
}

func visitor(r *http.Request) string {
	if x := r.Header.Get("x-forwarded-for"); x != "" {
		return strings.TrimSpace(strings.Split(x, ",")[0])
	}
	h, _, _ := net.SplitHostPort(r.RemoteAddr)
	return h
}

func main() {
	if len(os.Args) > 1 && os.Args[1] == "eval" {
		rep := guard.Eval()
		fmt.Print(rep)
		if !rep.Pass {
			os.Exit(1)
		}
		return
	}
	var c llm.Chatter
	if cl := llm.New(os.Getenv("LLM_GATEWAY_URL")); cl != nil {
		c = cl
	}
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	log.Println("listening on :" + port)
	log.Fatal(http.ListenAndServe(":"+port, newServer(guard.New(), c)))
}
