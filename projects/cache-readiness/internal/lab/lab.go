package lab

import (
	"context"
	"errors"
	"fmt"
	"log"
	"net"
	"net/http"
	"runtime/debug"
	"sort"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"syscall"
	"time"

	"github.com/prometheus/client_golang/prometheus"
	"github.com/redis/go-redis/v9"
	sdktrace "go.opentelemetry.io/otel/sdk/trace"
)

const (
	BigRecords  = 10000
	profileSize = 900
	bucketMS    = 500
	history     = 1200
	// riskyFor is how long an abandoned "Make it risky" stays before the lab undoes it.
	riskyFor = 6 * time.Minute
)

type NodeState struct {
	Port   int      `json:"port"`
	Alive  bool     `json:"alive"`
	Role   string   `json:"role"`
	Fail   bool     `json:"fail"`
	Master int      `json:"replica_of,omitempty"`
	Slots  int      `json:"slots"`
	Ranges [][2]int `json:"ranges,omitempty"`
	OpsSec float64  `json:"ops_per_sec"`
	Used   int64    `json:"used_memory"`
	Max    int64    `json:"maxmemory"`
	Keys   int64    `json:"keys"`
	Policy string   `json:"policy"`
	Linked bool     `json:"linked,omitempty"`
}

type Point struct {
	T    int64   `json:"t"`
	RPS  float64 `json:"rps"`
	Err  float64 `json:"errors_per_sec"`
	Shed float64 `json:"shed_per_sec"`
	P50  float64 `json:"p50_ms"`
	P99  float64 `json:"p99_ms"`
	// RedisP99 leaves out the wait on the store and in the load generator.
	RedisP99 float64         `json:"redis_p99_ms"`
	Store    int64           `json:"store_waiting"`
	Ops      map[int]float64 `json:"ops"`
	Mem      map[int]int64   `json:"mem"`
}

type Lab struct {
	Cluster *Cluster
	API     *API
	Store   *Store
	Load    *Load
	Traces  *Traces
	Reg     *prometheus.Registry
	tp      *sdktrace.TracerProvider

	FullRate, IdleRate atomic.Int64
	lastWatch          atomic.Int64
	lastEvict          atomic.Int64
	fixedAt            atomic.Int64
	// OnFrozen reviews the cluster while the freeze action holds a primary stopped.
	OnFrozen func(context.Context, *Run) (string, error)

	mu     sync.Mutex
	points []Point
	nodes  []NodeState
	run    *Run
	cancel context.CancelFunc
	past   map[string]*Run
	risky  time.Time
	seq    int
	ctx    context.Context
}

func New(cfg Config) *Lab {
	l := &Lab{Cluster: NewCluster(cfg), Store: NewStore(), Traces: NewTraces(), Reg: prometheus.NewRegistry(),
		past: map[string]*Run{}}
	l.tp = sdktrace.NewTracerProvider(sdktrace.WithBatcher(l.Traces, sdktrace.WithBatchTimeout(200*time.Millisecond)),
		sdktrace.WithSampler(sdktrace.ParentBased(sdktrace.TraceIDRatioBased(0.002))))
	l.FullRate.Store(1200)
	l.IdleRate.Store(40)
	l.API = &API{cluster: l.Cluster, Store: l.Store, tracer: l.tp.Tracer("device-api"), provider: l.tp, metrics: newMetrics(l.Reg, l.Store)}
	l.API.Layout.Store(TagBucketed)
	return l
}

// Start forms the cluster, seeds it and begins the load.
func (l *Lab) Start(ctx context.Context) error {
	l.ctx = ctx
	fctx, cancel := context.WithTimeout(ctx, 40*time.Second)
	defer cancel()
	if err := l.Cluster.Form(fctx); err != nil {
		return err
	}
	if err := l.API.Use(Plain); err != nil {
		return err
	}
	if err := l.Seed(fctx); err != nil {
		return err
	}
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		return err
	}
	mux := http.NewServeMux()
	mux.HandleFunc("POST /v1/lookup", l.API.handle)
	srv := &http.Server{Handler: mux}
	go srv.Serve(ln)
	go func() { <-ctx.Done(); srv.Close(); l.Cluster.Stop() }()
	l.Load = NewLoad("http://" + ln.Addr().String())
	l.Load.Retire = l.retire
	l.Load.Rate.Store(l.IdleRate.Load())
	go l.Load.Run(ctx)
	go l.record(ctx)
	go l.topology(ctx)
	return nil
}

