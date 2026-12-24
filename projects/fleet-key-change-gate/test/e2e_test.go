package test

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net"
	"net/http"
	"net/http/cookiejar"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"sync"
	"syscall"
	"testing"
	"time"

	"fleetgate/internal/wire"
)

type fleet struct {
	Phase   string `json:"phase"`
	FleetBy string `json:"fleet_why"`
	Lock    *struct {
		Holder string `json:"holder"`
	} `json:"lock"`
	Strip    struct{ Sending, Total, GapsOpen int }
	Services []struct {
		Name string
		OK   bool
	} `json:"services"`
	Alerts  []struct{ Name, Sensor, State string } `json:"alerts"`
	Sensors []struct {
		Name    string `json:"name"`
		Says    string `json:"says"`
		UsesNew bool   `json:"uses_new"`
		Touched bool   `json:"touched"`
	} `json:"sensors"`
	Ledger []struct {
		Sensor string
		State  string
	} `json:"ledger"`
	Run *struct {
		Settled     bool   `json:"settled"`
		FirstReject *int64 `json:"first_reject_ms"`
		FirstAlert  *int64 `json:"first_alert_ms"`
		LastBack    *int64 `json:"last_back_ms"`
		LateRecords int64  `json:"late_records"`
		LostRecords int64  `json:"lost_records"`
		Lost        []struct {
			Sensor  string
			Stream  string
			FromSeq int64     `json:"from_seq"`
			ToSeq   int64     `json:"to_seq"`
			From    time.Time `json:"from"`
			To      time.Time `json:"to"`
		} `json:"lost"`
		Returns []int
	} `json:"run"`
	Refusal *struct {
		Sensors []struct{ Sensor, Reason string }
	} `json:"refusal"`
}

type stack struct {
	t      *testing.T
	url    string
	base   int
	client *http.Client
	log    *safeBuffer
}

type safeBuffer struct {
	mu sync.Mutex
	b  bytes.Buffer
}

func (s *safeBuffer) Write(p []byte) (int, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.b.Write(p)
}
func (s *safeBuffer) String() string { s.mu.Lock(); defer s.mu.Unlock(); return s.b.String() }

func startStack(t *testing.T, base int, args ...string) *stack {
	t.Helper()
	bin := programs(t)
	l, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	port := l.Addr().(*net.TCPAddr).Port
	l.Close()
	out := &safeBuffer{}
	web := t.TempDir()
	os.WriteFile(filepath.Join(web, "index.html"), []byte("<!doctype html>page"), 0o600)
	cmd := exec.Command(filepath.Join(bin, "control"), append([]string{"-dir", t.TempDir(), "-base-port", fmt.Sprint(base), "-web", web, "-log-all"}, args...)...)
	cmd.Env = append(os.Environ(), fmt.Sprintf("PORT=%d", port))
	cmd.Stdout, cmd.Stderr = out, out
	if err := cmd.Start(); err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() {
		cmd.Process.Signal(syscall.SIGTERM)
		cmd.Wait()
		if strings.Contains(out.String(), "DATA RACE") {
			t.Error("a data race in one of the processes")
		}
		if t.Failed() {
			for line := range strings.Lines(out.String()) {
				if !strings.HasPrefix(line, "request GET /api/state") {
					t.Log(strings.TrimSpace(line))
				}
			}
		}
	})
	s := &stack{t: t, url: fmt.Sprintf("http://127.0.0.1:%d", port), base: base, log: out}
	s.client = s.visitor()
	return s
}

func (s *stack) visitor() *http.Client {
	jar, _ := cookiejar.New(nil)
	return &http.Client{Jar: jar, Timeout: 40 * time.Second, Transport: &http.Transport{}}
}

func (s *stack) state() *fleet {
	res, err := s.client.Get(s.url + "/api/state")
	if err != nil {
		return nil
	}
	defer res.Body.Close()
	var out struct{ Fleet *fleet }
	if err := json.NewDecoder(res.Body).Decode(&out); err != nil {
		s.t.Fatal(err)
	}
	return out.Fleet
}

func (s *stack) wait(what string, most time.Duration, ok func(*fleet) bool) *fleet {
	s.t.Helper()
	var last *fleet
	for end := time.Now().Add(most); time.Now().Before(end); time.Sleep(300 * time.Millisecond) {
		if last = s.state(); last != nil && ok(last) {
			return last
		}
	}
	s.t.Fatalf("not within %s: %s\n%+v", most, what, last)
	return nil
}

func (s *stack) post(c *http.Client, path, body string, want int) string {
	s.t.Helper()
	res, err := c.Post(s.url+path, "application/json", strings.NewReader(body))
	if err != nil {
		s.t.Fatal(err)
	}
	defer res.Body.Close()
	b, _ := io.ReadAll(res.Body)
	if res.StatusCode != want {
		s.t.Fatalf("%s %s: status %d, want %d: %s", path, body, res.StatusCode, want, b)
	}
	return string(b)
}

