// Package control runs the demo: it starts the other processes, applies plans to the live fleet
// through the same calls Terraform would cause, measures what happens and serves the page.
package control

import (
	"bytes"
	"context"
	"crypto/sha256"
	"crypto/tls"
	"crypto/x509"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"slices"
	"sort"
	"strconv"
	"sync"
	"time"

	assets "fleetgate"
	"fleetgate/internal/fleet"
	"fleetgate/internal/gate"
	"fleetgate/internal/ledger"
	"fleetgate/internal/roster"
	"fleetgate/internal/wire"
)

type Config struct {
	Dir     string        // everything that may be thrown away
	Bin     string        // folder with gateway, fleet and prometheus
	Web     string        // the built page
	Ports   [4]int        // sensors, gateway private, fleet, prometheus
	Idle    time.Duration // without a click the fleet goes back to healthy after this time
	LogAll  bool
	Started string
}

// The phases of the live fleet.
const (
	Starting   = "starting"
	Healthy    = "healthy"
	Cut        = "cut off"
	Recovering = "recovering"
	Overlap    = "two keys"
	Safe       = "changed safely"
	Resetting  = "resetting"
)

const (
	planUnsafe = "rename-ingest-users"
	planTag    = "tag-ingest-users"
	planStep1  = "safe-step-1-add"
	planStep2  = "safe-step-2-remove"
	stopFor    = 20 * time.Second
	codesAtA   = 4
	codesEvery = 1200 * time.Millisecond
)

type Event struct {
	At   time.Time `json:"at"`
	Text string    `json:"text"`
	Bad  bool      `json:"bad,omitempty"`
}

type LostRange struct {
	Sensor   string    `json:"sensor"`
	Customer string    `json:"customer"`
	Stream   string    `json:"stream"`
	Records  int64     `json:"records"`
	From     time.Time `json:"from"`
	To       time.Time `json:"to"`
	FromSeq  int64     `json:"from_seq"`
	ToSeq    int64     `json:"to_seq"`
}

// Run is one change on the live fleet with everything that was measured. Times are milliseconds after the apply.
type Run struct {
	Kind        string      `json:"kind"`
	Visitor     string      `json:"visitor"`
	StartedAt   time.Time   `json:"started_at"`
	Settled     bool        `json:"settled"`
	Sensors     int         `json:"sensors"`
	FirstReject *int64      `json:"first_reject_ms"`
	FirstAlert  *int64      `json:"first_alert_ms"`
	AlertName   string      `json:"alert_name"`
	LastBack    *int64      `json:"last_back_ms"`
	GapsLate    int         `json:"gaps_late"`
	GapsLost    int         `json:"gaps_lost"`
	LateRecords int64       `json:"late_records"`
	LostRecords int64       `json:"lost_records"`
	Lost        []LostRange `json:"lost"`
	Returns     []int       `json:"returns"` // sensors back in each second, from the first one on
	Peak        int         `json:"peak"`
	Throttled   int64       `json:"throttled"`
	Stopped     bool        `json:"gateway_was_stopped"`
	Events      []Event     `json:"events"`

	targets   []string
	throttled int64
}

type lock struct {
	visitor string
	number  int
	last    time.Time
}

type Control struct {
	cfg        Config
	gateway    *proc
	fleet      *proc
	prometheus *proc
	prom       *prom
	local      *http.Client
	privateURL string
	fleetURL   string
	publicURL  string

	op sync.Mutex // one action on the fleet at a time

	mu           sync.Mutex
	phase        string
	lock         *lock
	visitors     map[string]int
	run          *Run
	last         map[string]*Run // the last settled run of each kind
	record       *Record
	pending      *Record
	refusal      *gate.Report
	fleetSince   time.Time
	fleetWhy     string
	stoppedUntil time.Time
	job          context.CancelFunc
	jobCtx       context.Context
	codesLeft    []string
	gw           wire.GatewayState
	gwAt         time.Time
	notBefore    time.Time // a gateway state from before the last reset does not count
	truth        map[string]wire.SensorTruth
	alerts       []Alert
	services     []Service
	history      []Point
	view         []byte
}

