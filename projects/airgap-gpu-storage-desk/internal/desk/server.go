package desk

import (
	"encoding/json"
	"errors"
	"io/fs"
	"net/http"
)

type request struct {
	Cluster string `json:"cluster"`
	Check   string `json:"check"`
	Volume  string `json:"volume"`
	Edit    Edit   `json:"edit"`
}

func Handler(d *Desk, web fs.FS) http.Handler {
	mux := http.NewServeMux()
	reply := func(w http.ResponseWriter, code int, v any) {
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(code)
		_ = json.NewEncoder(w).Encode(v)
	}
	post := func(path string, do func(request) error) {
		mux.HandleFunc("POST "+path, func(w http.ResponseWriter, r *http.Request) {
			var in request
			if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(&in); err != nil {
				reply(w, http.StatusBadRequest, map[string]string{"error": "bad request"})
				return
			}
			if err := do(in); err != nil {
				code := http.StatusBadRequest
				if errors.Is(err, ErrBlocked) {
					code = http.StatusConflict
				}
				reply(w, code, map[string]string{"error": err.Error()})
				return
			}
			reply(w, http.StatusOK, d.State())
		})
	}
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, map[string]bool{"ok": true}) })
	mux.HandleFunc("GET /api/state", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, d.State()) })
	mux.HandleFunc("GET /api/manifests", func(w http.ResponseWriter, r *http.Request) {
		y, err := d.Manifests(r.URL.Query().Get("cluster"))
		if err != nil {
			reply(w, 404, map[string]string{"error": err.Error()})
			return
		}
		w.Header().Set("Content-Type", "text/plain; charset=utf-8")
		_, _ = w.Write([]byte(y))
	})
	post("/api/fix", func(r request) error { return d.Fix(r.Cluster, r.Check) })
	post("/api/sync", func(r request) error { _, err := d.Sync(r.Cluster); return err })
	post("/api/commit", func(r request) error { return d.Commit(r.Cluster, r.Edit) })
	post("/api/snapshot", func(r request) error { return d.Snapshot(r.Cluster, r.Volume) })
	post("/api/drop-export", func(r request) error { return d.DropExport(r.Cluster, r.Volume) })
	post("/api/reset", func(request) error { d.Reset(); return nil })
	mux.Handle("GET /", http.FileServerFS(web))
	return mux
}