// Seed writes the known devices: an identity record and a visit history with a TTL.
func (l *Lab) Seed(ctx context.Context) error {
	rdb := l.API.Redis()
	now := strconv.FormatInt(time.Now().Unix(), 10)
	for off := 0; off < Devices; off += 500 {
		p := rdb.Pipeline()
		for n := off; n < off+500 && n < Devices; n++ {
			fp := DeviceID(n)
			l.Store.Put(fp, "v_"+fp)
			p.HSet(ctx, "id:{"+fp+"}", "visitor", "v_"+fp, "last", now)
			p.LPush(ctx, "vh:{"+fp+"}", now, now, now)
			p.Expire(ctx, "vh:{"+fp+"}", historyTTL)
		}
		if _, err := p.Exec(ctx); err != nil {
			return fmt.Errorf("seed: %w", err)
		}
	}
	return nil
}

func (l *Lab) retire(fps []string) {
	ctx, cancel := context.WithTimeout(l.ctx, 10*time.Second)
	defer cancel()
	p := l.API.Redis().Pipeline()
	for _, fp := range fps {
		l.Store.Delete(fp)
		p.Unlink(ctx, "id:{"+fp+"}")
		p.Unlink(ctx, "vh:{"+fp+"}")
		p.Unlink(ctx, "vel:{"+fp+"}")
	}
	// A shard that is down keeps its few records until the lab is rebuilt.
	p.Exec(ctx)
}

// Watch marks that someone is looking, which turns the load up to the full rate.
func (l *Lab) Watch() { l.lastWatch.Store(time.Now().UnixNano()) }

func (l *Lab) watched() bool {
	return time.Since(time.Unix(0, l.lastWatch.Load())) < 8*time.Second
}

func (l *Lab) record(ctx context.Context) {
	tick := time.NewTicker(bucketMS * time.Millisecond)
	defer tick.Stop()
	last := time.Now()
	for {
		select {
		case <-ctx.Done():
			return
		case now := <-tick.C:
			secs := now.Sub(last).Seconds()
			last = now
			l.mu.Lock()
			busy := l.run != nil && l.run.State == "running"
			risky := !l.risky.IsZero()
			expired := risky && !busy && time.Since(l.risky) > riskyFor
			l.mu.Unlock()
			if expired {
				l.Do("reset", "the lab (left risky too long)")
			}
			rate := l.IdleRate.Load()
			if busy || l.watched() {
				rate = l.FullRate.Load()
			}
			l.Load.Rate.Store(rate)
			w := l.Load.drain()
			p := Point{T: now.UnixMilli(), Store: l.Store.Waiting(), Ops: map[int]float64{}, Mem: map[int]int64{}}
			s := make([]Stamped, len(w))
			for i, x := range w {
				s[i] = Stamped{OK: x.ok, Shed: x.shed, MS: x.ms}
			}
			st := Summarise(s)
			p.RPS, p.Err, p.Shed = float64(st.Requests)/secs, float64(st.Errors)/secs, float64(st.Shed)/secs
			p.P50, p.P99 = st.P50, st.P99
			redisMS := l.API.drainRedis()
			sort.Float64s(redisMS)
			p.RedisP99 = Percentile(redisMS, 0.99)
			l.mu.Lock()
			for _, n := range l.nodes {
				if n.Role == "primary" && n.Slots > 0 {
					p.Ops[n.Port], p.Mem[n.Port] = n.OpsSec, n.Used
				}
			}
			l.points = append(l.points, p)
			if len(l.points) > history {
				l.points = l.points[len(l.points)-history:]
			}
			l.mu.Unlock()
		}
	}
}

func infoFields(s string) map[string]string {
	m := map[string]string{}
	for _, line := range strings.Split(s, "\r\n") {
		if k, v, ok := strings.Cut(line, ":"); ok {
			m[k] = v
		}
	}
	return m
}