func (s *stack) inner(port int, path string, out any) {
	s.t.Helper()
	res, err := http.Get(fmt.Sprintf("http://127.0.0.1:%d%s", s.base+port, path))
	if err != nil {
		s.t.Fatal(err)
	}
	defer res.Body.Close()
	if err := json.NewDecoder(res.Body).Decode(out); err != nil {
		s.t.Fatal(err)
	}
}

func healthy(f *fleet) bool { return f.Phase == "healthy" && f.Lock == nil }

func TestOutageAndRecovery(t *testing.T) {
	t.Parallel()
	s := startStack(t, 21100)
	s.wait("healthy", 60*time.Second, healthy)

	s.post(s.client, "/api/apply", `{"plan":"rename-ingest-users"}`, 200)
	other := s.visitor()
	if msg := s.post(other, "/api/apply", `{"plan":"rename-ingest-users"}`, 409); !strings.Contains(msg, "Visitor 1") {
		t.Errorf("the second visitor is not told who has the fleet: %s", msg)
	}
	s.post(other, "/api/reset", ``, 409)

	f := s.wait("the first alert, from Prometheus", 40*time.Second, func(f *fleet) bool { return f.Run.FirstAlert != nil })
	if f.Run.FirstReject == nil || *f.Run.FirstReject > 10_000 {
		t.Errorf("first 401: %v", f.Run.FirstReject)
	}
	for _, x := range f.Services {
		if !x.OK {
			t.Errorf("%s is not green although only the keys are gone", x.Name)
		}
	}
	// Time for the small spool to overflow.
	s.wait("the small spool drops evidence", 40*time.Second, func(*fleet) bool { return len(s.truth("mesa-04").Dropped) > 0 })

	s.post(s.client, "/api/codes", ``, 200)
	time.Sleep(3 * time.Second)
	s.post(s.client, "/api/stop-gateway", ``, 200)
	f = s.wait("the ledger is settled", 120*time.Second, func(f *fleet) bool { return f.Run != nil && f.Run.Settled })

	if f.Run.LastBack == nil || f.Run.LateRecords == 0 || len(f.Run.Returns) == 0 {
		t.Errorf("%+v", f.Run)
	}
	dropped := s.truth("mesa-04").Dropped
	if len(f.Run.Lost) != len(dropped) || len(dropped) == 0 {
		t.Fatalf("ledger %+v\ntruth %+v", f.Run.Lost, dropped)
	}
	for _, d := range dropped {
		found := false
		for _, l := range f.Run.Lost {
			// The clock correction includes the time on the way, so the ledger is a little later than the sensor.
			near := func(a, b time.Time) bool { x := a.Sub(b); return x > -50*time.Millisecond && x < 2*time.Second }
			found = found || l.Sensor == "mesa-04" && l.Stream == d.Stream && l.FromSeq == d.From && l.ToSeq == d.To && near(l.From, d.FromTime) && near(l.To, d.ToTime)
		}
		if !found {
			t.Errorf("the ledger does not have %+v: %+v", d, f.Run.Lost)
		}
	}
	s.compareWithTruth()
}

func (s *stack) truth(name string) wire.SensorTruth {
	var all []wire.SensorTruth
	s.inner(2, "/state", &all)
	for _, x := range all {
		if x.Name == name {
			return x
		}
	}
	s.t.Fatal("no sensor", name)
	return wire.SensorTruth{}
}

// compareWithTruth asks every sensor what it wrote and dropped, and the gateway what it has.
func (s *stack) compareWithTruth() {
	s.t.Helper()
	var truth []wire.SensorTruth
	s.inner(2, "/state", &truth)
	time.Sleep(8 * time.Second)
	var gw wire.GatewayState
	s.inner(1, "/admin/state", &gw)
	have := map[string]wire.SensorState{}
	for _, x := range gw.Sensors {
		have[x.Name] = x
	}
	for _, x := range truth {
		if x.State == "asleep" {
			continue
		}
		var written, dropped int64
		for _, n := range x.Written {
			written += n
		}
		for _, d := range x.Dropped {
			dropped += d.To - d.From + 1
		}
		g := have[x.Name]
		if g.Missing != 0 || g.Lost != dropped || g.Received+g.Lost < written {
			s.t.Errorf("%s wrote %d and dropped %d; the gateway has %d, lost %d, missing %d", x.Name, written, dropped, g.Received, g.Lost, g.Missing)
		}
	}
}

