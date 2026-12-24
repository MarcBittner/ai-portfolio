package control

import (
	"compress/gzip"
	"context"
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"log"
	"net/http"
	"os"
	"path"
	"path/filepath"
	"strings"
	"time"

	assets "fleetgate"
)

func answer(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.Header().Set("Cache-Control", "no-store")
	w.WriteHeader(status)
	json.NewEncoder(w).Encode(v)
}

const cookieName = "visitor"

func visitorOf(w http.ResponseWriter, r *http.Request) string {
	if k, err := r.Cookie(cookieName); err == nil && len(k.Value) == 32 {
		return k.Value
	}
	b := make([]byte, 16)
	rand.Read(b)
	id := hex.EncodeToString(b)
	http.SetCookie(w, &http.Cookie{Name: cookieName, Value: id, Path: "/", HttpOnly: true, SameSite: http.SameSiteLaxMode, MaxAge: 86400})
	return id
}

// action wraps a button. Its body is one small JSON object, and a refusal is an answer with a reason.
func (c *Control) action(f func(ctx context.Context, visitor string, in map[string]string) error) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		in := map[string]string{}
		if r.ContentLength != 0 {
			if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1024)).Decode(&in); err != nil {
				answer(w, 422, map[string]string{"error": "The request is not a small JSON object."})
				return
			}
		}
		// An apply goes on when the visitor closes the tab.
		ctx, cancel := context.WithTimeout(context.WithoutCancel(r.Context()), 30*time.Second)
		defer cancel()
		visitor := visitorOf(w, r)
		err := f(ctx, visitor, in)
		var no *refused
		switch {
		case err == nil:
			c.refresh()
			answer(w, 200, map[string]bool{"ok": true})
		case errors.As(err, &no):
			c.letGo(visitor)
			c.refresh()
			answer(w, no.status, map[string]string{"error": no.text})
		default:
			log.Printf("control: %s: %v", r.URL.Path, err)
			answer(w, 424, map[string]string{"error": "The gateway did not answer in time. Look at the services, or press Reset the fleet."})
		}
	}
}

func file(name, contentType string) http.HandlerFunc {
	return func(w http.ResponseWriter, _ *http.Request) {
		b, err := assets.Files.ReadFile(name)
		if err != nil {
			answer(w, 404, map[string]string{"error": "no such file"})
			return
		}
		w.Header().Set("Content-Type", contentType)
		w.Write(b)
	}
}

func (c *Control) Handler() http.Handler {
	m := http.NewServeMux()
	m.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { answer(w, 200, map[string]string{"status": "ok"}) })
	m.HandleFunc("GET /api/state", func(w http.ResponseWriter, r *http.Request) {
		id := visitorOf(w, r)
		c.mu.Lock()
		view := c.view
		you := visitorName(c.number(id))
		c.mu.Unlock()
		if view == nil {
			view = []byte("null")
		}
		answer(w, 200, map[string]any{"you": you, "fleet": json.RawMessage(view)})
	})
	m.HandleFunc("GET /api/fleet.csv", func(w http.ResponseWriter, r *http.Request) {
		f, err := c.Fleet(r.Context())
		if err != nil {
			answer(w, 409, map[string]string{"error": err.Error()})
			return
		}
		w.Header().Set("Content-Type", "text/csv; charset=utf-8")
		w.Header().Set("Cache-Control", "no-store")
		f.Write(w)
	})
	m.HandleFunc("GET /api/records/{sensor}", func(w http.ResponseWriter, r *http.Request) {
		if !c.known(r.PathValue("sensor")) {
			answer(w, 404, map[string]string{"error": "There is no sensor with this name."})
			return
		}
		var out []json.RawMessage
		if err := c.getJSON(r.Context(), c.privateURL+"/admin/records?sensor="+r.PathValue("sensor"), &out); err != nil {
			answer(w, 424, map[string]string{"error": "The gateway does not answer."})
			return
		}
		answer(w, 200, out)
	})
	m.HandleFunc("GET /api/record.json", func(w http.ResponseWriter, _ *http.Request) {
		if rec := c.lastRecord(); rec != nil {
			answer(w, 200, rec)
			return
		}
		answer(w, 404, map[string]string{"error": "There is no change record yet. It is made when the safe order has been done."})
	})
	m.HandleFunc("GET /record", func(w http.ResponseWriter, _ *http.Request) {
		rec := c.lastRecord()
		if rec == nil {
			http.Error(w, "There is no change record yet. It is made when the safe order has been done.", 404)
			return
		}
		w.Header().Set("Content-Type", "text/html; charset=utf-8")
		if err := recordPage.Execute(w, rec); err != nil {
			log.Print("control: record: ", err)
		}
	})
	m.HandleFunc("POST /api/apply", c.action(func(ctx context.Context, v string, in map[string]string) error { return c.Apply(ctx, v, in["plan"]) }))
	m.HandleFunc("POST /api/codes", c.action(func(ctx context.Context, v string, _ map[string]string) error { return c.SendCodes(ctx, v) }))
	m.HandleFunc("POST /api/stop-gateway", c.action(func(_ context.Context, v string, _ map[string]string) error { return c.StopGateway(v) }))
	m.HandleFunc("POST /api/wake", c.action(func(ctx context.Context, v string, in map[string]string) error { return c.Wake(ctx, v, in["sensor"]) }))
	m.HandleFunc("POST /api/give-key", c.action(func(ctx context.Context, v string, in map[string]string) error {
		return c.GiveKey(ctx, v, in["sensor"])
	}))
	m.HandleFunc("POST /api/reset", c.action(func(_ context.Context, v string, _ map[string]string) error { return c.Reset(v) }))

	for _, f := range []struct{ url, name, typ string }{
		{"/files/step-1-add.tf", "infra/terraform/next/keys-step-1-add.tf", "text/plain; charset=utf-8"},
		{"/files/step-2-remove.tf", "infra/terraform/next/keys-step-2-remove.tf", "text/plain; charset=utf-8"},
		{"/files/alerts.yml", "rules/alerts.yml", "text/plain; charset=utf-8"},
		{"/files/keygate-ci.yml", "infra/keygate-ci.yml", "text/plain; charset=utf-8"},
		{"/files/gateway.yaml", "infra/k8s/gateway.yaml", "text/plain; charset=utf-8"},
		{"/files/mesh.yaml", "infra/k8s/mesh.yaml", "text/plain; charset=utf-8"},
		{"/files/mesh-note.md", "infra/k8s/NOTE.md", "text/plain; charset=utf-8"},
		{"/plans/fleet.csv", "plans/fleet.csv", "text/csv; charset=utf-8"},
	} {
		m.HandleFunc("GET "+f.url, file(f.name, f.typ))
	}
	plans, _ := assets.Files.ReadDir("plans")
	for _, p := range plans {
		if strings.HasSuffix(p.Name(), ".plan.json") {
			m.HandleFunc("GET /plans/"+p.Name(), file("plans/"+p.Name(), "application/json"))
		}
	}
	for _, method := range []string{"GET", "POST"} {
		m.HandleFunc(method+" /api/", func(w http.ResponseWriter, _ *http.Request) {
			answer(w, 404, map[string]string{"error": "no such address"})
		})
	}
	m.HandleFunc("GET /", c.static)
	return c.outer(m)
}

