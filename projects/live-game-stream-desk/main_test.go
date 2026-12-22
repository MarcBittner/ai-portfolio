package main

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func call(h http.Handler, method, path, body string) *httptest.ResponseRecorder {
	w := httptest.NewRecorder()
	h.ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
	return w
}

func TestGameFlow(t *testing.T) {
	h := newHandler(t.TempDir(), t.TempDir())
	var made struct{ ID string }
	if err := json.Unmarshal(call(h, "POST", "/api/games", "").Body.Bytes(), &made); err != nil {
		t.Fatal(err)
	}
	base := "/api/games/" + made.ID
	for _, c := range []struct {
		method, path, body string
		code               int
	}{
		{"GET", base, "", 200},
		{"GET", "/live/" + made.ID + ".m3u8", "", 200},
		{"GET", "/vod/" + made.ID + ".m3u8", "", 409},
		{"POST", base + "/network", `{"network":"weak"}`, 204},
		{"POST", base + "/network", `{"network":"moon"}`, 400},
		{"POST", base + "/plays", `{"team":"Hawks"}`, 204},
		{"GET", base + "/clips/0", "", 409},
		{"POST", base + "/end", "", 204},
		{"POST", base + "/plays", `{"team":"Hawks"}`, 409},
		{"GET", "/vod/" + made.ID + ".m3u8", "", 200},
		{"GET", "/api/games/nope", "", 404},
		{"GET", "/api/compare", "", 200},
	} {
		if w := call(h, c.method, c.path, c.body); w.Code != c.code {
			t.Errorf("%s %s: %d %s", c.method, c.path, w.Code, w.Body)
		}
	}
}
