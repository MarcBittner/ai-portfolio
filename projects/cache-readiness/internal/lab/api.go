package lab

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"hash/fnv"
	"net/http"
	"strconv"
	"sync"
	"sync/atomic"
	"time"

	"github.com/redis/go-redis/extra/redisotel/v9"
	"github.com/redis/go-redis/v9"
	"go.opentelemetry.io/otel/attribute"
	"go.opentelemetry.io/otel/trace"
	"golang.org/x/sync/singleflight"
)

const (
	BigCustomer  = "acme"
	Buckets      = 32
	historyTTL   = 24 * time.Hour
	velocityTTL  = 10 * time.Minute
	storeLatency = 20 * time.Millisecond
	storeSlots   = 8
	storeTimeout = time.Second
)

// Key layouts for the big customer's records.
const (
	TagPerDevice = iota // {fp}
	TagPerCustomer
	TagBucketed
)

func Tag(customer, fp string, layout int32) string {
	if customer != BigCustomer {
		return fp
	}
	switch layout {
	case TagPerCustomer:
		return "cust:" + customer
	case TagBucketed:
		h := fnv.New32a()
		h.Write([]byte(fp))
		return fmt.Sprintf("cust:%s:%02d", customer, h.Sum32()%Buckets)
	}
	return fp
}

func idKey(customer, fp string, layout int32) string {
	t := Tag(customer, fp, layout)
	if t == fp {
		return "id:{" + fp + "}"
	}
	return "id:{" + t + "}:" + fp
}

var ErrShed = errors.New("store busy, request shed")

// Store stands in for the database of record: in memory, a fixed latency and a
// fixed number of concurrent queries, so it can be flooded.
type Store struct {
	mu      sync.RWMutex
	known   map[string]string
	slots   chan struct{}
	waiting atomic.Int64
	Queries atomic.Int64
}

func NewStore() *Store {
	return &Store{known: map[string]string{}, slots: make(chan struct{}, storeSlots)}
}

func (s *Store) Delete(fp string) {
	s.mu.Lock()
	delete(s.known, fp)
	s.mu.Unlock()
}

func (s *Store) Put(fp, visitor string) {
	s.mu.Lock()
	// The load generator invents devices for as long as it runs.
	if len(s.known) < 300_000 {
		s.known[fp] = visitor
	}
	s.mu.Unlock()
}

func (s *Store) Waiting() int64 { return s.waiting.Load() }

func (s *Store) Find(ctx context.Context, fp string) (string, bool, error) {
	ctx, cancel := context.WithTimeout(ctx, storeTimeout)
	defer cancel()
	s.waiting.Add(1)
	defer s.waiting.Add(-1)
	select {
	case s.slots <- struct{}{}:
	case <-ctx.Done():
		return "", false, fmt.Errorf("store of record: %w", ctx.Err())
	}
	defer func() { <-s.slots }()
	s.Queries.Add(1)
	time.Sleep(storeLatency)
	s.mu.RLock()
	defer s.mu.RUnlock()
	v, ok := s.known[fp]
	return v, ok, nil
}

// ClientSettings is the part of go-redis configuration the failover proof compares.
type ClientSettings struct {
	Name          string        `json:"name"`
	Dial          time.Duration `json:"dial_timeout"`
	Read          time.Duration `json:"read_timeout"`
	Retries       int           `json:"max_redirects"`
	Budget        time.Duration `json:"request_budget"`
	Refresh       time.Duration `json:"topology_refresh"`
	StoreFallback bool          `json:"store_fallback"`
}

var Plain = ClientSettings{Name: "go-redis defaults", Dial: 5 * time.Second, Read: 3 * time.Second, Retries: 3}

var Tuned = ClientSettings{Name: "tuned", Dial: 200 * time.Millisecond, Read: 150 * time.Millisecond, Retries: 3,
	Budget: 250 * time.Millisecond, Refresh: 500 * time.Millisecond, StoreFallback: true}

type client struct {
	rdb  *redis.ClusterClient
	cfg  ClientSettings
	stop context.CancelFunc
}

// API is the device lookup service: have we seen this device before?
type API struct {
	cluster *Cluster
	Store   *Store
	cur     atomic.Pointer[client]
	Layout  atomic.Int32
	// Coalesce joins concurrent store lookups for one device; Limit sheds load
	// once the store has a full queue.
	Coalesce atomic.Bool
	Limit    atomic.Bool
	flight   singleflight.Group
	tracer   trace.Tracer
	provider trace.TracerProvider
	metrics  *apiMetrics
	redisMu  sync.Mutex
	redisMS  []float64
}

// redisTook keeps the time one lookup spent in Redis calls, which its trace shows as spans.
func (a *API) redisTook(d time.Duration) {
	a.redisMu.Lock()
	a.redisMS = append(a.redisMS, float64(d.Microseconds())/1000)
	a.redisMu.Unlock()
}

func (a *API) drainRedis() []float64 {
	a.redisMu.Lock()
	defer a.redisMu.Unlock()
	v := a.redisMS
	a.redisMS = nil
	return v
}