func (l *Lab) topology(ctx context.Context) {
	prev := map[int]float64{}
	evicted := map[int]int64{}
	at := map[int]time.Time{}
	tick := time.NewTicker(bucketMS * time.Millisecond)
	defer tick.Stop()
	for {
		select {
		case <-ctx.Done():
			return
		case <-tick.C:
		}
		ms := l.Cluster.Members(ctx)
		ids := map[string]int{}
		for _, m := range ms {
			ids[m.ID] = m.Port
		}
		var out []NodeState
		for _, port := range l.Cluster.All() {
			n := NodeState{Port: port, Alive: l.Cluster.Alive(port), Role: "spare"}
			if m := byPort(ms, port); m != nil {
				n.Fail, n.Slots, n.Ranges = m.Fail, m.SlotCount(), m.Slots
				n.Role = "primary"
				if !m.Primary {
					n.Role, n.Master = "replica", ids[m.MasterID]
				}
			}
			if n.Alive {
				cctx, cancel := context.WithTimeout(ctx, 700*time.Millisecond)
				s, err := l.Cluster.Admin(port).Info(cctx, "memory", "stats", "replication", "keyspace").Result()
				cancel()
				if err == nil {
					f := infoFields(s)
					total, _ := strconv.ParseFloat(f["total_commands_processed"], 64)
					if t, ok := at[port]; ok && total >= prev[port] {
						n.OpsSec = (total - prev[port]) / time.Since(t).Seconds()
					}
					prev[port], at[port] = total, time.Now()
					n.Used, _ = strconv.ParseInt(f["used_memory"], 10, 64)
					n.Max, _ = strconv.ParseInt(f["maxmemory"], 10, 64)
					n.Policy = f["maxmemory_policy"]
					n.Linked = f["master_link_status"] == "up"
					e, _ := strconv.ParseInt(f["evicted_keys"], 10, 64)
					if was, ok := evicted[port]; ok && e > was {
						l.lastEvict.Store(time.Now().UnixNano())
					}
					evicted[port] = e
					if k, _, ok := strings.Cut(strings.TrimPrefix(f["db0"], "keys="), ","); ok {
						n.Keys, _ = strconv.ParseInt(k, 10, 64)
					}
				}
			}
			out = append(out, n)
		}
		l.mu.Lock()
		l.nodes = out
		l.mu.Unlock()
	}
}

// CleanWindow covers one scrape, the one-minute eviction rate and the few
// seconds of it the lab's review reads.
const (
	MetricsWindow = 5 * time.Second
	CleanWindow   = 72 * time.Second
	// settle is how long the window still holds memory readings from before a fix.
	settle = 12 * time.Second
)

func (l *Lab) cleanIn() int64 {
	var left time.Duration
	for _, x := range []struct {
		at   int64
		hold time.Duration
	}{{l.lastEvict.Load(), CleanWindow}, {l.fixedAt.Load(), settle}} {
		if x.at != 0 {
			left = max(left, x.hold-time.Since(time.Unix(0, x.at)))
		}
	}
	return left.Milliseconds()
}

// State is what the page polls.
type State struct {
	Nodes  []NodeState `json:"nodes"`
	Points []Point     `json:"points"`
	Run    *Run        `json:"run"`
	Risky  bool        `json:"risky"`
	Target int64       `json:"target_rps"`
	Full   int64       `json:"full_rps"`
	Idle   int64       `json:"idle_rps"`
	Lost   int64       `json:"generator_dropped"`
	Client string      `json:"client_settings"`
	Now    int64       `json:"now"`
	// CleanIn is how long until the last eviction is out of the review's window.
	CleanIn int64 `json:"clean_in_ms"`
}

func (l *Lab) State(since int64) State {
	l.mu.Lock()
	defer l.mu.Unlock()
	i := len(l.points)
	for i > 0 && l.points[i-1].T > since {
		i--
	}
	return State{Nodes: l.nodes, Points: append([]Point{}, l.points[i:]...), Run: l.run.copy(), Risky: !l.risky.IsZero(),
		Target: l.Load.Rate.Load(), Full: l.FullRate.Load(), Idle: l.IdleRate.Load(), Lost: l.Load.Dropped.Load(), Client: l.API.Settings().Name,
		Now: time.Now().UnixMilli(), CleanIn: l.cleanIn()}
}

func (l *Lab) pointsSince(t int64) []Point {
	l.mu.Lock()
	defer l.mu.Unlock()
	i := len(l.points)
	for i > 0 && l.points[i-1].T >= t {
		i--
	}
	return append([]Point{}, l.points[i:]...)
}