func New(cfg Config) *Control {
	u := func(scheme string, port int) string { return fmt.Sprintf("%s://127.0.0.1:%d", scheme, port) }
	addr := func(port int) string { return fmt.Sprintf("127.0.0.1:%d", port) }
	p := cfg.Ports
	c := &Control{cfg: cfg, phase: Starting, visitors: map[string]int{}, last: map[string]*Run{}, truth: map[string]wire.SensorTruth{},
		publicURL: u("https", p[0]), privateURL: u("http", p[1]), fleetURL: u("http", p[2]),
		local: &http.Client{Timeout: 4 * time.Second}, prom: &prom{u("http", p[3]), &http.Client{Timeout: 5 * time.Second}}}
	c.jobCtx, c.job = context.WithCancel(context.Background())
	gwDir := filepath.Join(cfg.Dir, "gateway")
	c.gateway = &proc{name: "gateway", env: []string{"GODEBUG=fips140=on", "GOMEMLIMIT=48MiB"},
		args: []string{filepath.Join(cfg.Bin, "gateway"), "-dir", gwDir, "-listen", addr(p[0]), "-private", addr(p[1])}}
	c.fleet = &proc{name: "fleet", env: []string{"GOMEMLIMIT=40MiB"},
		args: []string{filepath.Join(cfg.Bin, "fleet"), "-dir", filepath.Join(cfg.Dir, "fleet"), "-gateway-dir", gwDir, "-gateway", c.publicURL, "-listen", addr(p[2])}}
	pdir := filepath.Join(cfg.Dir, "prometheus")
	c.prometheus = &proc{name: "prometheus", env: []string{"GOMEMLIMIT=110MiB", "GOGC=60"},
		args: []string{filepath.Join(cfg.Bin, "prometheus"), "--config.file=" + filepath.Join(pdir, "prometheus.yml"),
			"--storage.tsdb.path=" + filepath.Join(pdir, "data"), "--web.listen-address=" + addr(p[3]),
			"--storage.tsdb.retention.time=1h", "--storage.tsdb.retention.size=64MB", "--storage.tsdb.wal-segment-size=10MB",
			"--query.max-concurrency=4", "--query.max-samples=500000", "--query.lookback-delta=10s", "--log.level=warn"}}
	return c
}

func (c *Control) Start(ctx context.Context) error {
	if err := c.writePrometheus(); err != nil {
		return err
	}
	c.prometheus.start()
	if err := c.startFleet(ctx, c.cfg.Started); err != nil {
		return err
	}
	go c.loop(ctx)
	go func() {
		if c.waitHealthy(ctx, 90*time.Second) {
			c.mu.Lock()
			c.phase = Healthy
			c.mu.Unlock()
		}
	}()
	return nil
}

func (c *Control) Stop() {
	c.job()
	for _, p := range []*proc{c.fleet, c.gateway, c.prometheus} {
		p.kill()
	}
}

func (c *Control) writePrometheus() error {
	dir := filepath.Join(c.cfg.Dir, "prometheus")
	if err := os.MkdirAll(dir, 0o700); err != nil {
		return err
	}
	rules, err := assets.Files.ReadFile("rules/alerts.yml")
	if err != nil {
		return err
	}
	if err := os.WriteFile(filepath.Join(dir, "alerts.yml"), rules, 0o600); err != nil {
		return err
	}
	conf := fmt.Sprintf(`global:
  scrape_interval: 2s
  scrape_timeout: 2s
  evaluation_interval: 2s
rule_files: [alerts.yml]
scrape_configs:
  - job_name: gateway
    static_configs:
      - targets: ["127.0.0.1:%d"]
`, c.cfg.Ports[1])
	return os.WriteFile(filepath.Join(dir, "prometheus.yml"), []byte(conf), 0o600)
}

func (c *Control) startFleet(ctx context.Context, why string) error {
	c.gateway.start()
	if err := c.waitGateway(ctx, 30*time.Second); err != nil {
		return err
	}
	c.fleet.start()
	c.mu.Lock()
	c.fleetSince, c.fleetWhy = time.Now(), why
	c.mu.Unlock()
	return nil
}

