package main

import (
	"context"
	"embed"
	"encoding/json"
	"fmt"
	"io/fs"
	"log"
	"net"
	"net/http"
	"os"
	"sort"
	"strings"
	"time"

	"vpcrec/internal/core"
	"vpcrec/internal/llm"
)

//go:embed web
var webFS embed.FS

type server struct{ llm *llm.Client }

type stateReq struct {
	Desired  []core.Res `json:"desired"`
	Observed []core.Res `json:"observed"`
	Text     string     `json:"text"`
	Mode     string     `json:"mode"`
}

func main() {
	if len(os.Args) > 1 && os.Args[1] == "eval" {
		e := core.RunEval()
		for _, r := range e.Rows {
			fmt.Printf("%-48s %d/%d\n", r.Class, r.Right, r.Total)
		}
		for _, f := range e.Fail {
			fmt.Println("FAIL", f)
		}
		if !e.Pass() {
			os.Exit(1)
		}
		return
	}
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	s := &server{llm.New(os.Getenv("LLM_GATEWAY_URL"))}
	log.Println("listening on :" + port)
	log.Fatal((&http.Server{Addr: ":" + port, Handler: s.routes(), ReadHeaderTimeout: 5 * time.Second}).ListenAndServe())
}

func (s *server) routes() http.Handler {
	mux := http.NewServeMux()
	web, _ := fs.Sub(webFS, "web")
	mux.Handle("/", http.FileServer(http.FS(web)))
	mux.HandleFunc("/health", func(w http.ResponseWriter, _ *http.Request) { w.Write([]byte("ok")) })
	mux.HandleFunc("GET /api/seed", func(w http.ResponseWriter, _ *http.Request) {
		d, o := core.Seed()
		out(w, map[string]any{"desired": d.List(), "observed": o.List(), "llm": s.llm.Enabled(), "requester": core.Requester})
	})
	mux.HandleFunc("GET /api/eval", func(w http.ResponseWriter, _ *http.Request) { out(w, core.RunEval()) })
	mux.HandleFunc("POST /api/plan", s.plan)
	mux.HandleFunc("POST /api/apply", s.apply)
	mux.HandleFunc("POST /api/change", s.change)
	mux.HandleFunc("POST /api/explain", s.explain)
	return mux
}

func out(w http.ResponseWriter, v any) {
	w.Header().Set("content-type", "application/json")
	json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, code int, msg string) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	json.NewEncoder(w).Encode(map[string]string{"error": msg})
}

func read(w http.ResponseWriter, r *http.Request) (q stateReq, d, o core.State, ok bool) {
	r.Body = http.MaxBytesReader(w, r.Body, 1<<17)
	if err := json.NewDecoder(r.Body).Decode(&q); err != nil || len(q.Desired) > 200 || len(q.Observed) > 200 {
		fail(w, 400, "bad request body")
		return
	}
	return q, core.FromList(q.Desired), core.FromList(q.Observed), true
}

func reachList(m map[string]bool) []string {
	var l []string
	for k := range m {
		l = append(l, k)
	}
	sort.Strings(l)
	return l
}

func (s *server) plan(w http.ResponseWriter, r *http.Request) {
	_, d, o, ok := read(w, r)
	if !ok {
		return
	}
	p := core.Diff(d, o)
	next, _ := core.Apply(d, o, p)
	out(w, map[string]any{"plan": p, "reach_now": reachList(core.Reach(o)), "reach_after": reachList(core.Reach(next))})
}

func (s *server) apply(w http.ResponseWriter, r *http.Request) {
	_, d, o, ok := read(w, r)
	if !ok {
		return
	}
	p := core.Diff(d, o)
	next, n := core.Apply(d, o, p)
	again := core.Diff(d, next)
	left, blocked := again.Pending()
	out(w, map[string]any{"observed": next.List(), "applied": n, "next_plan": again, "remaining": left, "blocked": blocked, "reach_now": reachList(core.Reach(next))})
}

func visitor(r *http.Request) string {
	if f := r.Header.Get("x-forwarded-for"); f != "" {
		return strings.TrimSpace(strings.Split(f, ",")[0])
	}
	h, _, _ := net.SplitHostPort(r.RemoteAddr)
	return h
}

