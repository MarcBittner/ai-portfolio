package main

import (
	"encoding/json"
	"io"
	"net/http"
	"net/http/cookiejar"
	"net/http/httptest"
	"strings"
	"syscall"
	"testing"
	"time"
)

type visitor struct {
	t      *testing.T
	client *http.Client
	url    string
}

func newSite(t *testing.T) (*app, *httptest.Server) {
	t.Helper()
	a, err := newApp(testRedisURL)
	must(t, err)
	srv := httptest.NewServer(a.handler())
	t.Cleanup(func() { srv.Close(); a.closeAll() })
	return a, srv
}

func visit(t *testing.T, srv *httptest.Server) *visitor {
	jar, _ := cookiejar.New(nil)
	return &visitor{t, &http.Client{Jar: jar}, srv.URL}
}

func (v *visitor) call(method, path, body string) (int, view, string) {
	v.t.Helper()
	req, _ := http.NewRequest(method, v.url+path, strings.NewReader(body))
	res, err := v.client.Do(req)
	must(v.t, err)
	defer res.Body.Close()
	raw, _ := io.ReadAll(res.Body)
	var out view
	_ = json.Unmarshal(raw, &out)
	return res.StatusCode, out, string(raw)
}

func (v *visitor) until(what string, ok func(view) bool) view {
	v.t.Helper()
	var s view
	for deadline := time.Now().Add(12 * time.Second); time.Now().Before(deadline); time.Sleep(50 * time.Millisecond) {
		if _, s, _ = v.call("GET", "/api/state", ""); ok(s) {
			return s
		}
	}
	b, _ := json.Marshal(s)
	v.t.Fatalf("never saw %s; last state %s", what, b)
	return s
}

func playing(s view) bool { return s.Phase == "playing" && s.Blocked == "" }
func done(s view) bool    { return s.Incident != nil && s.Incident.Done && s.Blocked == "" }

func (v *visitor) begin() view {
	v.t.Helper()
	code, _, body := v.call("POST", "/api/start", "")
	if code != 200 {
		v.t.Fatalf("start: %d %s", code, body)
	}
	return v.until("a running match", playing)
}

// The failure and the recovery, with real processes and real signals.
func TestKilledServerGivesTheMatchBack(t *testing.T) {
	_, srv := newSite(t)
	v := visit(t, srv)
	before := v.begin()
	if code, _, body := v.call("POST", "/api/interval", `{"seconds":1}`); code != 200 {
		t.Fatalf("interval: %d %s", code, body)
	}
	time.Sleep(1500 * time.Millisecond)
	if code, _, body := v.call("POST", "/api/kill", ""); code != 200 {
		t.Fatalf("kill: %d %s", code, body)
	}
	s := v.until("recovery", done)
	inc := s.Incident
	if inc.Failed || len(inc.Players) != 4 {
		t.Fatalf("incident: %+v", inc)
	}
	if s.Owner == before.Owner || s.Number != 2 {
		t.Fatalf("owner %s number %d", s.Owner, s.Number)
	}
	for i, step := range inc.Timeline {
		t.Logf("%6.3f %s", step.T, step.Text)
		if step.T < 0 || (i > 0 && step.T < inc.Timeline[i-1].T) {
			t.Fatal("timeline out of order")
		}
		if strings.Contains(step.Text, "given up") && (step.T < 1.5 || step.T > 3) {
			t.Fatalf("given up after %.3f s", step.T)
		}
	}
	if got := s.Runs[0].LostSeconds; got > 1.0 {
		t.Fatalf("lost %.1f s with a save every 1 s", got)
	}
	// The dead process is replaced, so there is a spare again.
	v.until("three live servers", func(s view) bool {
		for _, x := range s.Servers {
			if x.State != "spare" && x.State != "runs your match" {
				return false
			}
		}
		return true
	})
	// And it can be done again, on the new server.
	time.Sleep(500 * time.Millisecond)
	if code, _, body := v.call("POST", "/api/kill", ""); code != 200 {
		t.Fatalf("second kill: %d %s", code, body)
	}
	s = v.until("second recovery", func(s view) bool { return done(s) && s.Number == 3 })
	if s.Incident.Failed || s.Players[3].Section < 1 {
		t.Fatalf("second incident: %+v", s.Incident)
	}
}