func (c *Control) waitGateway(ctx context.Context, most time.Duration) error {
	for end := time.Now().Add(most); time.Now().Before(end); {
		if c.getJSON(ctx, c.privateURL+"/readyz", &wire.Ready{}) == nil {
			if _, err := os.Stat(filepath.Join(c.cfg.Dir, "gateway", "gateway.crt")); err == nil {
				return nil
			}
		}
		select {
		case <-ctx.Done():
			return ctx.Err()
		case <-time.After(100 * time.Millisecond):
		}
	}
	return errors.New("the gateway does not get ready")
}

func (c *Control) getJSON(ctx context.Context, url string, out any) error {
	req, err := http.NewRequestWithContext(ctx, "GET", url, nil)
	if err != nil {
		return err
	}
	res, err := c.local.Do(req)
	if err != nil {
		return err
	}
	defer res.Body.Close()
	if res.StatusCode != 200 {
		return fmt.Errorf("%s: %s", url, res.Status)
	}
	return json.NewDecoder(res.Body).Decode(out)
}

func (c *Control) postJSON(ctx context.Context, url string, in, out any) error {
	b, _ := json.Marshal(in)
	req, err := http.NewRequestWithContext(ctx, "POST", url, bytes.NewReader(b))
	if err != nil {
		return err
	}
	req.Header.Set("Content-Type", "application/json")
	res, err := c.local.Do(req)
	if err != nil {
		return err
	}
	defer res.Body.Close()
	if res.StatusCode >= 300 {
		msg, _ := io.ReadAll(io.LimitReader(res.Body, 300))
		return fmt.Errorf("%s: %s", res.Status, msg)
	}
	if out == nil {
		return nil
	}
	return json.NewDecoder(res.Body).Decode(out)
}

// healthy is checked before anybody may start: all sensors send, no gap, no alert, one key each.
func (c *Control) healthy() (bool, string) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if time.Since(c.gwAt) > 4*time.Second || c.gw.StartedAt.Before(c.notBefore) {
		return false, "the gateway does not answer"
	}
	if len(c.gw.Sensors) != len(roster.All()) {
		return false, "not all sensors are known"
	}
	for _, s := range c.gw.Sensors {
		switch {
		case !sending(s, time.Now()):
			return false, s.Name + " is not sending"
		case len(s.Keys) != 1:
			return false, s.Name + " has more than one key"
		}
	}
	for _, g := range c.gw.Gaps {
		if !g.Closed() {
			return false, "evidence of " + g.Sensor + " is missing"
		}
	}
	for _, a := range c.alerts {
		if a.State == "firing" {
			return false, "the alert " + a.Name + " is on"
		}
	}
	for _, s := range c.services {
		if !s.OK {
			return false, s.Name + " is not well"
		}
	}
	return len(c.services) > 0, ""
}

// sleeperAsleep makes every run begin alike. If keys came while the sleeper is still awake, it would take
// the new one and sleep, and its old key would count as recent for the next four minutes.
func (c *Control) sleeperAsleep() bool {
	c.mu.Lock()
	defer c.mu.Unlock()
	return !slices.ContainsFunc(roster.All(), func(s roster.Sensor) bool {
		return s.Kind == roster.Sleeper && c.truth[s.Name].State != fleet.Asleep
	})
}

func (c *Control) waitHealthy(ctx context.Context, most time.Duration) bool {
	why := ""
	for end := time.Now().Add(most); time.Now().Before(end); {
		ok, reason := c.healthy()
		if ok && !c.sleeperAsleep() {
			ok, reason = false, "the sleeping sensor is still awake"
		}
		if ok {
			return true
		}
		why = reason
		select {
		case <-ctx.Done():
			return false
		case <-time.After(500 * time.Millisecond):
		}
	}
	log.Print("control: the fleet did not get healthy: ", why)
	return false
}

func sending(s wire.SensorState, now time.Time) bool {
	return !s.LastAccepted.IsZero() && now.Sub(s.LastAccepted) <= time.Duration(s.MaxSilenceMS)*time.Millisecond
}

// refresh lets a click show its result without waiting for the next second.
func (c *Control) refresh() {
	c.mu.Lock()
	defer c.mu.Unlock()
	c.view = c.render()
}

// refused is an answer to the visitor and not a fault.
type refused struct {
	status int
	text   string
}

func (r *refused) Error() string { return r.text }

func no(status int, format string, a ...any) error {
	return &refused{status, fmt.Sprintf(format, a...)}
}

