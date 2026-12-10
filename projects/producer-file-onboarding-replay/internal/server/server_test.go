package server

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"

	"producerreplay/internal/onboard"
)

func TestPublishGateAndReplay(t *testing.T) {
	h := New(nil, []byte("page"))
	var cookie *http.Cookie
	call := func(path string, body map[string]any) (int, map[string]any) {
		b, _ := json.Marshal(body)
		r := httptest.NewRequest("POST", path, bytes.NewReader(b))
		if cookie != nil {
			r.AddCookie(cookie)
		}
		w := httptest.NewRecorder()
		h.ServeHTTP(w, r)
		if c := w.Result().Cookies(); len(c) > 0 {
			cookie = c[0]
		}
		var out map[string]any
		_ = json.Unmarshal(w.Body.Bytes(), &out)
		return w.Code, out
	}
	bad := onboard.Fixed()
	bad.Columns["producer_id"], bad.Columns["upline"] = bad.Columns["upline"], bad.Columns["producer_id"]
	if code, _ := call("/api/publish", map[string]any{"carrier": "granite", "mapping": bad, "approver": "sam"}); code != 409 {
		t.Fatalf("bad mapping published: %d", code)
	}
	if code, _ := call("/api/publish", map[string]any{"carrier": "granite", "mapping": onboard.Fixed()}); code != 400 {
		t.Fatalf("published with no approver: %d", code)
	}
	code, s := call("/api/publish", map[string]any{"carrier": "granite", "mapping": onboard.Fixed(), "approver": "sam"})
	if code != 200 || s["version"].(float64) != 2 {
		t.Fatalf("%d %v", code, s["version"])
	}
	if _, r := call("/api/rebuild", map[string]any{"carrier": "granite"}); r["match"] != true {
		t.Fatalf("%v", r)
	}
	if _, d := call("/api/draft", map[string]any{"carrier": "cedar"}); d["note"] == "" {
		t.Fatal("draft without a model must say so")
	}
}
