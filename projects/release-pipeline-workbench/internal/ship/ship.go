// Package ship is the release workflow an engineer starts from the UI: build,
// sharded tests, scan, canary in one zone, a bake timer, a health gate, a human
// approval, then the remaining zones, with rollback if any gate fails.
package ship

import (
	"errors"
	"fmt"
	"sort"
	"sync"

	"workbench/internal/engine"
)

var Zones = []string{"zone-a", "zone-b", "zone-c"}

const Shards = 4

type Scenario struct {
	ID      string `json:"id"`
	Title   string `json:"title"`
	Story   string `json:"story"`
	CrashAt string `json:"-"`
	FlakyOn string `json:"-"`
	BadGate string `json:"-"`
}

var Scenarios = []Scenario{
	{ID: "clean", Title: "Clean release", Story: "Every step passes. The run stops at the approval gate and waits for a person."},
	{ID: "flaky-shard", Title: "Lost test runner", Story: "Test shard 3 loses its runner on the first attempt. The retry policy reruns only that shard.", FlakyOn: "test-shard-3"},
	{ID: "bad-canary", Title: "Canary fails its health gate", Story: "zone-a serves 4.2% errors against a 1% budget. The workflow rolls zone-a back and stops.", BadGate: "gate-zone-a"},
	{ID: "worker-crash", Title: "Worker dies after the canary deploy", Story: "The worker process is killed right after the canary deploy finished. Start a new worker and watch it resume without deploying again.", CrashAt: "deploy-zone-a"},
	{ID: "late-gate", Title: "Gate fails in the last zone", Story: "zones a and b are healthy, zone-c is not. Everything already deployed is rolled back in reverse order.", BadGate: "gate-zone-c"},
}

func ScenarioByID(id string) (Scenario, bool) {
	for _, s := range Scenarios {
		if s.ID == id {
			return s, true
		}
	}
	return Scenario{}, false
}

func execFor(sc Scenario) engine.Exec {
	return func(name string, attempt int, in string) (int, string, error) {
		secs := 20
		switch {
		case name == "build":
			secs = 240
		case len(name) > 10 && name[:10] == "test-shard":
			secs = 150
		case name == "image-scan":
			secs = 90
		case len(name) > 6 && name[:6] == "deploy":
			secs = 100
		case len(name) > 4 && name[:4] == "gate":
			secs = 30
		}
		if name == sc.FlakyOn && attempt == 1 {
			return secs, "", errors.New("runner lost: node drained during job")
		}
		if name == sc.BadGate {
			return secs, "", errors.New("error rate 4.2% over the 1% budget for " + in)
		}
		return secs, name + " ok", nil
	}
}

func CrashHook(sc Scenario) func(string, int) bool {
	if sc.CrashAt == "" {
		return nil
	}
	return func(name string, live int) bool { return name == sc.CrashAt }
}

var testRetry = engine.Retry{Max: 3, BackoffSe: 15}

// V1 is the workflow code in production.
func V1(c *engine.Ctx) (string, error) {
	if _, err := c.Activity("build", "", engine.Retry{}); err != nil {
		return "", err
	}
	for i := 1; i <= Shards; i++ {
		if _, err := c.Activity(fmt.Sprintf("test-shard-%d", i), "", testRetry); err != nil {
			return "", err
		}
	}
	if _, err := c.Activity("image-scan", "", engine.Retry{}); err != nil {
		return "", err
	}
	return rollout(c)
}

// V2 is the same release with the scan moved before the tests, shipped while a
// run is in flight. Replaying V1 history with it must fail.
func V2(c *engine.Ctx) (string, error) {
	if _, err := c.Activity("build", "", engine.Retry{}); err != nil {
		return "", err
	}
	if _, err := c.Activity("image-scan", "", engine.Retry{}); err != nil {
		return "", err
	}
	for i := 1; i <= Shards; i++ {
		if _, err := c.Activity(fmt.Sprintf("test-shard-%d", i), "", testRetry); err != nil {
			return "", err
		}
	}
	return rollout(c)
}

