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

	"loyaltyledger/internal/advisor"
	"loyaltyledger/internal/ledger"
	"loyaltyledger/internal/llm"
)

//go:embed web
var webFS embed.FS

type server struct {
	adv *advisor.Advisor
	llm llm.Chatter
	tpl *template.Template
	mux *http.ServeMux
}

var funcs = template.FuncMap{
	"date": ledger.DayDate,
	"mib":  func(n int64) int64 { return n >> 20 },
	"signed": func(n int64) string {
		if n > 0 {
			return fmt.Sprintf("+%d", n)
		}
		return fmt.Sprint(n)
	},
	"ms": func(d time.Duration) string { return fmt.Sprintf("%.1f ms", float64(d.Microseconds())/1000) },
}

func newServer(adv *advisor.Advisor, c llm.Chatter) *server {
	s := &server{adv: adv, llm: c, mux: http.NewServeMux()}
	s.tpl = template.Must(template.New("").Funcs(funcs).ParseFS(webFS, "web/*.html"))
	s.mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { fmt.Fprint(w, "ok") })
	s.mux.HandleFunc("GET /{$}", s.home)
	s.mux.HandleFunc("GET /analysis", s.analysis)
	s.mux.HandleFunc("GET /finding/{id}", s.finding)
	s.mux.HandleFunc("POST /finding/{id}/{action}", s.act)
	s.mux.HandleFunc("GET /capacity", s.capacity)
	s.mux.HandleFunc("GET /eval", s.eval)
	s.mux.HandleFunc("GET /audit", s.audit)
	s.mux.HandleFunc("POST /reset", s.reset)
	s.mux.HandleFunc("GET /api/explain", s.explain)
	s.mux.HandleFunc("GET /api/capacity-advice", s.capAdvice)
	s.mux.HandleFunc("GET /static/{file}", s.static)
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

func (s *server) render(w http.ResponseWriter, code int, name string, data map[string]any) {
	w.Header().Set("content-type", "text/html; charset=utf-8")
	w.WriteHeader(code)
	data["Page"] = name
	if err := s.tpl.ExecuteTemplate(w, name+".html", data); err != nil {
		log.Println("render", name, err)
	}
}

func (s *server) fail(w http.ResponseWriter, err error) {
	http.Error(w, "internal error: "+err.Error(), http.StatusInternalServerError)
}

func (s *server) home(w http.ResponseWriter, r *http.Request) {
	st, err := s.adv.Stats()
	if err != nil {
		s.fail(w, err)
		return
	}
	s.render(w, 200, "home", map[string]any{"Stats": st})
}

func (s *server) analysis(w http.ResponseWriter, r *http.Request) {
	st, err := s.adv.Stats()
	if err != nil {
		s.fail(w, err)
		return
	}
	fs, err := s.adv.Findings()
	if err != nil {
		s.fail(w, err)
		return
	}
	open := 0
	for _, f := range fs {
		if f.Status != advisor.StatusDone {
			open++
		}
	}
	s.render(w, 200, "analysis", map[string]any{"Stats": st, "Findings": fs, "Open": open})
}

func (s *server) finding(w http.ResponseWriter, r *http.Request) {
	f, err := s.adv.Get(r.PathValue("id"))
	if err != nil {
		http.NotFound(w, r)
		return
	}
	s.render(w, 200, "finding", map[string]any{"F": f, "Flash": r.URL.Query().Get("msg")})
}

func (s *server) act(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("id")
	var err error
	var msg string
	switch r.PathValue("action") {
	case "approve":
		err, msg = s.adv.Approve(id, "reviewer"), "Approved. Nothing has changed yet."
	case "apply":
		err, msg = s.adv.Apply(id), "Applied (simulated): corrective entries appended to the ledger and the stored projection rebuilt for the touched members."
	case "split":
		err, msg = s.adv.Split(id), "Split into change sets that fit the blast-radius limit."
	default:
		http.NotFound(w, r)
		return
	}
	target := "/finding/" + url.PathEscape(id)
	if r.PathValue("action") == "split" && err == nil {
		target = "/analysis"
	}
	switch {
	case err == nil:
	case errors.Is(err, advisor.ErrNotFound):
		http.NotFound(w, r)
		return
	default:
		msg = "Refused: " + err.Error() + "."
		w.Header().Set("x-refused", "1")
	}
	http.Redirect(w, r, target+"?msg="+url.QueryEscape(msg), http.StatusSeeOther)
}

func (s *server) capacity(w http.ResponseWriter, r *http.Request) {
	st, err := s.adv.Stats()
	if err != nil {
		s.fail(w, err)
		return
	}
	in := advisor.DefaultCap(int64(st.LogBytes / st.Entries))
	s.render(w, 200, "capacity", map[string]any{"In": in, "Layouts": advisor.Project(in)})
}

func (s *server) eval(w http.ResponseWriter, r *http.Request) {
	rep, err := advisor.Eval()
	if err != nil {
		s.fail(w, err)
		return
	}
	s.render(w, 200, "eval", map[string]any{"R": rep})
}

func (s *server) audit(w http.ResponseWriter, r *http.Request) {
	s.render(w, 200, "audit", map[string]any{"Audit": s.adv.Audit()})
}

func (s *server) reset(w http.ResponseWriter, r *http.Request) {
	if err := s.adv.Reset(); err != nil {
		s.fail(w, err)
		return
	}
	http.Redirect(w, r, "/", http.StatusSeeOther)
}

func visitor(r *http.Request) string {
	if x := r.Header.Get("x-forwarded-for"); x != "" {
		return strings.TrimSpace(strings.Split(x, ",")[0])
	}
	h, _, _ := net.SplitHostPort(r.RemoteAddr)
	return h
}

func (s *server) writeNarration(w http.ResponseWriter, n advisor.Narration) {
	w.Header().Set("content-type", "application/json")
	json.NewEncoder(w).Encode(n)
}

func (s *server) narrate(r *http.Request, system, facts string) advisor.Narration {
	ctx, cancel := context.WithTimeout(r.Context(), 55*time.Second)
	defer cancel()
	return advisor.Narrate(ctx, s.llm, system, facts, visitor(r), 60)
}

func (s *server) explain(w http.ResponseWriter, r *http.Request) {
	f, err := s.adv.Get(r.URL.Query().Get("finding"))
	if err != nil {
		http.NotFound(w, r)
		return
	}
	s.writeNarration(w, s.narrate(r, advisor.SystemFinding, f.Facts))
}

func (s *server) capAdvice(w http.ResponseWriter, r *http.Request) {
	st, err := s.adv.Stats()
	if err != nil {
		s.fail(w, err)
		return
	}
	s.writeNarration(w, s.narrate(r, advisor.SystemCapacity, advisor.CapFacts(advisor.DefaultCap(int64(st.LogBytes/st.Entries)))))
}

func main() {
	if len(os.Args) > 1 && os.Args[1] == "eval" {
		rep, err := advisor.Eval()
		if err != nil {
			log.Fatal(err)
		}
		fmt.Print(rep)
		if !rep.Pass {
			os.Exit(1)
		}
		return
	}
	dir, err := os.MkdirTemp("", "ledger")
	if err != nil {
		log.Fatal(err)
	}
	adv, err := advisor.New(dir)
	if err != nil {
		log.Fatal(err)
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
	log.Fatal(http.ListenAndServe(":"+port, newServer(adv, c)))
}