func visitorName(n int) string { return "Visitor " + strconv.Itoa(n) }

func (c *Control) number(visitor string) int {
	if c.visitors[visitor] == 0 {
		c.visitors[visitor] = len(c.visitors) + 1
	}
	return c.visitors[visitor]
}

// claim gives the fleet to a visitor, or says who has it.
func (c *Control) claim(visitor string) (string, error) {
	c.mu.Lock()
	defer c.mu.Unlock()
	n := c.number(visitor)
	if c.phase == Resetting || c.phase == Starting {
		return "", no(409, "The fleet is getting ready. It takes a few seconds.")
	}
	if c.lock != nil && c.lock.visitor != visitor {
		left := max(0, c.cfg.Idle-time.Since(c.lock.last)).Round(time.Second)
		return "", no(409, "%s is using the fleet. It is free after %s without a click from them. You can watch.", visitorName(c.lock.number), left)
	}
	c.lock = &lock{visitor, n, time.Now()}
	return visitorName(n), nil
}

// letGo frees the fleet again when a click was refused and has changed nothing.
func (c *Control) letGo(visitor string) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.lock != nil && c.lock.visitor == visitor && c.phase == Healthy && c.run == nil && time.Now().After(c.stoppedUntil) {
		c.lock = nil
	}
}

func (c *Control) event(bad bool, format string, a ...any) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.run != nil {
		c.run.Events = append(c.run.Events, Event{time.Now().UTC(), fmt.Sprintf(format, a...), bad})
	}
}

func readPlan(name string) ([]byte, error) {
	return assets.Files.ReadFile("plans/" + name + ".plan.json")
}

func (c *Control) phaseIs(want ...string) bool {
	c.mu.Lock()
	defer c.mu.Unlock()
	return slices.Contains(want, c.phase)
}

func (c *Control) begin(ctx context.Context, kind, who string, targets []string) error {
	if err := c.postJSON(ctx, c.privateURL+"/admin/mark", struct{}{}, nil); err != nil {
		return err
	}
	c.mu.Lock()
	defer c.mu.Unlock()
	c.run = &Run{Kind: kind, Visitor: who, StartedAt: time.Now().UTC(), Sensors: len(targets), targets: targets, Lost: []LostRange{},
		Returns: []int{}, Events: []Event{}, throttled: c.gw.Throttled}
	c.refusal = nil
	return nil
}

// execute sends the calls of a plan to the gateway.
func (c *Control) execute(ctx context.Context, plan string) (string, error) {
	raw, err := readPlan(plan)
	if err != nil {
		return "", err
	}
	calls, _, err := callsOf(raw)
	if err != nil {
		return "", no(422, "%v", err)
	}
	for _, x := range calls {
		if err := c.iam(ctx, x.form); err != nil {
			return "", fmt.Errorf("the apply stopped: %w", err)
		}
	}
	return count(calls), nil
}

// targetsOf lists the sensors whose keys a sample plan touches.
func targetsOf() []string {
	var out []string
	for _, s := range roster.All() {
		if !s.Partner {
			out = append(out, s.Name)
		}
	}
	return out
}

// Apply runs one of the sample plans on the live fleet.
func (c *Control) Apply(ctx context.Context, visitor, plan string) error {
	who, err := c.claim(visitor)
	if err != nil {
		return err
	}
	c.op.Lock()
	defer c.op.Unlock()
	if plan == planStep2 {
		return c.remove(ctx, who)
	}
	if !slices.Contains([]string{planUnsafe, planTag, planStep1}, plan) {
		return no(422, "This plan is not offered on the live fleet.")
	}
	if !c.phaseIs(Healthy) {
		return no(409, "Start from a healthy fleet. Press Reset the fleet first.")
	}
	if ok, why := c.healthy(); !ok {
		return no(409, "The fleet is not healthy yet: %s.", why)
	}
	c.mu.Lock()
	fresh := c.freshRoster()
	c.mu.Unlock()
	if plan != planTag && !fresh {
		return no(409, "The users have been renamed already. Press Reset the fleet first.")
	}
	switch plan {
	case planUnsafe:
		if err := c.begin(ctx, "as written", who, targetsOf()); err != nil {
			return err
		}
	case planStep1:
		if err := c.begin(ctx, "two applies", who, targetsOf()); err != nil {
			return err
		}
	case planTag:
		if err := c.begin(ctx, "tag only", who, nil); err != nil {
			return err
		}
	}
	calls, err := c.execute(ctx, plan)
	if err != nil {
		return err
	}
	c.mu.Lock()
	switch plan {
	case planUnsafe:
		c.phase = Cut
	case planStep1:
		c.phase = Overlap
	}
	c.mu.Unlock()
	c.event(plan == planUnsafe, "%s applied %s: %s.", who, plan+".plan.json", calls)
	return nil
}

