package main

import (
	"context"
	"embed"
	"encoding/json"
	"errors"
	"io/fs"
	"log"
	"math"
	"net/http"
	"os"
	"strings"
	"time"
)

//go:embed web
var web embed.FS

type role struct {
	Name      string `json:"name"`
	Clearance int    `json:"clearance"`
}

// The role is chosen by the visitor to show the access rules; a real deployment takes it from sign-in.
var roles = map[string]role{
	"program":  {"Program engineer (restricted)", Restricted},
	"supplier": {"Supplier engineer (controlled)", Controlled},
	"outside":  {"Outside partner (public)", Public},
}

type row struct {
	Key     string   `json:"key"`
	Kind    string   `json:"kind"`
	Title   string   `json:"title"`
	Owner   string   `json:"owner"`
	Level   int      `json:"level"`
	Unit    string   `json:"unit"`
	Op      string   `json:"op"`
	Hidden  bool     `json:"hidden"`
	Latest  *Version `json:"latest,omitempty"`
	Status  *Status  `json:"status,omitempty"`
	History []string `json:"history,omitempty"`
}

func view(g *Graph, clearance int) []row {
	out := []row{}
	for _, k := range g.Order {
		a := g.Items[k]
		r := row{Key: a.Key, Kind: a.Kind, Level: a.Level, Hidden: a.Level > clearance}
		if !r.Hidden {
			latest := *a.Latest
			latest.Inputs = visible(g, latest.Inputs, clearance)
			r.Title, r.Owner, r.Unit, r.Op, r.Latest = a.Title, a.Owner, a.Unit, a.Op, &latest
			if a.Kind == "requirement" {
				st := g.statusFor(k, clearance)
				r.Status = &st
			}
		}
		out = append(out, r)
	}
	return out
}

func visibleRef(g *Graph, r string, clearance int) bool {
	key, _, _ := strings.Cut(r, " ")
	return g.Items[key] != nil && g.Items[key].Level <= clearance
}

func visible(g *Graph, refs []string, clearance int) []string {
	out := []string{}
	for _, r := range refs {
		if visibleRef(g, r, clearance) {
			out = append(out, r)
		} else {
			out = append(out, "restricted item")
		}
	}
	return out
}

func send(w http.ResponseWriter, code int, body any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(body)
}

func fail(w http.ResponseWriter, err error) {
	if errors.Is(err, errRefused) {
		send(w, http.StatusConflict, map[string]string{"error": strings.TrimPrefix(err.Error(), "refused: ")})
		return
	}
	log.Print(err)
	send(w, http.StatusInternalServerError, map[string]string{"error": "something went wrong"})
}

func who(r *http.Request) (role, bool) {
	id := r.URL.Query().Get("role")
	if id == "" {
		id = "outside"
	}
	x, ok := roles[id]
	return x, ok
}

