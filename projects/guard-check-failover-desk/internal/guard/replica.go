package guard

import (
	"encoding/json"
	"math/rand"
	"net/http"
	"sync/atomic"
	"time"
)

const maxBody = 8 << 10

type screenRequest struct {
	Agent string `json:"agent"`
	Text  string `json:"text"`
}

// ReplicaHandler serves one detector. The sleep stands in for model inference time.
func ReplicaHandler(version string) http.Handler {
	var delay atomic.Int64
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, 200, map[string]string{"status": "ok", "version": version})
	})
	mux.HandleFunc("POST /screen", func(w http.ResponseWriter, r *http.Request) {
		var req screenRequest
		if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, maxBody)).Decode(&req); err != nil {
			writeJSON(w, 400, map[string]string{"error": "bad JSON"})
			return
		}
		wait := time.Duration(15+rand.Intn(20))*time.Millisecond + time.Duration(delay.Load())*time.Millisecond
		select {
		case <-time.After(wait):
		case <-r.Context().Done():
			return
		}
		writeJSON(w, 200, Detect(version, req.Text))
	})
	mux.HandleFunc("POST /fault", func(w http.ResponseWriter, r *http.Request) {
		var f struct {
			DelayMS int64 `json:"delay_ms"`
		}
		if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, maxBody)).Decode(&f); err != nil || f.DelayMS < 0 || f.DelayMS > 5000 {
			writeJSON(w, 400, map[string]string{"error": "delay_ms must be 0 to 5000"})
			return
		}
		delay.Store(f.DelayMS)
		w.WriteHeader(204)
	})
	return mux
}

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}