// freshRoster tells whether every sensor still has its first key. The sample plans start from there.
func (c *Control) freshRoster() bool {
	first := map[string]string{}
	for _, s := range roster.All() {
		first[s.Name] = s.KeyID
	}
	for _, s := range c.gw.Sensors {
		if len(s.Keys) != 1 || s.Keys[0].ID != first[s.Name] {
			return false
		}
	}
	return true
}

const lastUseQuery = "gateway_key_last_used_timestamp_seconds"

// Fleet makes the fleet list from two sources: the gateway knows who holds which key and how often each
// sensor checks in, and Prometheus knows when each key was last used. No answer means no proof.
func (c *Control) Fleet(ctx context.Context) (gate.Fleet, error) {
	var st wire.GatewayState
	if err := c.getJSON(ctx, c.privateURL+"/admin/state", &st); err != nil {
		return gate.Fleet{}, no(409, "The gateway does not answer, so there is no proof about any key.")
	}
	used, err := c.prom.query(ctx, lastUseQuery)
	if err != nil {
		return gate.Fleet{}, no(409, "Prometheus does not answer, so there is no proof about any key.")
	}
	scraped, err := c.prom.query(ctx, `timestamp(up{job="gateway"} == 1)`)
	if err != nil || len(scraped) == 0 {
		return gate.Fleet{}, no(409, "Prometheus cannot read the gateway, so there is no proof about any key.")
	}
	at := map[string]time.Time{}
	for _, s := range used {
		at[s.Labels["key_id"]] = time.UnixMilli(int64(s.Value*1000 + 0.5)).UTC()
	}
	f := gate.Fleet{AsOf: time.UnixMilli(int64(scraped[0].Value * 1000)).UTC()}
	for _, s := range st.Sensors {
		for i, k := range s.Keys {
			h := gate.Holder{Sensor: s.Name, Customer: s.Customer, Uses: k.ID, LastUsed: at[k.ID], CheckIn: time.Duration(s.CheckInMS) * time.Millisecond,
				RenewsWith: k.ID, TakesNewKey: s.TakesNewKey}
			if i > 0 {
				h.Replaces = s.Keys[i-1].ID
			}
			f.Rows = append(f.Rows, h)
		}
	}
	return f, nil
}

// remove runs the gate on the second plan with the live list. Only its pass lets the calls go out.
func (c *Control) remove(ctx context.Context, who string) error {
	if !c.phaseIs(Overlap) {
		return no(409, "There are no second keys yet. Press Add the new keys first.")
	}
	fleet, err := c.Fleet(ctx)
	if err != nil {
		return err
	}
	raw, err := readPlan(planStep2)
	if err != nil {
		return err
	}
	now := time.Now().UTC()
	rep, err := gate.Check(raw, fleet, gate.Options{Now: now})
	if err != nil {
		return err
	}
	if rep.Verdict != gate.Pass {
		c.mu.Lock()
		c.refusal = &rep
		c.mu.Unlock()
		c.event(true, "%s asked to remove the old keys. Refused, still in the way: %d.", who, rep.Sensors)
		return &refused{409, rep.Sentence}
	}
	calls, err := c.execute(ctx, planStep2)
	if err != nil {
		return err
	}
	sum := sha256.Sum256(raw)
	c.mu.Lock()
	c.refusal, c.phase = nil, Safe
	c.pending = newRecord(c.run, who, now, fleet, rep, hex.EncodeToString(sum[:]), calls)
	c.mu.Unlock()
	c.event(false, "The old keys were removed: %s.", calls)
	return nil
}