func Handler(s *Store) http.Handler {
	mux := http.NewServeMux()
	static, err := fs.Sub(web, "web")
	if err != nil {
		panic(err)
	}
	mux.Handle("GET /", http.FileServerFS(static))
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) {
		if err := s.db.Ping(r.Context()); err != nil {
			fail(w, err)
			return
		}
		send(w, 200, map[string]string{"status": "ok"})
	})
	api := func(pattern string, fn func(http.ResponseWriter, *http.Request, role)) {
		mux.HandleFunc(pattern, func(w http.ResponseWriter, r *http.Request) {
			x, ok := who(r)
			if !ok {
				send(w, http.StatusUnprocessableEntity, map[string]string{"error": "unknown role"})
				return
			}
			r.Body = http.MaxBytesReader(w, r.Body, 4096)
			fn(w, r, x)
		})
	}
	api("GET /api/thread", func(w http.ResponseWriter, r *http.Request, x role) {
		g, err := s.Graph(r.Context())
		if err != nil {
			fail(w, err)
			return
		}
		send(w, 200, map[string]any{"items": view(g, x.Clearance)})
	})
	api("GET /api/items/{key}", func(w http.ResponseWriter, r *http.Request, x role) {
		g, err := s.Graph(r.Context())
		if err != nil {
			fail(w, err)
			return
		}
		a := g.Items[r.PathValue("key")]
		if a == nil || a.Level > x.Clearance {
			send(w, http.StatusNotFound, map[string]string{"error": "not an item you can see"})
			return
		}
		top := a.Latest
		if e := g.evidenceFor(a.Key); e != nil && e.Level <= x.Clearance {
			top = e.Latest
		}
		lineage, err := s.Lineage(r.Context(), top.ID)
		if err != nil {
			fail(w, err)
			return
		}
		chain := []map[string]any{}
		for _, ref := range lineage {
			v := g.ByRef[ref]
			if !visibleRef(g, ref, x.Clearance) {
				chain = append(chain, map[string]any{"hidden": true})
				continue
			}
			item := g.Items[v.Key]
			chain = append(chain, map[string]any{"ref": ref, "title": item.Title, "owner": item.Owner, "value": v.Value, "unit": item.Unit,
				"uri": v.URI, "hash": v.Hash, "inputs": visible(g, v.Inputs, x.Clearance), "current": item.Latest.N == v.N})
		}
		history := []Version{}
		for _, v := range a.All {
			c := *v
			c.Inputs = visible(g, c.Inputs, x.Clearance)
			history = append(history, c)
		}
		send(w, 200, map[string]any{"chain": chain, "history": history})
	})
	api("POST /api/items/{key}/versions", func(w http.ResponseWriter, r *http.Request, x role) {
		var in struct {
			Value *float64 `json:"value"`
			Note  string   `json:"note"`
		}
		if json.NewDecoder(r.Body).Decode(&in) != nil || in.Value == nil || math.IsInf(*in.Value, 0) || *in.Value <= 0 || *in.Value > 1e9 || len(in.Note) > 200 {
			send(w, http.StatusUnprocessableEntity, map[string]string{"error": "enter a value above 0 and a note of at most 200 characters"})
			return
		}
		v, err := s.Publish(r.Context(), x.Name, x.Clearance, r.PathValue("key"), *in.Value, strings.TrimSpace(in.Note))
		if err != nil {
			fail(w, err)
			return
		}
		v.Inputs = append([]string{}, v.Inputs...)
		g, err := s.Graph(r.Context())
		if err != nil {
			fail(w, err)
			return
		}
		v.Inputs = visible(g, v.Inputs, x.Clearance)
		send(w, http.StatusCreated, v)
	})
	api("POST /api/agent/check", func(w http.ResponseWriter, r *http.Request, x role) {
		var in struct {
			Claim string `json:"claim"`
		}
		if json.NewDecoder(r.Body).Decode(&in) != nil || strings.TrimSpace(in.Claim) == "" || len(in.Claim) > 500 {
			send(w, http.StatusUnprocessableEntity, map[string]string{"error": "enter a claim of at most 500 characters"})
			return
		}
		g, err := s.Graph(r.Context())
		if err != nil {
			fail(w, err)
			return
		}
		v := g.CheckClaim(in.Claim, x.Clearance)
		if err := s.Record(r.Context(), "agent for "+x.Name, "claim judged "+v.Verdict+": "+in.Claim); err != nil {
			fail(w, err)
			return
		}
		send(w, 200, v)
	})
	api("GET /api/audit", func(w http.ResponseWriter, r *http.Request, x role) {
		entries, err := s.Audit(r.Context())
		if err != nil {
			fail(w, err)
			return
		}
		g, err := s.Graph(r.Context())
		if err != nil {
			fail(w, err)
			return
		}
		broken, altered := brokenAt(entries), g.Verify()
		shown := []Entry{}
		for i := len(entries) - 1; i >= 0 && len(shown) < 12; i-- {
			e := entries[i]
			if x.Clearance < Restricted && e.Actor != "system" && !strings.HasSuffix(e.Actor, x.Name) {
				e.Action = "(detail above your level)"
			}
			shown = append(shown, e)
		}
		send(w, 200, map[string]any{"entries": shown, "total": len(entries), "intact": broken == 0 && len(altered) == 0,
			"brokenAt": broken, "altered": len(altered)})
	})
	api("POST /api/reset", func(w http.ResponseWriter, r *http.Request, _ role) {
		if err := s.Reset(r.Context()); err != nil {
			fail(w, err)
			return
		}
		send(w, 200, map[string]string{"status": "reset"})
	})
	return mux
}

func main() {
	ctx := context.Background()
	s, err := Open(ctx, os.Getenv("DATABASE_URL"))
	if err != nil {
		log.Fatal(err)
	}
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	srv := &http.Server{Addr: ":" + port, Handler: Handler(s), ReadHeaderTimeout: 10 * time.Second}
	log.Printf("listening on :%s", port)
	log.Fatal(srv.ListenAndServe())
}
