package server

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"testing/fstest"
)

func newSrv(gw string) *Server {
	return New(gw, fstest.MapFS{"index.html": {Data: []byte("ok")}})
}

func do(t *testing.T, s *Server, method, path, body string) (int, string) {
	w := httptest.NewRecorder()
	s.ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
	return w.Code, w.Body.String()
}

func TestHealthAndPlaylists(t *testing.T) {
	s := newSrv("")
	if c, _ := do(t, s, "GET", "/health", ""); c != 200 {
		t.Fatal(c)
	}
	c, m := do(t, s, "GET", "/api/session/abc/master.m3u8?device=mobile", "")
	if c != 200 || !strings.Contains(m, "#EXT-X-STREAM-INF") || strings.Contains(m, "1080p") {
		t.Fatalf("%d %s", c, m)
	}
	c, p := do(t, s, "GET", "/api/session/abc/720p-2800.m3u8?pod=pod-b&at=3606", "")
	if c != 200 || !strings.Contains(p, "#EXT-X-CUE-OUT:30.000") || !strings.Contains(p, "#EXT-X-CUE-IN") {
		t.Fatalf("%d %s", c, p)
	}
}

func TestBuildInjectAndExplainFallback(t *testing.T) {
	s := newSrv("")
	_, b := do(t, s, "POST", "/api/build", `{"inject":"codec-mismatch"}`)
	var r buildResp
	if json.Unmarshal([]byte(b), &r); len(r.Findings) != 1 || r.Findings[0].ID != "SSAI-04" {
		t.Fatalf("%+v", r)
	}
	_, e := do(t, s, "POST", "/api/explain", `{"inject":"codec-mismatch"}`)
	var ex struct {
		Note struct{ Source, Label, Text string }
	}
	json.Unmarshal([]byte(e), &ex)
	if ex.Note.Source != "template" || !strings.Contains(ex.Note.Text, "[SSAI-04]") || ex.Note.Label == "" {
		t.Fatalf("%s", e)
	}
	_, e = do(t, s, "POST", "/api/explain", `{}`)
	if !strings.Contains(e, "clean") {
		t.Fatal(e)
	}
}

func TestExplainUsesGatewayAndRejectsBadCite(t *testing.T) {
	reply := "The creative is wrong [SSAI-04]."
	gw := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Write([]byte(`{"choices":[{"message":{"content":"` + reply + `"}}],"x_tier":"fallback","x_label":"small model"}`))
	}))
	defer gw.Close()
	s := newSrv(gw.URL)
	_, e := do(t, s, "POST", "/api/explain", `{"inject":"codec-mismatch"}`)
	if !strings.Contains(e, `"source":"model"`) || !strings.Contains(e, `"tier":"fallback"`) {
		t.Fatal(e)
	}
	reply = "The creative is wrong [SSAI-09]."
	_, e = do(t, newSrv(gw.URL), "POST", "/api/explain", `{"inject":"fps-mismatch"}`)
	if !strings.Contains(e, `"source":"template"`) || !strings.Contains(e, "rejected") {
		t.Fatal(e)
	}
}

func TestTriageAndLadderAndEval(t *testing.T) {
	s := newSrv("")
	_, b := do(t, s, "POST", "/api/triage", `{"ID":"INC-4"}`)
	if !strings.Contains(b, `"cause":"unclear"`) {
		t.Fatal(b)
	}
	if c, _ := do(t, s, "POST", "/api/triage", `{"ID":"nope"}`); c != 404 {
		t.Fatal(c)
	}
	_, l := do(t, s, "GET", "/api/ladder?minGain=2", "")
	if !strings.Contains(l, `"savingPct"`) {
		t.Fatal(l)
	}
	_, e := do(t, s, "GET", "/api/eval?disable=SSAI-04", "")
	if !strings.Contains(e, `"pass":false`) {
		t.Fatal(e)
	}
	if c, _ := do(t, s, "GET", "/api/eval?disable=x", ""); c != 400 {
		t.Fatal(c)
	}
	_, e = do(t, s, "GET", "/api/eval", "")
	if !strings.Contains(e, `"pass":true`) {
		t.Fatal(e)
	}
}

func TestLoadBusy(t *testing.T) {
	s := newSrv("")
	s.loadMu.Lock()
	if c, _ := do(t, s, "POST", "/api/load", `{}`); c != 429 {
		t.Fatal(c)
	}
	s.loadMu.Unlock()
	if c, b := do(t, s, "POST", "/api/load", `{"sessions":100,"refreshes":2,"workers":4}`); c != 200 || !strings.Contains(b, "sharded") {
		t.Fatal(c, b)
	}
}

func TestIncidentsHideTruth(t *testing.T) {
	_, b := do(t, newSrv(""), "GET", "/api/incidents", "")
	if strings.Contains(b, "ad-creative-mismatch") {
		t.Fatal("labels leaked to the client")
	}
}