func translatePrompt(d core.State) string {
	var sgs, vpcs, bgps []string
	seen := map[string]bool{}
	for _, x := range d.List() {
		switch x.Kind {
		case "vpc":
			vpcs = append(vpcs, x.ID)
		case "bgp":
			bgps = append(bgps, x.ID)
		case "rule":
			if !seen[x.Attrs["sg"]] {
				seen[x.Attrs["sg"]] = true
				sgs = append(sgs, x.Attrs["sg"])
			}
		}
	}
	sort.Strings(sgs)
	return "Translate the request into exactly one line, no explanation.\nALLOW <sg> tcp <port> FROM <cidr>\nREVOKE <sg> tcp <port> FROM <cidr>\nPEER <vpc> <vpc>\nADVERTISE <bgp> <cidr>\nNONE\n" +
		"sg: " + strings.Join(sgs, " ") + "\nvpc: " + strings.Join(vpcs, " ") + "\nbgp: " + strings.Join(bgps, " ") + "\nThe whole internet is 0.0.0.0/0.\nExamples:\nopen https on web to everyone => ALLOW web-sg tcp 443 FROM 0.0.0.0/0\npeer prod with shared => PEER vpc-acme-prod vpc-shared-svc\nannounce 10.1.4.0/24 on the edge => ADVERTISE bgp-edge-1 10.1.4.0/24\nclose ssh from 203.0.113.0/24 => REVOKE bastion-sg tcp 22 FROM 203.0.113.0/24"
}

func (s *server) change(w http.ResponseWriter, r *http.Request) {
	q, d, o, ok := read(w, r)
	if !ok {
		return
	}
	if len(q.Text) == 0 || len(q.Text) > 300 {
		fail(w, 400, "describe the change in 1-300 characters")
		return
	}
	resp := map[string]any{"request": q.Text}
	line, source := "", "rules"
	if q.Mode != "rules" && s.llm.Enabled() {
		ctx, cancel := context.WithTimeout(r.Context(), 85*time.Second)
		defer cancel()
		a, err := s.llm.Chat(ctx, translatePrompt(d), q.Text, visitor(r), 40)
		switch {
		case err != nil:
			resp["model_error"] = err.Error()
		default:
			resp["tier"], resp["label"], resp["model_line"] = a.Tier, a.Label, firstLine(a.Text)
			if perr := checkModelLine(firstLine(a.Text), q.Text, d); perr != nil {
				resp["model_rejected"] = perr.Error()
			} else {
				line, source = firstLine(a.Text), "model"
			}
		}
	}
	if source == "rules" {
		l, err := core.ParseRules(q.Text, d)
		if err != nil {
			resp["source"], resp["error"] = "rules", err.Error()
			out(w, resp)
			return
		}
		line = l
	}
	resp["source"], resp["line"] = source, line
	next, v := core.Judge(line, d)
	resp["verdict"] = v
	if next != nil {
		p := core.Diff(next, o)
		resp["plan"] = p
		resp["desired"] = next.List()
	}
	out(w, resp)
}

func firstLine(s string) string {
	s = strings.TrimSpace(s)
	if i := strings.IndexByte(s, '\n'); i >= 0 {
		s = s[:i]
	}
	return strings.Trim(s, "`")
}

func (s *server) explain(w http.ResponseWriter, r *http.Request) {
	_, d, o, ok := read(w, r)
	if !ok {
		return
	}
	if !s.llm.Enabled() {
		out(w, map[string]string{"error": "no model gateway configured; the plan above is already written by rules"})
		return
	}
	p := core.Diff(d, o)
	apply, blocked := p.Pending()
	var b strings.Builder
	fmt.Fprintf(&b, "%d changes will be applied, %d is blocked.\n", apply, blocked)
	for i, a := range p.Actions {
		if i >= 8 {
			break
		}
		fmt.Fprintf(&b, "- %s %s", a.Op, a.Key)
		if a.Blocked {
			b.WriteString(" (blocked: " + a.Reasons[0].Msg + ")")
		}
		b.WriteByte('\n')
	}
	ctx, cancel := context.WithTimeout(r.Context(), 85*time.Second)
	defer cancel()
	a, err := s.llm.Chat(ctx, "You are a network operator. In 2 short sentences, tell the tenant what this plan changes and why the blocked item is not applied. Use only the facts given.", b.String(), visitor(r), 60)
	if err != nil {
		fail(w, 502, err.Error())
		return
	}
	out(w, a)
}

// checkModelLine accepts a model line only if it parses and its verb agrees with the keyword
// reading of the request, so a well-formed answer to a different question is not applied.
func checkModelLine(line, request string, d core.State) error {
	if _, err := core.ApplyDSL(line, d); err != nil {
		return err
	}
	if ref, err := core.ParseRules(request, d); err == nil {
		if m, r := strings.ToUpper(strings.Fields(line)[0]), strings.Fields(ref)[0]; m != r {
			return fmt.Errorf("verb %s does not match the request, which reads as %s", m, r)
		}
	}
	return nil
}