func (c *Control) lastRecord() *Record {
	c.mu.Lock()
	defer c.mu.Unlock()
	return c.record
}

func (c *Control) static(w http.ResponseWriter, r *http.Request) {
	name := path.Clean(r.URL.Path)
	if name == "/" {
		name = "/index.html"
	}
	full := filepath.Join(c.cfg.Web, filepath.FromSlash(name))
	info, err := os.Stat(full)
	if err != nil || info.IsDir() {
		http.Error(w, "not found", 404)
		return
	}
	if strings.HasPrefix(name, "/assets/") {
		w.Header().Set("Cache-Control", "public, max-age=31536000, immutable")
	} else {
		w.Header().Set("Cache-Control", "no-cache")
	}
	if strings.HasSuffix(name, ".wasm") {
		w.Header().Set("Content-Type", "application/wasm")
		w.Header().Set("Vary", "Accept-Encoding")
		// Packed once at build time.
		if _, err := os.Stat(full + ".gz"); err == nil && takesGzip(r) {
			w.Header().Set("Content-Encoding", "gzip")
			full += ".gz"
		}
	}
	http.ServeFile(w, r, full)
}

type recorder struct {
	http.ResponseWriter
	status int
	zip    bool // the client takes gzip
	begun  bool
	gz     *gzip.Writer
}

func (r *recorder) WriteHeader(status int) {
	if !r.begun {
		r.begun, r.status = true, status
		h := r.Header()
		if r.zip && status == 200 && h.Get("Content-Encoding") == "" {
			h.Set("Content-Encoding", "gzip")
			h.Set("Vary", "Accept-Encoding")
			h.Del("Content-Length")
			r.gz, _ = gzip.NewWriterLevel(r.ResponseWriter, gzip.BestSpeed)
		}
	}
	r.ResponseWriter.WriteHeader(status)
}

func (r *recorder) Write(b []byte) (int, error) {
	if !r.begun {
		r.WriteHeader(200)
	}
	if r.gz != nil {
		return r.gz.Write(b)
	}
	return r.ResponseWriter.Write(b)
}

func takesGzip(r *http.Request) bool {
	return r.Method == "GET" && r.Header.Get("Range") == "" && strings.Contains(r.Header.Get("Accept-Encoding"), "gzip")
}

// outer adds the headers, packs text and writes the request log: method, path and status, never a query or a body.
func (c *Control) outer(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		h := w.Header()
		h.Set("Content-Security-Policy", "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'")
		h.Set("X-Content-Type-Options", "nosniff")
		h.Set("Referrer-Policy", "no-referrer")
		rec := &recorder{ResponseWriter: w, status: 200, zip: takesGzip(r)}
		next.ServeHTTP(rec, r)
		if rec.gz != nil {
			rec.gz.Close()
		}
		if c.cfg.LogAll || r.URL.Path != "/api/state" && r.URL.Path != "/health" {
			fmt.Printf("request %s %s %d\n", r.Method, r.URL.Path, rec.status)
		}
	})
}
