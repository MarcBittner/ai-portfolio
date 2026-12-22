package main

import (
	"embed"
	"encoding/base64"
	"encoding/json"
	"io"
	"io/fs"
	"log"
	"net/http"
	"os"
	"strings"
	"time"

	"gopkg.in/yaml.v3"
)

//go:embed static
var static embed.FS

const maxBody = 64 << 10

func toYAML(v obj) string {
	var b strings.Builder
	e := yaml.NewEncoder(&b)
	e.SetIndent(2)
	_ = e.Encode(v)
	return b.String()
}

// parse reads YAML or JSON and normalises it to JSON types, so the policy sees what the API server would.
func parse(text string) (obj, error) {
	var y any
	if err := yaml.Unmarshal([]byte(text), &y); err != nil {
		return nil, err
	}
	b, err := json.Marshal(y)
	if err != nil {
		return nil, err
	}
	var o obj
	if err := json.Unmarshal(b, &o); err != nil || o == nil {
		return nil, errNotObject
	}
	return o, nil
}

type errString string

func (e errString) Error() string { return string(e) }

const errNotObject = errString("that is not a Kubernetes manifest")

func reply(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, err error) { reply(w, 400, obj{"error": err.Error()}) }

type request struct {
	Manifest string `json:"manifest"`
	Settings
}

func read(w http.ResponseWriter, r *http.Request, into any) bool {
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, maxBody)).Decode(into); err != nil && err != io.EOF {
		fail(w, err)
		return false
	}
	return true
}

// admit answers a Kubernetes admission/v1 AdmissionReview: refuse, or allow with the paved-road patch.
func admit(w http.ResponseWriter, r *http.Request) {
	var review struct {
		APIVersion string `json:"apiVersion"`
		Kind       string `json:"kind"`
		Request    *struct {
			UID    string `json:"uid"`
			Object obj    `json:"object"`
		} `json:"request"`
	}
	if !read(w, r, &review) {
		return
	}
	if review.Request == nil {
		fail(w, errString("not an AdmissionReview"))
		return
	}
	resp := obj{"uid": review.Request.UID, "allowed": false}
	road := map[string]bool{"pinned-digest": true, "hardened": true, "no-token": true}
	v, out, err := Evaluate(review.Request.Object, Settings{Road: road})
	switch {
	case err != nil:
		resp["status"] = obj{"message": err.Error()}
	case !v.Allowed:
		var msg []string
		for _, f := range v.Findings {
			if !f.ByRoad {
				msg = append(msg, f.Rule+" ("+f.Where+"): "+f.Why+". "+f.Fix)
			}
		}
		resp["status"] = obj{"message": strings.Join(msg, " | ")}
	default:
		resp["allowed"] = true
		if len(v.Findings) > 0 {
			patch, _ := json.Marshal([]obj{{"op": "replace", "path": "/spec", "value": out["spec"]}})
			resp["patchType"] = "JSONPatch"
			resp["patch"] = base64.StdEncoding.EncodeToString(patch)
		}
	}
	reply(w, 200, obj{"apiVersion": "admission.k8s.io/v1", "kind": "AdmissionReview", "response": resp})
}

func routes() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, obj{"ok": true}) })
	mux.HandleFunc("GET /api/samples", func(w http.ResponseWriter, _ *http.Request) {
		var out []obj
		for _, s := range samples() {
			out = append(out, obj{"id": s.ID, "label": s.Label, "manifest": toYAML(s.Doc)})
		}
		reply(w, 200, obj{"samples": out, "rules": rules})
	})
	mux.HandleFunc("POST /api/check", func(w http.ResponseWriter, r *http.Request) {
		var q request
		if !read(w, r, &q) {
			return
		}
		doc, err := parse(q.Manifest)
		if err != nil {
			fail(w, err)
			return
		}
		v, ran, err := Evaluate(doc, q.Settings)
		if err != nil {
			fail(w, err)
			return
		}
		fixed, err := Compliant(doc)
		if err != nil {
			fail(w, err)
			return
		}
		reply(w, 200, obj{"verdict": v, "wouldRun": toYAML(ran), "fixed": toYAML(fixed)})
	})
	mux.HandleFunc("POST /api/attacks", func(w http.ResponseWriter, r *http.Request) {
		var q request
		if !read(w, r, &q) {
			return
		}
		res, err := Attacks(q.Settings)
		if err != nil {
			fail(w, err)
			return
		}
		reply(w, 200, obj{"attacks": res})
	})
	mux.HandleFunc("POST /api/fleet", func(w http.ResponseWriter, r *http.Request) {
		var q request
		if !read(w, r, &q) {
			return
		}
		res, err := Fleet(q.Settings)
		if err != nil {
			fail(w, err)
			return
		}
		reply(w, 200, res)
	})
	mux.HandleFunc("POST /admit", admit)
	sub, _ := fs.Sub(static, "static")
	mux.Handle("GET /", http.FileServer(http.FS(sub)))
	return mux
}

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	srv := &http.Server{Addr: ":" + port, Handler: routes(), ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 10 * time.Second, WriteTimeout: 15 * time.Second}
	log.Printf("listening on :%s", port)
	log.Fatal(srv.ListenAndServe())
}
