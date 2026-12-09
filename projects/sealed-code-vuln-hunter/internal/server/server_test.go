package server

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"testing/fstest"
	"time"
)

func TestGuidedPath(t *testing.T) {
	h := New(nil).Handler(fstest.MapFS{})
	do := func(method, path, body string) (int, map[string]any) {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
		var out map[string]any
		_ = json.Unmarshal(w.Body.Bytes(), &out)
		return w.Code, out
	}
	code, job := do("POST", "/api/jobs", `{"air_gapped":true}`)
	if code != http.StatusAccepted {
		t.Fatal(code)
	}
	base := "/api/jobs/" + job["id"].(string)
	var v map[string]any
	for i := 0; i < 200; i++ {
		if _, v = do("GET", base, ""); v["done"] == true {
			break
		}
		time.Sleep(5 * time.Millisecond)
	}
	_, rep := do("GET", base+"/report", "")
	doc := rep["document"].(string)
	if n := strings.Count(doc, `"schema_version"`); n != 5 {
		t.Fatal("records", n)
	}
	body, _ := json.Marshal(map[string]string{"document": doc, "signature": rep["signature"].(string)})
	if _, r := do("POST", "/api/verify", string(body)); r["valid"] != true {
		t.Fatal("signature")
	}
	if _, r := do("POST", base+"/operator-read", ""); r["result"] != "denied" {
		t.Fatal("operator read", r)
	}
	if _, r := do("POST", base+"/rotate", ""); r["key_version"] != float64(2) {
		t.Fatal("rotate", r)
	}
	do("POST", base+"/shred", "")
	_, v = do("GET", base, "")
	if raw, _ := json.Marshal(v); strings.Contains(string(raw), "func DownloadReport") {
		t.Fatal("source readable after shred")
	}
	if _, a := do("GET", base+"/audit", ""); a["broken_at"] != float64(0) {
		t.Fatal("audit", a["broken_at"])
	}
	if _, a := do("GET", base+"/audit?tamper=1", ""); a["broken_at"] != float64(3) {
		t.Fatal("tamper", a["broken_at"])
	}
	if _, p := do("POST", "/api/prove", `{"unit":"webhook","input":"http://metadata.internal/"}`); p["exploited"] != "ssrf" {
		t.Fatal(p)
	}
}
