package api

import (
	"bytes"
	"encoding/json"
	"mime/multipart"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"sync"
	"testing"

	"remote-build-slowdown-triage/internal/sample"
)

func post(t *testing.T, h http.Handler, files map[string][]byte, fields map[string]string) (int, map[string]any) {
	t.Helper()
	var body bytes.Buffer
	w := multipart.NewWriter(&body)
	for k, v := range fields {
		_ = w.WriteField(k, v)
	}
	for k, v := range files {
		p, _ := w.CreateFormFile(k, k+".json")
		_, _ = p.Write(v)
	}
	_ = w.Close()
	req := httptest.NewRequest("POST", "/api/analyze", &body)
	req.Header.Set("Content-Type", w.FormDataContentType())
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, req)
	var out map[string]any
	if err := json.Unmarshal(rec.Body.Bytes(), &out); err != nil {
		t.Fatalf("%d %s", rec.Code, rec.Body)
	}
	return rec.Code, out
}

func TestCutOffUploadIsRefusedThenReadOnRequest(t *testing.T) {
	h := New("")
	slow := sample.Slow()
	files := map[string][]byte{"baseline": sample.Baseline(), "slow": slow[:len(slow)*7/10]}
	code, out := post(t, h, files, nil)
	if code != 422 || out["code"] != "truncated" || out["file"] != "slow" || out["complete"].(float64) < 100 {
		t.Fatal(code, out)
	}
	code, out = post(t, h, files, map[string]string{"allowPartial": "true"})
	if code != 200 || out["confidence"] != "partial" || !strings.HasPrefix(out["headline"].(string), "Partial log") {
		t.Fatal(code, out["confidence"], out["headline"])
	}
	// The end-to-end test comes after the break, so its 2m 22s must not count as baseline time.
	if base := out["base"].(map[string]any); base["actions"].(float64) != 261 || out["residual"].(float64) > 0.1*out["delta"].(float64) {
		t.Fatal("whole baseline compared with a cut log", base, out["residual"], out["delta"])
	}
}

func TestBadUploads(t *testing.T) {
	h := New("")
	for name, c := range map[string]struct {
		files map[string][]byte
		code  int
	}{
		"one log":   {map[string][]byte{"baseline": sample.Baseline()}, 400},
		"not a log": {map[string][]byte{"baseline": sample.Baseline(), "slow": []byte("<html>")}, 422},
		"too big":   {map[string][]byte{"baseline": sample.Baseline(), "slow": bytes.Repeat([]byte(" "), maxLog+10)}, 413},
	} {
		if code, out := post(t, h, c.files, nil); code != c.code {
			t.Errorf("%s: %d %v", name, code, out)
		}
	}
}

func TestVisitorsDoNotSeeEachOther(t *testing.T) {
	h := New("")
	var wg sync.WaitGroup
	for i := range 6 {
		wg.Add(1)
		go func() {
			defer wg.Done()
			slow, want := sample.Slow(), "both"
			if i%2 == 0 {
				slow, want = sample.Baseline(), "none"
			}
			if code, out := post(t, h, map[string][]byte{"baseline": sample.Baseline(), "slow": slow}, nil); code != 200 || out["verdict"] != want {
				t.Error(code, out["verdict"], out["error"])
			}
		}()
	}
	wg.Wait()
}

func TestHealthAndSample(t *testing.T) {
	h := New("")
	for _, path := range []string{"/health", "/api/sample/slow.json", "/api/sample/baseline.json"} {
		rec := httptest.NewRecorder()
		h.ServeHTTP(rec, httptest.NewRequest("GET", path, nil))
		if rec.Code != 200 {
			t.Error(path, rec.Code)
		}
	}
}

func TestServesTheBuiltFrontEnd(t *testing.T) {
	dir := t.TempDir()
	if err := os.WriteFile(dir+"/index.html", []byte("<title>triage</title>"), 0o600); err != nil {
		t.Fatal(err)
	}
	h := New(dir)
	for path, want := range map[string]int{"/": 200, "/some/page": 200, "/../../etc/passwd": 200, "/api/nothing": 404} {
		rec := httptest.NewRecorder()
		req := httptest.NewRequest("GET", "/", nil)
		req.URL.Path = path
		h.ServeHTTP(rec, req)
		if rec.Code != want && !(strings.Contains(path, "..") && rec.Code >= 300) {
			t.Errorf("%s: %d", path, rec.Code)
		}
		if strings.Contains(rec.Body.String(), "root:") {
			t.Error("escaped the folder")
		}
	}
}
