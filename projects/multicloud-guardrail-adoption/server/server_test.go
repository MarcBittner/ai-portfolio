package server

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

func call(t *testing.T, h http.Handler, method, path, body string, out any) int {
	t.Helper()
	w := httptest.NewRecorder()
	h.ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
	if out != nil {
		if err := json.Unmarshal(w.Body.Bytes(), out); err != nil {
			t.Fatal(err)
		}
	}
	return w.Code
}

func TestAdoptionAndExceptions(t *testing.T) {
	h, err := New()
	if err != nil {
		t.Fatal(err)
	}
	var before, after State
	call(t, h, "GET", "/api/state", "", &before)
	ex := `{"team":"engine-build","control":"signed-images","approver":"priya","reason":"signing lands next sprint","days":30}`
	if code := call(t, h, "POST", "/api/exception", ex, &after); code != 200 || after.Excepted != 1 || after.Passing != before.Passing {
		t.Fatalf("exception: %d %+v", code, after.Excepted)
	}
	if code := call(t, h, "POST", "/api/exception", strings.Replace(ex, "30", "400", 1), nil); code != 422 {
		t.Fatalf("long exception accepted: %d", code)
	}
	call(t, h, "POST", "/api/adopt", `{"team":"engine-build"}`, &after)
	if after.Passing <= before.Passing || after.Excepted != 0 {
		t.Fatalf("adoption did not move: %d -> %d", before.Passing, after.Passing)
	}
}

func TestCheckAndAdmission(t *testing.T) {
	h, err := New()
	if err != nil {
		t.Fatal(err)
	}
	var res struct {
		Merge    bool
		Findings []struct{ Control string }
	}
	call(t, h, "POST", "/api/check", `{"kind":"terraform","text":"resource \"aws_iam_access_key\" \"k\" {\n user = \"x\"\n}"}`, &res)
	if res.Merge || len(res.Findings) != 1 || res.Findings[0].Control != "no-static-keys" {
		t.Fatalf("%+v", res)
	}
	if code := call(t, h, "POST", "/api/check", `{"kind":"terraform","text":"resource {"}`, nil); code != 422 {
		t.Fatalf("bad input: %d", code)
	}
	var adm struct{ Response struct{ Allowed bool } }
	call(t, h, "POST", "/admit", `{"request":{"uid":"1","object":{"kind":"Deployment","metadata":{"name":"a"},"spec":{"template":{"spec":{"containers":[{"name":"a","image":"x:latest"}]}}}}}}}`, &adm)
	if adm.Response.Allowed {
		t.Fatal("unsigned image admitted")
	}
}

func TestCredentialRules(t *testing.T) {
	ca, err := newAuthority()
	if err != nil {
		t.Fatal(err)
	}
	for name, r := range map[string]Request{
		"too long":      {"bidder", "admin", 60, "priya"},
		"owner approve": {"bidder", "admin", 10, "dana"},
		"no approver":   {"bidder", "admin", 10, ""},
		"agent admin":   {"triage-agent", "admin", 10, "priya"},
	} {
		if _, err := ca.issue(r); err == nil {
			t.Errorf("%s: issued", name)
		}
	}
	c, err := ca.issue(Request{"bidder", "admin", 15, "priya"})
	if err != nil {
		t.Fatal(err)
	}
	if id, err := ca.verify(c.PEM, time.Now()); err != nil || id != "spiffe://platform.example.net/ads-delivery/bidder" {
		t.Fatal(id, err)
	}
	if _, err := ca.verify(c.PEM, time.Now().Add(16*time.Minute)); err == nil {
		t.Fatal("expired certificate accepted")
	}
}
