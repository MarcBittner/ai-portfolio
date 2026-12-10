// Package server exposes the rate API and the static Vue front end.
package server

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io/fs"
	"math"
	"net"
	"net/http"
	"strings"
	"time"
	"unicode/utf8"

	"rateexplorer/internal/ask"
	"rateexplorer/internal/llm"
	"rateexplorer/internal/rates"
)

type Server struct {
	Set *rates.Set
	LLM *llm.Client
	Web fs.FS
}

func (s *Server) Handler() http.Handler {
	m := http.NewServeMux()
	m.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		write(w, 200, map[string]any{"status": "ok", "rows": s.Set.Len(), "gateway": s.LLM != nil})
	})
	m.HandleFunc("GET /api/meta", s.meta)
	m.HandleFunc("GET /api/compare", s.compare)
	m.HandleFunc("GET /api/providers", s.providers)
	m.HandleFunc("POST /api/ask", s.ask)
	m.HandleFunc("POST /api/explain", s.explain)
	m.Handle("GET /", http.FileServerFS(s.Web))
	return m
}

func write(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, code int, msg string) {
	write(w, code, map[string]string{"error": msg})
}

func filterFrom(r *http.Request) rates.Filter {
	q := r.URL.Query()
	return rates.Filter{Code: q.Get("code"), Region: q.Get("region"), Plan: q.Get("plan"), Payer: q.Get("payer")}
}

func (s *Server) meta(w http.ResponseWriter, _ *http.Request) {
	write(w, 200, map[string]any{"codes": rates.Codes, "payers": rates.Payers, "regions": rates.Regions, "plans": rates.Plans, "rows": s.Set.Len(), "providers": rates.ProvidersPerRegion * len(rates.Regions)})
}

func (s *Server) run(f rates.Filter) (rates.Result, bool) {
	start := time.Now()
	res, ok := s.Set.Compare(f)
	res.ElapsedMS = math.Round(float64(time.Since(start).Microseconds())/100) / 10
	return res, ok
}

func (s *Server) compare(w http.ResponseWriter, r *http.Request) {
	res, ok := s.run(filterFrom(r))
	if !ok {
		fail(w, 400, "unknown billing code, region, plan or payer")
		return
	}
	write(w, 200, res)
}

func (s *Server) providers(w http.ResponseWriter, r *http.Request) {
	list, ok := s.Set.Providers(filterFrom(r))
	if !ok {
		fail(w, 400, "needs a known billing code and payer")
		return
	}
	write(w, 200, map[string]any{"providers": list})
}

func decode(w http.ResponseWriter, r *http.Request, v any) bool {
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(v); err != nil {
		fail(w, 400, "bad request body")
		return false
	}
	return true
}

func visitor(r *http.Request) string {
	ip := strings.TrimSpace(strings.Split(r.Header.Get("x-forwarded-for"), ",")[0])
	if ip == "" {
		ip, _, _ = net.SplitHostPort(r.RemoteAddr)
	}
	h := sha256.Sum256([]byte(ip))
	return "nre-" + hex.EncodeToString(h[:8])
}

type askReply struct {
	Filter rates.Filter `json:"filter"`
	Reader string       `json:"reader"`
	Label  string       `json:"label"`
}

func (s *Server) ask(w http.ResponseWriter, r *http.Request) {
	var in struct {
		Question string `json:"question"`
	}
	if !decode(w, r, &in) {
		return
	}
	q := strings.TrimSpace(in.Question)
	if q == "" || utf8.RuneCountInString(q) > 300 {
		fail(w, 400, "ask a question of up to 300 characters")
		return
	}
	why := "no gateway configured"
	if s.LLM != nil {
		ctx, cancel := context.WithTimeout(r.Context(), 25*time.Second)
		defer cancel()
		// Billing codes in the reply are numbers, so the catalog counts as facts for the number check.
		a := s.LLM.Ask(ctx, ask.System(), q, ask.System()+" "+q, "", visitor(r), 80)
		if a.Source == "model" {
			f, err := ask.Parse(a.Text, q)
			if err == nil {
				write(w, 200, askReply{f, "model", a.Label})
				return
			}
			why = "model reply rejected: " + err.Error()
		} else {
			why = strings.TrimPrefix(a.Label, "deterministic template ")
			why = strings.Trim(why, "()")
		}
	}
	f, ok := ask.Keywords(q)
	if !ok {
		fail(w, 422, "No procedure in the data matches that question. Try a knee MRI, colonoscopy, head CT or office visit.")
		return
	}
	write(w, 200, askReply{f, "keywords", "keyword reader (" + why + ")"})
}

func money(v float64) string { return fmt.Sprintf("$%.0f", v) }

func procedure(name string) string {
	if len(name) > 1 && name[1] >= 'a' && name[1] <= 'z' {
		return strings.ToLower(name[:1]) + name[1:]
	}
	return name
}

// Facts are computed by code; the model may only reword them.
func Facts(res rates.Result) (facts, fallback string) {
	hi, lo := res.Payers[0], res.Payers[len(res.Payers)-1]
	gap := math.Round((hi.Median/lo.Median - 1) * 100)
	where := "all regions"
	if res.Filter.Region != "" {
		where = "the " + res.Filter.Region
	}
	if res.Filter.Plan != "" {
		where += ", " + res.Filter.Plan + " plans"
	}
	fallback = fmt.Sprintf("For %s in %s, the median negotiated rate is %s. %s pays the most (median %s) and %s the least (median %s), a gap of %.0f%%. The middle half of all rates runs from %s to %s.",
		procedure(res.Code.Name), where, money(res.Market.Median), hi.Name, money(hi.Median), lo.Name, money(lo.Median), gap, money(res.Market.P25), money(res.Market.P75))
	if res.Filter.Payer != "" {
		for _, p := range res.Payers {
			if p.Name == res.Filter.Payer {
				fallback += fmt.Sprintf(" %s has a median of %s.", p.Name, money(p.Median))
			}
		}
	}
	return fallback, fallback
}

func (s *Server) explain(w http.ResponseWriter, r *http.Request) {
	var f rates.Filter
	if !decode(w, r, &f) {
		return
	}
	res, ok := s.run(f)
	if !ok || len(res.Payers) == 0 {
		fail(w, 400, "unknown billing code, region, plan or payer")
		return
	}
	facts, fallback := Facts(res)
	ctx, cancel := context.WithTimeout(r.Context(), 40*time.Second)
	defer cancel()
	a := s.LLM.Ask(ctx, "Rewrite the facts as two or three short plain sentences for a benefits manager. Use only the numbers given, written exactly as given. No advice.", facts, facts, fallback, visitor(r), 140)
	write(w, 200, a)
}