func (a *API) Use(cfg ClientSettings) error {
	var addrs []string
	for _, p := range a.cluster.Base() {
		addrs = append(addrs, Addr(p))
	}
	o := &redis.ClusterOptions{Addrs: addrs, Username: "app", Password: a.cluster.appPass, DialTimeout: cfg.Dial,
		ReadTimeout: cfg.Read, WriteTimeout: cfg.Read, MaxRedirects: cfg.Retries, DisableIdentity: true,
		ContextTimeoutEnabled: cfg.Budget > 0, PoolSize: 64,
		// Records are about 1 KiB; the default buffers are sized for far larger answers.
		ReadBufferSize: 4096, WriteBufferSize: 4096, ConnMaxIdleTime: 30 * time.Second}
	rdb := redis.NewClusterClient(o)
	if err := redisotel.InstrumentTracing(rdb, redisotel.WithDBStatement(false), redisotel.WithTracerProvider(a.provider)); err != nil {
		return err
	}
	ctx, cancel := context.WithCancel(context.Background())
	if cfg.Refresh > 0 {
		go func() {
			for wait(ctx, cfg.Refresh) == nil {
				rdb.ReloadState(ctx)
			}
		}()
	}
	old := a.cur.Swap(&client{rdb: rdb, cfg: cfg, stop: cancel})
	if old != nil {
		old.stop()
		time.AfterFunc(5*time.Second, func() { old.rdb.Close() })
	}
	return nil
}

func (a *API) Settings() ClientSettings { return a.cur.Load().cfg }
func (a *API) Redis() *redis.ClusterClient {
	return a.cur.Load().rdb
}

type Answer struct {
	Visitor string `json:"visitor_id"`
	Seen    bool   `json:"seen_before"`
	Recent  int64  `json:"lookups_last_minute"`
	From    string `json:"answered_from"`
}

func (a *API) fromStore(ctx context.Context, fp string) (string, bool, error) {
	ctx, span := a.tracer.Start(ctx, "store_of_record.find")
	defer span.End()
	if a.Limit.Load() && a.Store.Waiting() >= 2*storeSlots {
		span.SetAttributes(attribute.Bool("shed", true))
		return "", false, ErrShed
	}
	if !a.Coalesce.Load() {
		return a.Store.Find(ctx, fp)
	}
	type res struct {
		v  string
		ok bool
	}
	r, err, shared := a.flight.Do(fp, func() (any, error) {
		v, ok, err := a.Store.Find(context.WithoutCancel(ctx), fp)
		return res{v, ok}, err
	})
	span.SetAttributes(attribute.Bool("coalesced", shared))
	if err != nil {
		return "", false, err
	}
	return r.(res).v, r.(res).ok, nil
}

// Lookup is the request path. Identity, history and counter share a hash tag, so
// they live in one slot and one pipeline.
func (a *API) Lookup(ctx context.Context, fp, customer string) (Answer, error) {
	c := a.cur.Load()
	if c.cfg.Budget > 0 {
		var cancel context.CancelFunc
		// The budget covers Redis; a store fallback gets its own.
		cctx, cancel := context.WithTimeout(ctx, c.cfg.Budget)
		defer cancel()
		ans, err := a.lookup(cctx, ctx, c, fp, customer)
		return ans, err
	}
	return a.lookup(ctx, ctx, c, fp, customer)
}

func (a *API) lookup(rctx, outer context.Context, c *client, fp, customer string) (Answer, error) {
	layout := a.Layout.Load()
	tag := Tag(customer, fp, layout)
	key := idKey(customer, fp, layout)
	suffix := "{" + tag + "}"
	if tag != fp {
		suffix += ":" + fp
	}
	start := time.Now()
	rec, err := c.rdb.HGetAll(rctx, key).Result()
	inRedis := time.Since(start)
	defer func() { a.redisTook(inRedis) }()
	if err != nil {
		if !c.cfg.StoreFallback {
			return Answer{}, err
		}
		v, ok, serr := a.fromStore(outer, fp)
		if serr != nil {
			return Answer{}, serr
		}
		return Answer{Visitor: v, Seen: ok, From: "store (cache unavailable)"}, nil
	}
	ans := Answer{Visitor: rec["visitor"], Seen: true, From: "cache"}
	now := strconv.FormatInt(time.Now().Unix(), 10)
	if ans.Visitor == "" {
		v, ok, serr := a.fromStore(outer, fp)
		if serr != nil {
			return Answer{}, serr
		}
		ans = Answer{Visitor: v, Seen: ok, From: "store"}
		if !ok {
			ans.Visitor = "v_" + fp
			a.Store.Put(fp, ans.Visitor)
		}
	}
	p := c.rdb.Pipeline()
	p.HSet(rctx, key, "visitor", ans.Visitor, "last", now)
	p.LPush(rctx, "vh:"+suffix, now)
	p.LTrim(rctx, "vh:"+suffix, 0, 9)
	p.Expire(rctx, "vh:"+suffix, historyTTL)
	n := p.Incr(rctx, "vel:"+suffix)
	p.Expire(rctx, "vel:"+suffix, velocityTTL)
	start = time.Now()
	_, err = p.Exec(rctx)
	inRedis += time.Since(start)
	if err != nil && !c.cfg.StoreFallback {
		return ans, err
	}
	ans.Recent = n.Val()
	return ans, nil
}

func (a *API) handle(w http.ResponseWriter, r *http.Request) {
	start := time.Now()
	ctx, span := a.tracer.Start(r.Context(), "POST /v1/lookup")
	ans, err := a.Lookup(ctx, r.URL.Query().Get("fp"), r.URL.Query().Get("customer"))
	code := http.StatusOK
	if err != nil {
		code = http.StatusServiceUnavailable
		if errors.Is(err, ErrShed) {
			code = http.StatusTooManyRequests
		}
		span.RecordError(err)
	}
	span.SetAttributes(attribute.Int("http.response.status_code", code), attribute.String("answered_from", ans.From))
	span.End()
	a.metrics.observe(code, ans.From, time.Since(start))
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	if err != nil {
		json.NewEncoder(w).Encode(map[string]string{"error": "lookup failed"})
		return
	}
	json.NewEncoder(w).Encode(ans)
}