func TestFrozenServerSaveIsRefused(t *testing.T) {
	_, srv := newSite(t)
	v := visit(t, srv)
	v.begin()
	time.Sleep(time.Second)
	if code, _, body := v.call("POST", "/api/freeze", ""); code != 200 {
		t.Fatalf("freeze: %d %s", code, body)
	}
	if code, _, _ := v.call("POST", "/api/kill", ""); code != 409 {
		t.Fatalf("a second press during recovery answered %d", code)
	}
	s := v.until("the refusal", done)
	r := s.Incident.Refused
	if s.Incident.Failed || r == nil || r.Sent != 1 || r.Current != 2 || s.Refused != 1 {
		t.Fatalf("incident: %+v refused=%d", s.Incident, s.Refused)
	}
	if !strings.Contains(s.Incident.Timeline[len(s.Incident.Timeline)-1].Text, "Refused") {
		t.Fatalf("timeline: %+v", s.Incident.Timeline)
	}
	for _, step := range s.Incident.Timeline {
		t.Logf("%6.3f %s", step.T, step.Text)
	}
	t.Logf("refused copy: %s / live: %s", r.Old, r.Live)
	// The woken server goes back to being a spare.
	v.until("spare again", func(s view) bool {
		n := 0
		for _, x := range s.Servers {
			if x.State == "spare" {
				n++
			}
		}
		return n == 2
	})
}

func TestEachVisitorHasAnOwnMatchAndOnlyTwentyRun(t *testing.T) {
	a, srv := newSite(t)
	first, second := visit(t, srv), visit(t, srv)
	first.begin()
	second.begin()
	if code, _, _ := first.call("POST", "/api/interval", `{"seconds":30}`); code != 200 {
		t.Fatal("interval")
	}
	if _, s, _ := second.call("GET", "/api/state", ""); s.Interval != 5 {
		t.Fatalf("second visitor sees interval %d", s.Interval)
	}
	for i := 2; i < maxRooms; i++ {
		if code, _, body := visit(t, srv).call("POST", "/api/start", ""); code != 200 {
			t.Fatalf("match %d: %d %s", i+1, code, body)
		}
	}
	code, _, body := visit(t, srv).call("POST", "/api/start", "")
	if code != 409 || !strings.Contains(body, "20 practice matches") {
		t.Fatalf("the 21st visitor got %d %s", code, body)
	}
	// Reset gives a fresh match with the first settings.
	first.call("POST", "/api/reset", "")
	if s := first.begin(); s.Interval != 5 || s.Number != 1 || s.Incident != nil {
		t.Fatalf("after reset: %+v", s)
	}
	// A match ends after its time.
	a.reap(time.Now().Add(matchLimit))
	if _, s, _ := first.call("GET", "/api/state", ""); s.Phase != "over" {
		t.Fatalf("phase %q", s.Phase)
	}
	if code, _, _ := first.call("POST", "/api/kill", ""); code != 409 {
		t.Fatalf("kill on an ended match: %d", code)
	}
}

func TestOnlyTheThreeIntervalsAreAccepted(t *testing.T) {
	_, srv := newSite(t)
	v := visit(t, srv)
	v.begin()
	for _, body := range []string{`{"seconds":0}`, `{"seconds":2}`, `nonsense`, strings.Repeat("9", 5000)} {
		if code, _, _ := v.call("POST", "/api/interval", body); code != 409 {
			t.Fatalf("%.20s answered %d", body, code)
		}
	}
}

// A server that dies on its own, with no button pressed, is handled the same way.
func TestServerThatDiesOnItsOwnIsReplaced(t *testing.T) {
	a, srv := newSite(t)
	v := visit(t, srv)
	v.begin()
	// A spare dies first, then the server under the match.
	var room *Room
	a.mu.Lock()
	for _, r := range a.rooms {
		room = r
	}
	a.mu.Unlock()
	kill := func(slot int) {
		room.mu.Lock()
		defer room.mu.Unlock()
		must(t, room.servers[slot].cmd.Process.Kill())
	}
	spawned := func() int {
		room.mu.Lock()
		defer room.mu.Unlock()
		return room.spawned
	}
	kill(2)
	v.until("a new spare", func(s view) bool { return spawned() == 4 && s.Servers[2].State == "spare" })
	kill(0)
	v.until("recovery and a replacement", func(s view) bool {
		n := 0
		for _, x := range s.Servers {
			if x.State == "spare" {
				n++
			}
		}
		return done(s) && s.Number == 2 && n == 2 && spawned() == 5 && !s.Incident.Failed
	})
}

// A stalled host silences all three at once; the match must still come back.
func TestAllServersSilentAtOnceStillComeBack(t *testing.T) {
	a, srv := newSite(t)
	v := visit(t, srv)
	v.begin()
	var room *Room
	a.mu.Lock()
	for _, r := range a.rooms {
		room = r
	}
	a.mu.Unlock()
	signal := func(sig syscall.Signal) {
		room.mu.Lock()
		defer room.mu.Unlock()
		for _, s := range room.servers {
			must(t, s.cmd.Process.Signal(sig))
		}
	}
	signal(syscall.SIGSTOP)
	time.Sleep(giveUpAfter + time.Second)
	signal(syscall.SIGCONT)
	s := v.until("the match back", done)
	if s.Incident.Failed {
		t.Fatalf("incident: %+v", s.Incident)
	}
}