// Last returns the most recent finished run of a kind, with its chart data.
func (l *Lab) Last(kind string) *Run {
	l.mu.Lock()
	defer l.mu.Unlock()
	return l.past[kind]
}

var ErrBusy = errors.New("the lab is busy")

type action struct {
	title string
	eta   time.Duration
	f     func(*Lab, context.Context, *Run) error
}

var actions = map[string]action{
	"risky":     {"Make it risky", 6 * time.Second, (*Lab).makeRisky},
	"fix":       {"Fix it", 10 * time.Second, (*Lab).fixIt},
	"reset":     {"Reset", 8 * time.Second, (*Lab).reset},
	"freeze":    {"Freeze a primary and review it", 20 * time.Second, (*Lab).freeze},
	"failover":  {"Kill a primary", 45 * time.Second, (*Lab).proofFailover},
	"hotkey":    {"One customer makes one shard hot", 60 * time.Second, (*Lab).proofHotKey},
	"eviction":  {"Eviction policies side by side", 30 * time.Second, (*Lab).proofEviction},
	"scaling":   {"Add a shard under load", 50 * time.Second, (*Lab).proofScaling},
	"coldcache": {"Cold cache, flooded store", 60 * time.Second, (*Lab).proofColdCache},
}

// Do starts an action under the one lab lock and returns at once.
func (l *Lab) Do(kind, by string) (*Run, error) {
	a, ok := actions[kind]
	if !ok {
		return nil, fmt.Errorf("unknown action %q", kind)
	}
	l.mu.Lock()
	defer l.mu.Unlock()
	if l.run != nil && l.run.State == "running" {
		return l.run.copy(), ErrBusy
	}
	l.seq++
	ctx, cancel := context.WithTimeout(l.ctx, 3*time.Minute)
	r := &Run{ID: l.seq, Kind: kind, Title: a.title, By: by, Started: time.Now(), ETASec: int(a.eta.Seconds()), State: "running",
		Events: []Event{}, Tables: []Table{}, lab: l}
	l.run, l.cancel = r, cancel
	go l.execute(ctx, cancel, a, r)
	return r.copy(), nil
}

// Stop cancels the running action; it still heals before it releases the lock.
func (l *Lab) Stop(by string, anyone bool) bool {
	l.mu.Lock()
	defer l.mu.Unlock()
	if l.run == nil || l.run.State != "running" {
		return false
	}
	// Someone else's run can be stopped only once it has clearly overrun.
	if !anyone && l.run.By != by && time.Since(l.run.Started) < time.Duration(l.run.ETASec)*2*time.Second {
		return false
	}
	l.cancel()
	return true
}

func (l *Lab) execute(ctx context.Context, cancel context.CancelFunc, a action, r *Run) {
	defer cancel()
	l.Watch()
	// The last run may have held 100 MB of waiting lookups, and Redis needs that memory now.
	debug.FreeOSMemory()
	// Start from a fresh slot map, so the last run's topology is not measured in this one.
	if a.eta > 20*time.Second {
		// A proof measures one change to a whole cluster; with a node missing, a new shard never joins.
		l.mu.Lock()
		risky := !l.risky.IsZero()
		l.mu.Unlock()
		if ok, _ := l.Cluster.Healthy(ctx); !ok || risky {
			r.Log("", "repair the cluster first: the proof starts from a healthy one")
			if err := l.restore(ctx, r); err != nil {
				log.Printf("lab: repair before %s: %v", r.Kind, err)
			}
		}
		l.API.Redis().ReloadState(ctx)
		wait(ctx, 2*time.Second)
	}
	err := a.f(l, ctx, r)
	// Whatever happened, the next person gets a healthy cluster.
	if r.Kind != "risky" {
		hctx, hcancel := context.WithTimeout(l.ctx, 60*time.Second)
		defer hcancel()
		if herr := l.restore(hctx, r); herr != nil {
			r.Log("bad", "restore failed: %v. Rebuilding the cluster.", herr)
			rctx, rc := context.WithTimeout(l.ctx, 60*time.Second)
			defer rc()
			if e := l.Cluster.Form(rctx); e != nil {
				log.Printf("lab: rebuild failed: %v", e)
				r.Log("bad", "rebuild failed: %v", e)
			} else {
				l.Seed(rctx)
			}
		}
		if ok, why := l.Cluster.Healthy(l.ctx); ok {
			r.Log("good", "checked healthy: 3 primaries, 1 linked replica each, 16384 slots, policy %s", Policy)
		} else {
			r.Log("bad", "not healthy: %s", strings.Join(why, "; "))
		}
	}
	l.mu.Lock()
	defer l.mu.Unlock()
	runMu.Lock()
	switch {
	case errors.Is(ctx.Err(), context.Canceled) && l.ctx.Err() == nil && err != nil:
		r.State = "stopped"
	case err != nil:
		r.State = "failed"
		r.Events = append(r.Events, Event{MS: time.Since(r.Started).Milliseconds(), Kind: "bad", Text: err.Error()})
		log.Printf("lab: %s: %v", r.Kind, err)
	default:
		r.State = "done"
		if r.Kind == "fix" {
			l.fixedAt.Store(time.Now().UnixNano())
		}
	}
	r.Ended = time.Now()
	runMu.Unlock()
	from := r.Started.Add(-3 * time.Second).UnixMilli()
	i := len(l.points)
	for i > 0 && l.points[i-1].T >= from {
		i--
	}
	done := r.copy()
	done.Points = append([]Point{}, l.points[i:]...)
	l.past[r.Kind] = done
}

