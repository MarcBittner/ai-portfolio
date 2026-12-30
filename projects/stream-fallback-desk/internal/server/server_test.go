package server

import (
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"stream-fallback-desk/internal/gateway"
)

func TestAPI(t *testing.T) {
	up := httptest.NewServer(gateway.Upstream())
	defer up.Close()
	s := httptest.NewServer(New(up.URL))
	defer s.Close()
	get := func(method, path, body string) (int, string) {
		req, _ := http.NewRequest(method, s.URL+path, strings.NewReader(body))
		r, err := http.DefaultClient.Do(req)
		if err != nil {
			t.Fatal(err)
		}
		defer r.Body.Close()
		b, _ := io.ReadAll(r.Body)
		return r.StatusCode, string(b)
	}
	if c, _ := get("GET", "/health", ""); c != 200 {
		t.Fatalf("health %d", c)
	}
	if c, b := get("GET", "/", ""); c != 200 || !strings.Contains(b, "Stream Fallback Desk") {
		t.Fatalf("page %d", c)
	}
	if c, b := get("GET", "/api/stream?primary=north&fault=cut&strategy=continue", ""); c != 200 || !strings.Contains(b, `"complete":true`) {
		t.Fatalf("stream %d %s", c, b)
	}
	if c, _ := get("GET", "/api/stream?primary=nobody&fault=cut&strategy=continue", ""); c != 400 {
		t.Fatalf("bad provider got %d", c)
	}
	if c, _ := get("POST", "/api/inspect", strings.Repeat("x", maxPaste+1)); c != 413 {
		t.Fatalf("oversize paste got %d", c)
	}
}
