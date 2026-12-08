package server

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

func call(t *testing.T, h http.Handler, method, path, body string) (int, map[string]any, string) {
	req := httptest.NewRequest(method, path, strings.NewReader(body))
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, req)
	var m map[string]any
	_ = json.Unmarshal(rec.Body.Bytes(), &m)
	return rec.Code, m, rec.Body.String()
}

func finish(t *testing.T, h http.Handler, id string) map[string]any {
	for i := 0; i < 200; i++ {
		_, v, _ := call(t, h, "GET", "/api/runs/"+id, "")
		if v["state"] != "running" {
			return v
		}
		time.Sleep(10 * time.Millisecond)
	}
	t.Fatal("run did not finish")
	return nil
}

func TestFlow(t *testing.T) {
	gw := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		_, _ = w.Write([]byte(`{"choices":[{"message":{"content":"It matters because of 47.9x. Rotate the credential first."}}],"x_tier":"fallback","x_label":"small CPU model"}`))
	}))
	defer gw.Close()
	h := New(gw.URL, 0, nil)
	if c, _, _ := call(t, h, "GET", "/health", ""); c != 200 {
		t.Fatal(c)
	}
	_, d, _ := call(t, h, "GET", "/api/dataset", "")
	if len(d["alerts"].([]any)) != 12 {
		t.Fatalf("%v", d["alerts"])
	}
	_, r, _ := call(t, h, "POST", "/api/runs", `{}`)
	v := finish(t, h, r["id"].(string))
	if v["state"] != "done" || len(v["findings"].([]any)) != 12 {
		t.Fatalf("%v", v["state"])
	}
	_, e, _ := call(t, h, "POST", "/api/runs/"+r["id"].(string)+"/findings/A06/explain", "")
	if e["source"] != "model" || e["tier"] != "fallback" {
		t.Fatalf("%v", e)
	}
	_, e, _ = call(t, h, "POST", "/api/runs/"+r["id"].(string)+"/findings/A07/explain", "")
	if e["source"] != "template" {
		t.Fatalf("a model number not in the facts must fall back: %v", e)
	}
	_, _, md := call(t, h, "GET", "/api/runs/"+r["id"].(string)+"/report.md", "")
	if !strings.Contains(md, "## Access review") || !strings.Contains(md, "A12") {
		t.Fatal(md)
	}
}

func TestProbesAndReplay(t *testing.T) {
	h := New("", 0, nil)
	for kind, blocked := range map[string]bool{"scope": true, "write": true, "allowed": false} {
		_, p, _ := call(t, h, "POST", "/api/probe", `{"kind":"`+kind+`"}`)
		if p["blocked"] != blocked {
			t.Fatalf("%s: %v", kind, p)
		}
	}
	_, r, _ := call(t, h, "POST", "/api/runs", `{"kill_after":4}`)
	v := finish(t, h, r["id"].(string))
	if v["state"] != "stopped" {
		t.Fatalf("%v", v["state"])
	}
	_, r, _ = call(t, h, "POST", "/api/runs", `{}`)
	v = finish(t, h, r["id"].(string))
	ev := v["findings"].([]any)[0].(map[string]any)["evidence"].([]any)[0].(map[string]any)
	body, _ := json.Marshal(map[string]any{"call": ev["call"], "hash": ev["hash"]})
	_, rp, _ := call(t, h, "POST", "/api/replay", string(body))
	if rp["ok"] != true {
		t.Fatalf("%v", rp)
	}
	_, ex, _ := call(t, h, "POST", "/api/runs/"+r["id"].(string)+"/findings/A06/explain", "")
	if ex["tier"] != "offline" {
		t.Fatalf("no gateway: label must say offline: %v", ex)
	}
	if c, _, _ := call(t, h, "GET", "/api/runs/nope", ""); c != 404 {
		t.Fatal(c)
	}
}

func TestPrewarmSendsTheSameBytesAsAVisitor(t *testing.T) {
	var bodies []string
	gw := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		b := make([]byte, 4096)
		n, _ := r.Body.Read(b)
		bodies = append(bodies, string(b[:n]))
		_, _ = w.Write([]byte(`{"choices":[{"message":{"content":"Pin the key."}}],"x_tier":"free"}`))
	}))
	defer gw.Close()
	s := New(gw.URL, 0, nil)
	s.Prewarm("A06")
	_, r, _ := call(t, s, "POST", "/api/runs", `{}`)
	finish(t, s, r["id"].(string))
	call(t, s, "POST", "/api/runs/"+r["id"].(string)+"/findings/A06/explain", "")
	if len(bodies) != 2 || bodies[0] != bodies[1] {
		t.Fatalf("prewarm and visitor requests must be byte-identical for the gateway cache: %d", len(bodies))
	}
}