// restore returns the lab to its baseline: the cluster whole, default client
// settings, no big customer unless it was fixed on purpose.
func (l *Lab) restore(ctx context.Context, r *Run) error {
	l.API.Coalesce.Store(false)
	l.API.Limit.Store(false)
	if l.API.Settings().Name != Plain.Name {
		if err := l.API.Use(Plain); err != nil {
			return err
		}
	}
	if err := l.Cluster.Heal(ctx, func(s string) { r.Log("", "%s", s) }); err != nil {
		return err
	}
	// A client that still points at the returned spare would get CLUSTERDOWN.
	l.API.Redis().ReloadState(ctx)
	// The lab's own FLUSHALL and migrations would otherwise show as slow commands
	// in the next review.
	defer func() {
		for _, p := range l.Cluster.All() {
			l.Cluster.Admin(p).Do(ctx, "slowlog", "reset")
			// Hand back what the big customer used, before the next proof starts more servers.
			l.Cluster.Admin(p).Do(ctx, "memory", "purge")
		}
		r.Log("", "cleared the slow log of the lab's own commands")
	}()
	if r.Kind == "fix" {
		return nil
	}
	l.mu.Lock()
	l.risky = time.Time{}
	l.mu.Unlock()
	return l.dropBigCustomer(ctx)
}

func bigFP(i int) string { return fmt.Sprintf("acme%012x", i) }

func (l *Lab) eachBig(ctx context.Context, f func(p redis.Pipeliner, i int)) error {
	rdb := l.API.Redis()
	for off := 0; off < BigRecords; off += 100 {
		p := rdb.Pipeline()
		for i := off; i < off+100 && i < BigRecords; i++ {
			f(p, i)
		}
		if _, err := p.Exec(ctx); err != nil && !errors.Is(err, redis.Nil) {
			return err
		}
	}
	return ctx.Err()
}

func (l *Lab) onboardBigCustomer(ctx context.Context) error {
	l.API.Layout.Store(TagPerCustomer)
	profile := strings.Repeat("p", profileSize)
	err := l.eachBig(ctx, func(p redis.Pipeliner, i int) {
		fp := bigFP(i)
		l.Store.Put(fp, "v_"+fp)
		p.HSet(ctx, idKey(BigCustomer, fp, TagPerCustomer), "visitor", "v_"+fp, "profile", profile)
	})
	l.Load.BigPct.Store(55)
	return err
}

// splitBigCustomer copies every record to its bucket and removes the old key.
// A lookup that lands between the two is answered from the store of record.
func (l *Lab) splitBigCustomer(ctx context.Context) error {
	l.API.Layout.Store(TagBucketed)
	profile := strings.Repeat("p", profileSize)
	return l.eachBig(ctx, func(p redis.Pipeliner, i int) {
		fp := bigFP(i)
		p.HSet(ctx, idKey(BigCustomer, fp, TagBucketed), "visitor", "v_"+fp, "profile", profile)
		p.Unlink(ctx, idKey(BigCustomer, fp, TagPerCustomer), "vh:{cust:acme}:"+fp, "vel:{cust:acme}:"+fp)
	})
}