func rollout(c *engine.Ctx) (string, error) {
	var deployed []string
	rollback := func(why string) (string, error) {
		for i := len(deployed) - 1; i >= 0; i-- {
			if _, err := c.Activity("rollback-"+deployed[i], "", engine.Retry{Max: 3, BackoffSe: 5}); err != nil {
				return "", err
			}
		}
		return "rolled-back: " + why, nil
	}
	for i, z := range Zones {
		if _, err := c.Activity("deploy-"+z, "", engine.Retry{}); err != nil {
			return rollback(err.Error())
		}
		deployed = append(deployed, z)
		if i == 0 {
			c.Sleep("bake-5m", 300)
		}
		if _, err := c.Activity("gate-"+z, z, engine.Retry{Max: 2, BackoffSe: 10}); err != nil {
			return rollback(err.Error())
		}
		if i == 0 {
			if c.WaitSignal("approve-promotion") != "approve" {
				return rollback("promotion rejected by the release owner")
			}
		}
	}
	if _, err := c.Activity("notify", "", engine.Retry{}); err != nil {
		return "", err
	}
	return "released to " + fmt.Sprint(len(Zones)) + " zones", nil
}

func Code(v string) engine.Workflow {
	if v == "v2" {
		return V2
	}
	return V1
}

type Store struct {
	mu    sync.Mutex
	runs  map[string]*Entry
	order []string
	seq   int
}

type Entry struct {
	Run      *engine.Run
	Service  string
	Scenario Scenario
}

func NewStore() *Store { return &Store{runs: map[string]*Entry{}} }

const maxRuns = 200

func (s *Store) Start(service, scenario string) (*Entry, error) {
	sc, ok := ScenarioByID(scenario)
	if !ok {
		return nil, fmt.Errorf("unknown scenario %q", scenario)
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	s.seq++
	id := fmt.Sprintf("rel-%04d", s.seq)
	e := &Entry{Run: engine.New(id, execFor(sc), CrashHook(sc)), Service: service, Scenario: sc}
	s.runs[id] = e
	s.order = append(s.order, id)
	if len(s.order) > maxRuns {
		delete(s.runs, s.order[0])
		s.order = s.order[1:]
	}
	e.Run.Advance("v1", V1)
	return e, nil
}

func (s *Store) Get(id string) (*Entry, bool) {
	s.mu.Lock()
	defer s.mu.Unlock()
	e, ok := s.runs[id]
	return e, ok
}

// With runs f on the entry while holding the store lock.
func (s *Store) With(id string, f func(*Entry) error) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	e, ok := s.runs[id]
	if !ok {
		return fmt.Errorf("no run %q", id)
	}
	return f(e)
}

type Zone struct {
	Name  string `json:"name"`
	State string `json:"state"`
}

// ZoneStates derives each zone's state from the event history alone.
func ZoneStates(h []engine.Event) []Zone {
	st := map[string]string{}
	for _, z := range Zones {
		st[z] = "pending"
	}
	for _, e := range h {
		for _, z := range Zones {
			switch {
			case e.Name == "deploy-"+z && e.Kind == engine.EvDone:
				st[z] = "deployed"
			case e.Name == "gate-"+z && e.Kind == engine.EvDone:
				st[z] = "healthy"
			case e.Name == "gate-"+z && e.Kind == engine.EvFailed:
				st[z] = "unhealthy"
			case e.Name == "rollback-"+z && e.Kind == engine.EvDone:
				st[z] = "rolled back"
			}
		}
	}
	out := make([]Zone, 0, len(Zones))
	for _, z := range Zones {
		out = append(out, Zone{z, st[z]})
	}
	return out
}

func SortedKeys(m map[string]int) []string {
	k := make([]string, 0, len(m))
	for n := range m {
		k = append(k, n)
	}
	sort.Strings(k)
	return k
}
