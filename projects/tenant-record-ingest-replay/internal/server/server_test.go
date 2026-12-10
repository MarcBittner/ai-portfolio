package server

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func call(t *testing.T, h http.Handler, method, path, body string) (int, map[string]any) {
	t.Helper()
	req := httptest.NewRequest(method, path, strings.NewReader(body))
	req.Header.Set("x-session", "t")
	w := httptest.NewRecorder()
	h.ServeHTTP(w, req)
	var m map[string]any
	_ = json.Unmarshal(w.Body.Bytes(), &m)
	return w.Code, m
}

const glu = `{"group":"cedar-clinics|GLU-SER|mmol/L","mode":"%s"}`

func TestWrongRuleCannotBeApproved(t *testing.T) {
	h := New(nil, nil)
	call(t, h, "POST", "/api/propose", strings.Replace(glu, "%s", "wrong", 1))
	if code, _ := call(t, h, "POST", "/api/approve", strings.Replace(glu, "%s", "", 1)); code != 409 {
		t.Fatalf("got %d", code)
	}
}

func TestProposeApproveReplay(t *testing.T) {
	h := New(nil, nil)
	code, m := call(t, h, "POST", "/api/propose", strings.Replace(glu, "%s", "model", 1))
	if code != 200 || m["verdict"].(map[string]any)["ok"] != true {
		t.Fatal(code, m)
	}
	if code, m = call(t, h, "POST", "/api/approve", strings.Replace(glu, "%s", "", 1)); code != 200 || m["released"].(float64) == 0 {
		t.Fatal(code, m)
	}
	if _, m = call(t, h, "POST", "/api/replay", ""); m["match"] != true {
		t.Fatal(m)
	}
	if _, m = call(t, h, "POST", "/api/resend", ""); m["before"] != m["after"] {
		t.Fatal(m)
	}
}