func (l *Lab) dropBigCustomer(ctx context.Context) error {
	l.Load.BigPct.Store(0)
	l.API.Layout.Store(TagBucketed)
	for _, m := range Masters(l.Cluster.Members(ctx)) {
		c := l.Cluster.Admin(m.Port)
		it := c.Scan(ctx, 0, "*cust:acme*", 1000).Iterator()
		var batch []string
		// UNLINK takes one slot at a time in cluster mode, so pipeline single keys.
		flush := func() error {
			if len(batch) == 0 {
				return nil
			}
			p := c.Pipeline()
			for _, k := range batch {
				p.Unlink(ctx, k)
			}
			batch = batch[:0]
			_, err := p.Exec(ctx)
			return err
		}
		for it.Next(ctx) {
			if batch = append(batch, it.Val()); len(batch) >= 500 {
				if err := flush(); err != nil {
					return err
				}
			}
		}
		if err := errors.Join(it.Err(), flush()); err != nil {
			return err
		}
	}
	return nil
}

func (l *Lab) makeRisky(ctx context.Context, r *Run) error {
	l.mu.Lock()
	l.risky = time.Now()
	l.mu.Unlock()
	if err := l.Cluster.SetPolicy(ctx, "allkeys-lru"); err != nil {
		return err
	}
	r.Log("", "CONFIG SET maxmemory-policy allkeys-lru on every node")
	r.Log("", "onboarding a big customer: %d identity records of about 1 KiB, all under one hash tag {cust:acme}", BigRecords)
	if err := l.onboardBigCustomer(ctx); err != nil {
		return err
	}
	r.Log("", "55%% of lookups now belong to that customer")
	ms := l.Cluster.Members(ctx)
	masters := Masters(ms)
	if len(masters) == 3 {
		if reps := ReplicasOf(ms, masters[0].ID); len(reps) > 0 {
			l.Cluster.Kill(reps[0].Port)
			r.Log("", "SIGKILL replica %d of primary %d, and nobody restarts it", reps[0].Port, masters[0].Port)
		}
	}
	r.Summary = []string{"Now run the review again. It only reads; it was not told what changed."}
	return nil
}

func (l *Lab) fixIt(ctx context.Context, r *Run) error {
	l.mu.Lock()
	was := !l.risky.IsZero()
	l.mu.Unlock()
	if !was {
		return errors.New("nothing to fix: press Make it risky first")
	}
	r.Log("", "set maxmemory-policy back to %s, so only keys with a TTL can be evicted", Policy)
	if err := l.Cluster.SetPolicy(ctx, Policy); err != nil {
		return err
	}
	r.Log("", "split the big customer over %d hash tags {cust:acme:NN} while serving", Buckets)
	if err := l.splitBigCustomer(ctx); err != nil {
		return err
	}
	r.Log("", "restart the missing replica")
	l.mu.Lock()
	l.risky = time.Time{}
	l.mu.Unlock()
	r.Summary = []string{"Run the review again. The big customer stays; its key design changed."}
	return nil
}

// freeze stops one primary with SIGSTOP, so it holds its connections and says
// nothing, runs the review against that cluster and lets the node go again.
func (l *Lab) freeze(ctx context.Context, r *Run) error {
	masters := Masters(l.Cluster.Members(ctx))
	if len(masters) != 3 {
		return errors.New("expected 3 primaries")
	}
	victim := masters[1]
	if victim.Port == l.Cluster.Base()[0] {
		victim = masters[2]
	}
	if l.OnFrozen == nil {
		return errors.New("no reviewer is attached")
	}
	l.Load.limit.Store(frozenInFlight)
	defer l.Load.limit.Store(maxInFlight)
	if err := l.Cluster.Signal(victim.Port, syscall.SIGSTOP); err != nil {
		return err
	}
	defer l.Cluster.Signal(victim.Port, syscall.SIGCONT)
	r.Log("act", "SIGSTOP primary %d: the process is alive and answers nothing", victim.Port)
	verdict, err := l.OnFrozen(ctx, r)
	if err != nil {
		return err
	}
	r.Log("good", "the review said: %s", verdict)
	r.Log("", "SIGCONT primary %d", victim.Port)
	r.Summary = []string{"A frozen primary did not read as Ready: " + verdict}
	return nil
}

func (l *Lab) reset(ctx context.Context, r *Run) error {
	r.Log("", "return to the baseline cluster")
	return nil
}
