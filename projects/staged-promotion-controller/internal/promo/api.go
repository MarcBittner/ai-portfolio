package promo

import (
	"embed"
	"encoding/json"
	"errors"
	"io/fs"
	"log"
	"net/http"
	"strconv"
)

//go:embed web
var web embed.FS

// actors are fixed roles so the demo can show separation of duties without a sign-in.
var actors = map[string]bool{"release-engineer": true, "on-call-lead": true}

type body struct {
	Actor   string `json:"actor"`
	Version string `json:"version"`
	Stage   string `json:"stage"`
	Region  string `json:"region"`
	On      bool   `json:"on"`
}

func Handler(c *Controller) http.Handler {
	mux := http.NewServeMux()
	static, _ := fs.Sub(web, "web")
	mux.Handle("GET /", http.FileServerFS(static))
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) {
		if err := c.Store.db.Ping(r.Context()); err != nil {
			fail(w, err)
			return
		}
		reply(w, 200, map[string]string{"status": "ok"})
	})
	mux.HandleFunc("GET /api/state", func(w http.ResponseWriter, r *http.Request) {
		ctx := r.Context()
		fleet, err := c.Store.Fleet(ctx)
		if err != nil {
			fail(w, err)
			return
		}
		promos, err := c.Store.Promotions(ctx)
		if err != nil {
			fail(w, err)
			return
		}
		frozen, err := c.Store.Frozen(ctx)
		if err != nil {
			fail(w, err)
			return
		}
		audit, err := c.Store.Audit(ctx)
		if err != nil {
			fail(w, err)
			return
		}
		reply(w, 200, map[string]any{"clusters": fleet, "promotions": promos, "frozen": frozen, "audit": audit,
			"brokenAt": VerifyChain(audit), "releases": Releases})
	})
	mux.HandleFunc("GET /api/clusters/{name}/manifest", func(w http.ResponseWriter, r *http.Request) {
		cl, _, err := c.Store.Cluster(r.Context(), r.PathValue("name"))
		if err != nil {
			http.NotFound(w, r)
			return
		}
		w.Header().Set("Content-Type", "text/plain; charset=utf-8")
		_, _ = w.Write([]byte(Manifest(cl)))
	})
	mux.HandleFunc("GET /api/evidence/{version}", func(w http.ResponseWriter, r *http.Request) {
		audit, err := c.Store.Audit(r.Context())
		if err != nil {
			fail(w, err)
			return
		}
		v := r.PathValue("version")
		entries := []Entry{}
		for _, e := range audit {
			if e.Version == v {
				entries = append(entries, e)
			}
		}
		w.Header().Set("Content-Disposition", "attachment; filename="+strconv.Quote("change-evidence-"+v+".json"))
		reply(w, 200, map[string]any{"release": v, "chainIntact": VerifyChain(audit) == 0, "entries": entries})
	})

	post := func(path string, fn func(*http.Request, body) error) {
		mux.HandleFunc("POST "+path, func(w http.ResponseWriter, r *http.Request) {
			var b body
			if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(&b); err != nil {
				reply(w, 400, map[string]string{"error": "body must be JSON"})
				return
			}
			if !actors[b.Actor] {
				reply(w, 400, map[string]string{"error": "unknown actor"})
				return
			}
			if err := fn(r, b); err != nil {
				fail(w, err)
				return
			}
			reply(w, 200, map[string]bool{"ok": true})
		})
	}
	id := func(r *http.Request) int64 { n, _ := strconv.ParseInt(r.PathValue("id"), 10, 64); return n }
	post("/api/promotions", func(r *http.Request, b body) error {
		_, err := c.Request(r.Context(), b.Version, b.Stage, b.Actor)
		return err
	})
	post("/api/promotions/{id}/approve", func(r *http.Request, b body) error { return c.Approve(r.Context(), id(r), b.Actor) })
	post("/api/promotions/{id}/rollback", func(r *http.Request, b body) error { return c.Rollback(r.Context(), id(r), b.Actor) })
	post("/api/freezes", func(r *http.Request, b body) error { return c.Freeze(r.Context(), b.Region, b.On, b.Actor) })
	post("/api/clusters/{name}/hand-edit", func(r *http.Request, b body) error { return c.HandEdit(r.Context(), r.PathValue("name"), b.Actor) })
	post("/api/reset", func(r *http.Request, _ body) error { return c.Reset(r.Context()) })
	return mux
}

func reply(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, err error) {
	if errors.Is(err, ErrRefused) {
		reply(w, 409, map[string]string{"error": err.Error()})
		return
	}
	log.Print(err)
	reply(w, 500, map[string]string{"error": "internal error"})
}
