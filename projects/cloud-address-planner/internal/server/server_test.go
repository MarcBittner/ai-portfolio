package server

import (
	"net/http/httptest"
	"strings"
	"testing"
)

func TestAllocateOverHTTP(t *testing.T) {
	h := New()
	do := func(path, body string) (int, string) {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest("POST", path, strings.NewReader(body)))
		return w.Code, w.Body.String()
	}
	code, body := do("/api/allocate", `{"fleet":"a aws 10.0.0.0/20","name":"b","cloud":"aws","nodes":3,"pods_per_node":110}`)
	if code != 400 || !strings.Contains(body, "name:") {
		t.Fatal(code, body)
	}
	code, body = do("/api/allocate", `{"fleet":"a aws 10.0.0.0/20","name":"bee","cloud":"aws","nodes":3,"pods_per_node":110}`)
	if code != 200 || !strings.Contains(body, `"nodes":"10.0.16.0/28"`) {
		t.Fatal(code, body)
	}
	if code, _ = do("/api/check", `{"fleet":"`+strings.Repeat("x", 70000)+`"}`); code != 413 {
		t.Fatal(code)
	}
}