func TestSafeOrder(t *testing.T) {
	t.Parallel()
	s := startStack(t, 21200)
	s.wait("healthy", 60*time.Second, healthy)
	s.post(s.client, "/api/apply", `{"plan":"safe-step-2-remove"}`, 409)
	s.post(s.client, "/api/apply", `{"plan":"rename-create-before-destroy"}`, 422)
	s.wait("the refused clicks do not keep the fleet", 5*time.Second, healthy)
	for _, x := range s.state().Sensors {
		if x.Name == "tern-05" && x.Says != "asleep" {
			t.Fatalf("a run may start while tern-05 is %s", x.Says)
		}
	}
	s.post(s.client, "/api/apply", `{"plan":"safe-step-1-add"}`, 200)
	s.wait("all but two have moved", 60*time.Second, func(f *fleet) bool {
		n := 0
		for _, x := range f.Sensors {
			if x.UsesNew {
				n++
			}
		}
		return n >= 39
	})
	time.Sleep(15 * time.Second)
	s.post(s.client, "/api/apply", `{"plan":"safe-step-2-remove"}`, 409)
	f := s.state()
	names := map[string]string{}
	for _, x := range f.Refusal.Sensors {
		names[x.Sensor] = x.Reason
	}
	if len(names) != 2 || !strings.Contains(names["tern-05"], "not used the new key yet") || !strings.Contains(names["quill-03"], "cannot take a new key") {
		t.Fatalf("in the way: %v", names)
	}
	var gw wire.GatewayState
	s.inner(1, "/admin/state", &gw)
	for _, x := range gw.Sensors {
		if x.Name == "harbor-07" && len(x.Keys) != 2 {
			t.Fatal("a refused removal removed a key")
		}
	}

	s.post(s.client, "/api/wake", `{"sensor":"tern-05"}`, 200)
	s.post(s.client, "/api/give-key", `{"sensor":"quill-03"}`, 200)
	accepted := false
	for end := time.Now().Add(60 * time.Second); !accepted && time.Now().Before(end); time.Sleep(2 * time.Second) {
		res, err := s.client.Post(s.url+"/api/apply", "application/json", strings.NewReader(`{"plan":"safe-step-2-remove"}`))
		if err != nil {
			t.Fatal(err)
		}
		res.Body.Close()
		accepted = res.StatusCode == 200
	}
	if !accepted {
		t.Fatalf("never accepted: %+v", s.state().Refusal)
	}
	f = s.wait("checked afterwards", 60*time.Second, func(f *fleet) bool { return f.Run.Settled })
	s.inner(1, "/admin/state", &gw)
	if len(f.Ledger) != 0 || len(gw.Gaps) != 0 || f.Run.LostRecords != 0 {
		t.Fatalf("the safe order left gaps: %+v", f.Ledger)
	}
	if f.Run.FirstReject != nil {
		t.Error("the safe order caused a 401")
	}
	res, err := s.client.Get(s.url + "/api/record.json")
	if err != nil {
		t.Fatal(err)
	}
	defer res.Body.Close()
	var rec struct {
		Proof []struct {
			OldLastUsed time.Time `json:"old_key_last_used"`
			NewLastUsed time.Time `json:"new_key_last_used"`
		}
		Sending int `json:"sensors_sending_after"`
	}
	if err := json.NewDecoder(res.Body).Decode(&rec); err != nil || len(rec.Proof) != 41 || rec.Sending != 60 {
		t.Fatalf("%v: %d proofs, %d sending", err, len(rec.Proof), rec.Sending)
	}
	for _, p := range rec.Proof {
		if !p.NewLastUsed.After(p.OldLastUsed) || p.OldLastUsed.IsZero() {
			t.Errorf("no proof: %+v", p)
		}
	}
	s.compareWithTruth()
}

func TestTheFleetComesBackByItself(t *testing.T) {
	t.Parallel()
	s := startStack(t, 21300, "-idle", "6s")
	s.wait("healthy", 60*time.Second, healthy)
	s.post(s.client, "/api/apply", `{"plan":"rename-ingest-users"}`, 200)
	s.wait("reset without a click", 60*time.Second, func(f *fleet) bool { return healthy(f) && strings.HasPrefix(f.FleetBy, "by itself") })

	// A plan sent to the server by mistake is neither read nor written to the log.
	for _, path := range []string{"/api/check", "/plans/rename-ingest-users.plan.json", "/"} {
		res, err := s.client.Post(s.url+path, "application/json", strings.NewReader(`{"secret":"sentinel-in-a-plan"}`))
		if err != nil {
			t.Fatal(err)
		}
		b, _ := io.ReadAll(res.Body)
		res.Body.Close()
		if res.StatusCode != 404 && res.StatusCode != 405 || strings.Contains(string(b), "sentinel") {
			t.Errorf("%s took a plan: %d %s", path, res.StatusCode, b)
		}
	}
	s.client.Get(s.url + "/?plan=sentinel-in-a-plan")
	if strings.Contains(s.log.String(), "sentinel") {
		t.Error("the request log holds what a visitor sent")
	}
	if !strings.Contains(s.log.String(), "request POST /api/apply 200") {
		t.Error("the request log is empty, so the test above proves nothing")
	}
}