// SendCodes starts the recovery: a one-time code for every sensor without a working key, a few at a time.
func (c *Control) SendCodes(ctx context.Context, visitor string) error {
	who, err := c.claim(visitor)
	if err != nil {
		return err
	}
	c.op.Lock()
	defer c.op.Unlock()
	if !c.phaseIs(Cut) {
		return no(409, "No sensor is cut off.")
	}
	c.mu.Lock()
	c.phase = Recovering
	c.codesLeft = slices.Clone(c.run.targets)
	job := c.jobCtx
	n := len(c.codesLeft)
	c.mu.Unlock()
	c.event(false, "%s started sending enrolment codes to %d sensors, %d at a time.", who, n, codesAtA)
	go func() {
		t := time.NewTicker(codesEvery)
		defer t.Stop()
		for {
			c.mu.Lock()
			next := slices.Clone(c.codesLeft[:min(codesAtA, len(c.codesLeft))])
			c.mu.Unlock()
			for _, s := range next {
				// While the gateway is down no code can be made. The sensor stays on the list.
				if c.code(job, s) != nil {
					break
				}
				c.mu.Lock()
				c.codesLeft = c.codesLeft[1:]
				c.mu.Unlock()
			}
			c.mu.Lock()
			left := len(c.codesLeft)
			c.mu.Unlock()
			if left == 0 {
				c.event(false, "All codes are out.")
				return
			}
			select {
			case <-job.Done():
				return
			case <-t.C:
			}
		}
	}()
	return nil
}

// code makes a one-time code at the gateway and carries it to the sensor over the second channel.
func (c *Control) code(ctx context.Context, sensor string) error {
	var e wire.Enrol
	if err := c.postJSON(ctx, c.privateURL+"/admin/code?sensor="+url.QueryEscape(sensor), struct{}{}, &e); err != nil {
		return err
	}
	return c.postJSON(ctx, c.fleetURL+"/code", e, nil)
}

func (c *Control) known(sensor string) bool {
	return slices.ContainsFunc(roster.All(), func(s roster.Sensor) bool { return s.Name == sensor })
}

func (c *Control) GiveKey(ctx context.Context, visitor, sensor string) error {
	if !c.known(sensor) {
		return no(404, "There is no sensor with this name.")
	}
	who, err := c.claim(visitor)
	if err != nil {
		return err
	}
	c.op.Lock()
	defer c.op.Unlock()
	if !c.phaseIs(Overlap, Recovering, Cut) {
		return no(409, "There is no new key to give.")
	}
	if err := c.code(ctx, sensor); err != nil {
		return no(409, "The gateway did not make a code. Try again when it is back.")
	}
	c.event(false, "%s had somebody at the site type a code into %s.", who, sensor)
	return nil
}

func (c *Control) Wake(ctx context.Context, visitor, sensor string) error {
	if !c.known(sensor) {
		return no(404, "There is no sensor with this name.")
	}
	who, err := c.claim(visitor)
	if err != nil {
		return err
	}
	if err := c.postJSON(ctx, c.fleetURL+"/wake?sensor="+url.QueryEscape(sensor), struct{}{}, nil); err != nil {
		return no(409, "The sensor could not be reached.")
	}
	c.event(false, "%s asked for the link of %s to stay up.", who, sensor)
	return nil
}

// StopGateway kills the gateway process and starts it again after 20 seconds.
func (c *Control) StopGateway(visitor string) error {
	who, err := c.claim(visitor)
	if err != nil {
		return err
	}
	c.op.Lock()
	defer c.op.Unlock()
	c.mu.Lock()
	if time.Now().Before(c.stoppedUntil) {
		c.mu.Unlock()
		return no(409, "The gateway is stopped already.")
	}
	until := time.Now().Add(stopFor)
	c.stoppedUntil = until
	if c.run != nil {
		c.run.Stopped = true
	}
	job := c.jobCtx
	c.mu.Unlock()
	c.gateway.kill()
	c.event(true, "%s killed the gateway process.", who)
	go func() {
		select {
		case <-job.Done():
			return
		case <-time.After(time.Until(until)):
		}
		c.op.Lock()
		defer c.op.Unlock()
		if job.Err() != nil {
			return
		}
		c.gateway.start()
		c.event(false, "The gateway process was started again.")
	}()
	return nil
}

