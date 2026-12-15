package server

import (
	"encoding/json"
	"math"
	"net/http"
	"strconv"

	"channelhub/adapters/internal/channel"
)

type Server struct {
	reg *channel.Registry
}

func New(reg *channel.Registry) http.Handler {
	s := &Server{reg: reg}
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, http.StatusOK, map[string]string{"status": "ok"})
	})
	mux.HandleFunc("GET /v1/channels", s.channels)
	mux.HandleFunc("POST /v1/validate-batch", s.validateBatch)
	mux.HandleFunc("POST /v1/{channel}/publish", s.publish)
	mux.HandleFunc("POST /v1/{channel}/validate", s.validate)
	return mux
}

func writeJSON(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(v)
}

func (s *Server) channels(w http.ResponseWriter, _ *http.Request) {
	infos := []channel.Info{}
	for _, c := range s.reg.All() {
		infos = append(infos, c.Info)
	}
	writeJSON(w, http.StatusOK, map[string]any{"channels": infos, "colors": channel.Colors()})
}

func (s *Server) lookup(w http.ResponseWriter, r *http.Request) (*channel.Channel, channel.Product, bool) {
	var p channel.Product
	c, ok := s.reg.Get(r.PathValue("channel"))
	if !ok {
		writeJSON(w, http.StatusNotFound, map[string]string{"error": "unknown channel"})
		return nil, p, false
	}
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<20)).Decode(&p); err != nil {
		writeJSON(w, http.StatusBadRequest, map[string]string{"error": "invalid product json"})
		return nil, p, false
	}
	return c, p, true
}

func (s *Server) publish(w http.ResponseWriter, r *http.Request) {
	c, p, ok := s.lookup(w, r)
	if !ok {
		return
	}
	if allowed, wait := c.Allow(); !allowed {
		ms := int(math.Ceil(float64(wait.Microseconds()) / 1000))
		w.Header().Set("Retry-After", strconv.Itoa(int(math.Ceil(wait.Seconds()))))
		writeJSON(w, http.StatusTooManyRequests, map[string]any{"error": "rate limited", "retry_after_ms": ms})
		return
	}
	if issues := c.Validate(p); len(issues) > 0 {
		writeJSON(w, http.StatusUnprocessableEntity, map[string]any{"issues": issues})
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"external_id": c.ExternalID(p), "payload": c.Map(p)})
}

func (s *Server) validate(w http.ResponseWriter, r *http.Request) {
	c, p, ok := s.lookup(w, r)
	if !ok {
		return
	}
	issues := c.Validate(p)
	if issues == nil {
		issues = []channel.Issue{}
	}
	writeJSON(w, http.StatusOK, map[string]any{"ok": len(issues) == 0, "issues": issues})
}

func (s *Server) validateBatch(w http.ResponseWriter, r *http.Request) {
	var body struct {
		Products []channel.Product `json:"products"`
	}
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 4<<20)).Decode(&body); err != nil {
		writeJSON(w, http.StatusBadRequest, map[string]string{"error": "invalid json"})
		return
	}
	results := map[string]map[string][]channel.Issue{}
	for _, p := range body.Products {
		per := map[string][]channel.Issue{}
		for _, c := range s.reg.All() {
			issues := c.Validate(p)
			if issues == nil {
				issues = []channel.Issue{}
			}
			per[c.ID] = issues
		}
		results[p.SKU] = per
	}
	writeJSON(w, http.StatusOK, map[string]any{"results": results})
}
