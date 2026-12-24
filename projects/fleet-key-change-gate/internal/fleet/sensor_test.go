package fleet

import (
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"sync"
	"testing"
	"time"

	"fleetgate/internal/roster"
	"fleetgate/internal/wire"
)

// A sensor that goes quiet without a word looks like an outage, so it has to announce the silence first.
func TestTheSleeperSaysSoBeforeItSleeps(t *testing.T) {
	var mu sync.Mutex
	told := map[string]bool{}
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var in wire.CheckIn
		json.NewDecoder(r.Body).Decode(&in)
		if r.URL.Path == "/v1/settings" && in.MaxSilenceSeconds > roster.SleepFor.Seconds() {
			mu.Lock()
			told[r.Header.Get("X-Test-Sensor")] = true
			mu.Unlock()
		}
		w.Write([]byte("{}"))
	}))
	defer srv.Close()
	dir := t.TempDir()
	factory := filepath.Join(dir, "factory.json")
	if err := os.WriteFile(factory, []byte(`{"id":"K","secret":"00"}`), 0o600); err != nil {
		t.Fatal(err)
	}
	ctx, stop := context.WithCancel(context.Background())
	var running sync.WaitGroup
	defer running.Wait()
	defer stop()
	var all []*Sensor
	for i := range 40 {
		name := fmt.Sprintf("s-%d", i)
		s, err := NewSensor(roster.Sensor{Name: name, Kind: roster.Sleeper, CheckIn: 6 * time.Second, SpoolLimit: 1 << 20},
			dir, factory, srv.URL, &http.Client{Transport: named(name)})
		if err != nil {
			t.Fatal(err)
		}
		all = append(all, s)
		running.Go(func() { s.Run(ctx) })
	}
	asleep := map[string]bool{}
	for end := time.Now().Add(9 * time.Second); len(asleep) < len(all) && time.Now().Before(end); time.Sleep(20 * time.Millisecond) {
		for _, s := range all {
			if s.Truth().State != Asleep || asleep[s.Name] {
				continue
			}
			asleep[s.Name] = true
			mu.Lock()
			if !told[s.Name] {
				t.Errorf("%s sleeps, and the gateway does not know", s.Name)
			}
			mu.Unlock()
		}
	}
	if len(asleep) < len(all) {
		t.Errorf("%d of %d went to sleep", len(asleep), len(all))
	}
}

type named string

func (n named) RoundTrip(r *http.Request) (*http.Response, error) {
	r.Header.Set("X-Test-Sensor", string(n))
	return http.DefaultTransport.RoundTrip(r)
}