func (c *Control) Reset(visitor string) error {
	who, err := c.claim(visitor)
	if err != nil {
		return err
	}
	c.reset("reset by " + who)
	return nil
}

// reset throws away keys, spools and ledger and starts the fleet anew. It frees the lock only when the
// fleet has been checked.
func (c *Control) reset(why string) {
	c.mu.Lock()
	if c.phase == Resetting {
		c.mu.Unlock()
		return
	}
	c.phase = Resetting
	c.job()
	c.jobCtx, c.job = context.WithCancel(context.Background())
	c.mu.Unlock()
	go func() {
		c.op.Lock()
		defer c.op.Unlock()
		for try := 1; ; try++ {
			c.fleet.kill()
			c.gateway.kill()
			for _, d := range []string{"fleet", "gateway"} {
				if err := os.RemoveAll(filepath.Join(c.cfg.Dir, d)); err != nil {
					log.Print("control: ", err)
				}
			}
			c.mu.Lock()
			c.run, c.refusal, c.pending, c.codesLeft, c.stoppedUntil, c.gwAt = nil, nil, nil, nil, time.Time{}, time.Time{}
			c.notBefore = time.Now()
			clear(c.truth)
			c.mu.Unlock()
			err := c.startFleet(context.Background(), why)
			if err == nil && c.waitHealthy(context.Background(), 60*time.Second) {
				break
			}
			log.Printf("control: reset, try %d: %v", try, err)
		}
		c.mu.Lock()
		c.phase, c.lock = Healthy, nil
		c.mu.Unlock()
	}()
}

func (c *Control) probeClient() *http.Client {
	pem, err := os.ReadFile(filepath.Join(c.cfg.Dir, "gateway", "gateway.crt"))
	pool := x509.NewCertPool()
	if err == nil {
		pool.AppendCertsFromPEM(pem)
	}
	return &http.Client{Timeout: 2 * time.Second, Transport: &http.Transport{DisableKeepAlives: true, TLSClientConfig: &tls.Config{RootCAs: pool, MinVersion: tls.VersionTLS12}}}
}

func p95(v []int64) int64 {
	if len(v) == 0 {
		return 0
	}
	slices.Sort(v)
	return v[(len(v)-1)*95/100]
}

func (c *Control) loop(ctx context.Context) {
	t := time.NewTicker(time.Second)
	defer t.Stop()
	for n := 0; ; n++ {
		c.tick(ctx, n)
		select {
		case <-ctx.Done():
			return
		case <-t.C:
		}
	}
}

func (c *Control) tick(ctx context.Context, n int) {
	var gw wire.GatewayState
	gwErr := c.getJSON(ctx, c.privateURL+"/admin/state", &gw)
	var truth []wire.SensorTruth
	truthErr := c.getJSON(ctx, c.fleetURL+"/state", &truth)
	alerts, alertErr := c.prom.alerts(ctx)
	services := c.probe(ctx, alertErr == nil)
	var history []Point
	if n%2 == 0 {
		history, _ = c.prom.series(ctx, "fleet:sensors_sending:count", 5*time.Minute)
	}

	c.mu.Lock()
	defer c.mu.Unlock()
	if gwErr == nil {
		c.gw, c.gwAt = gw, time.Now()
	}
	if truthErr == nil {
		for _, s := range truth {
			c.truth[s.Name] = s
		}
	}
	if alertErr == nil {
		sort.Slice(alerts, func(i, j int) bool {
			return alerts[i].Since.Before(alerts[j].Since) || alerts[i].Since.Equal(alerts[j].Since) && alerts[i].Name+alerts[i].Sensor < alerts[j].Name+alerts[j].Sensor
		})
		c.alerts = alerts
	}
	c.services = services
	if history != nil {
		c.history = history
	}
	if gwErr == nil {
		c.measure()
	}
	if c.lock != nil && c.phase != Resetting && time.Since(c.lock.last) > c.cfg.Idle {
		// reset takes the same mutex, so it has to wait for this tick to end.
		go c.reset(fmt.Sprintf("by itself, %s without a click", c.cfg.Idle))
	}
	c.view = c.render()
}

// measure reads the results of the present run off the gateway's state. The caller holds the mutex.
func (c *Control) measure() {
	r := c.run
	if r == nil || r.Settled || c.phase == Resetting || c.gw.MarkedAt.IsZero() {
		return
	}
	since := func(t time.Time) *int64 { ms := t.Sub(c.gw.MarkedAt).Milliseconds(); return &ms }
	add := func(bad bool, format string, a ...any) {
		r.Events = append(r.Events, Event{time.Now().UTC(), fmt.Sprintf(format, a...), bad})
	}
	if r.FirstReject == nil && !c.gw.FirstReject.IsZero() {
		r.FirstReject = since(c.gw.FirstReject)
		r.Events = append(r.Events, Event{c.gw.FirstReject, "The gateway answered 401 for the first time.", true})
	}
	if r.FirstAlert == nil {
		for _, a := range c.alerts {
			if a.State == "firing" {
				r.FirstAlert, r.AlertName = since(time.Now()), a.Name
				add(true, "First alert from Prometheus: %s for %s.", a.Name, a.Sensor)
				break
			}
		}
	}
	customers := map[string]string{}
	back := 0
	for _, s := range c.gw.Sensors {
		customers[s.Name] = s.Customer
		if slices.Contains(r.targets, s.Name) && slices.ContainsFunc(s.Keys, func(k wire.KeyState) bool {
			return k.CreatedAt.After(c.gw.MarkedAt) && !k.LastUsed.IsZero()
		}) {
			back++
		}
	}
	r.GapsLate, r.GapsLost, r.LateRecords, r.LostRecords, r.Lost = 0, 0, 0, 0, []LostRange{}
	open := 0
	for _, g := range c.gw.Gaps {
		r.LateRecords += g.LateRecords
		r.LostRecords += g.LostRecords
		switch g.State {
		case ledger.LateComplete:
			r.GapsLate++
		case ledger.WithLoss:
			r.GapsLost++
		default:
			open++
		}
		for _, l := range g.Lost {
			r.Lost = append(r.Lost, LostRange{g.Sensor, customers[g.Sensor], g.Stream, l.To - l.From + 1, l.FromTime, l.ToTime, l.From, l.To})
		}
	}
	sort.Slice(r.Lost, func(i, j int) bool {
		return r.Lost[i].Sensor+r.Lost[i].Stream < r.Lost[j].Sensor+r.Lost[j].Stream
	})
	r.Throttled = c.gw.Throttled - r.throttled
	if r.Throttled < 0 {
		r.Throttled = c.gw.Throttled
	}
	r.Returns, r.Peak = perSecond(c.gw.Returns)

	switch {
	case c.phase == Recovering && back == len(r.targets) && r.LastBack == nil:
		r.LastBack = since(time.Now())
		add(false, "The last sensor is back with its new key.")
	case c.phase == Recovering && r.LastBack != nil && open == 0:
		r.Settled = true
		add(r.LostRecords > 0, "The ledger is settled: %d gaps late but complete, %d with loss.", r.GapsLate, r.GapsLost)
		c.phase = Healthy
		c.last[r.Kind] = r
	case c.phase == Safe && time.Since(c.pending.RemovedAt) > 12*time.Second:
		all := 0
		for _, s := range c.gw.Sensors {
			if sending(s, time.Now()) {
				all++
			}
		}
		if all < len(c.gw.Sensors) {
			return
		}
		r.Settled = true
		c.pending.finish(all, len(c.gw.Gaps), r.LostRecords)
		c.record = c.pending
		add(false, "Checked %d seconds after the removal: %d sensors send, %d gaps.", 12, all, len(c.gw.Gaps))
		c.phase = Healthy
		c.last[r.Kind] = r
	case r.Kind == "tag only" && time.Since(r.StartedAt) > 10*time.Second:
		r.Settled = true
		add(false, "Ten seconds later nothing has changed for the sensors.")
	}
}

func perSecond(back []wire.Return) ([]int, int) {
	out := []int{}
	peak := 0
	for _, b := range back {
		i := int(b.At.Sub(back[0].At) / time.Second)
		if i > 180 {
			break
		}
		for len(out) <= i {
			out = append(out, 0)
		}
		out[i]++
		peak = max(peak, out[i])
	}
	return out, peak
}
