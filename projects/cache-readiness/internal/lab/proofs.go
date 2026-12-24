package lab

import (
	"context"
	"errors"
	"fmt"
	"math/rand/v2"
	"sort"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"github.com/redis/go-redis/v9"

	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/snapshot"
)

func ms(d time.Duration) string {
	if d < 0 {
		return "not seen"
	}
	if d >= 10*time.Second {
		return fmt.Sprintf("%.1f s", d.Seconds())
	}
	return fmt.Sprintf("%d ms", d.Milliseconds())
}

func f1(v float64) string { return strconv.FormatFloat(v, 'f', 1, 64) }
func itoa(v int) string   { return strconv.Itoa(v) }

// ---- proof 1: a primary dies ----

type ackWriter struct {
	acked  []string
	unsure int
	stop   chan struct{}
	done   sync.WaitGroup
	mu     sync.Mutex
}

// keyOn returns a hash tag whose slot the primary owns.
func keyOn(m Member, prefix string) string {
	for i := 0; ; i++ {
		tag := prefix + itoa(i)
		s := slotOf(tag)
		for _, r := range m.Slots {
			if s >= r[0] && s <= r[1] {
				return tag
			}
		}
	}
}

func ackKey(tag string, run int64, i int) string {
	return fmt.Sprintf("ack:{%s}:%d:%d", tag, run, i)
}

// writer sends numbered keys straight to one primary, about 1000 a second, and
// remembers which ones were acknowledged.
func (l *Lab) writer(ctx context.Context, m Member, tag string, useWait bool) *ackWriter {
	w := &ackWriter{stop: make(chan struct{})}
	// A name per round: keys left by an earlier one would hide the loss of these.
	run := time.Now().UnixNano()
	w.done.Add(1)
	go func() {
		defer w.done.Done()
		c := redis.NewClient(&redis.Options{Addr: Addr(m.Port), Password: l.Cluster.AdminPass, MaxRetries: -1,
			DisableIdentity: true, DialTimeout: 200 * time.Millisecond, ReadTimeout: 500 * time.Millisecond, PoolSize: 1})
		defer c.Close()
		conn := c.Conn()
		defer conn.Close()
		tick := time.NewTicker(time.Millisecond)
		defer tick.Stop()
		for i := 0; ; i++ {
			select {
			case <-w.stop:
				return
			case <-ctx.Done():
				return
			case <-tick.C:
			}
			key := ackKey(tag, run, i)
			if err := conn.Set(ctx, key, 1, velocityTTL).Err(); err != nil {
				return
			}
			if useWait {
				n, err := conn.Do(ctx, "wait", 1, 100).Int()
				if err != nil || n < 1 {
					w.unsure++
					continue
				}
			}
			w.mu.Lock()
			w.acked = append(w.acked, key)
			w.mu.Unlock()
		}
	}()
	return w
}

// missing counts acknowledged keys the cluster no longer has.
func (l *Lab) missing(ctx context.Context, keys []string) (int, error) {
	rdb := l.API.Redis()
	lost := 0
	for off := 0; off < len(keys); off += 500 {
		p := rdb.Pipeline()
		var cmds []*redis.IntCmd
		for _, k := range keys[off:min(off+500, len(keys))] {
			cmds = append(cmds, p.Exists(ctx, k))
		}
		var err error
		for try := 0; try < 5; try++ {
			if _, err = p.Exec(ctx); err == nil {
				break
			}
			rdb.ReloadState(ctx)
			if werr := wait(ctx, 300*time.Millisecond); werr != nil {
				return 0, werr
			}
			p = rdb.Pipeline()
			cmds = cmds[:0]
			for _, k := range keys[off:min(off+500, len(keys))] {
				cmds = append(cmds, p.Exists(ctx, k))
			}
		}
		if err != nil {
			return 0, err
		}
		for _, c := range cmds {
			if c.Val() == 0 {
				lost++
			}
		}
	}
	return lost, nil
}

const blip = 250 * time.Millisecond

type failover struct {
	suspect, failed, elected, steady, lastErr time.Duration
	stats                                     Stats
	acked, lost, unsure                       int
	cut                                       time.Duration
}

func (l *Lab) failoverRound(ctx context.Context, r *Run, label string, cfg ClientSettings, useWait, planned bool) (failover, error) {
	res := failover{suspect: -1, failed: -1, elected: -1, steady: -1}
	if err := l.API.Use(cfg); err != nil {
		return res, err
	}
	if err := wait(ctx, 2500*time.Millisecond); err != nil {
		return res, err
	}
	members := l.Cluster.Members(ctx)
	masters := Masters(members)
	if len(masters) != 3 {
		return res, errors.New("expected 3 primaries")
	}
	victim := masters[1]
	reps := ReplicasOf(members, victim.ID)
	if len(reps) != 1 {
		return res, fmt.Errorf("primary %d has %d replicas", victim.Port, len(reps))
	}
	rep := reps[0]
	observer := masters[0].Port
	w := l.writer(ctx, victim, keyOn(victim, "w"), useWait)
	if err := wait(ctx, 1200*time.Millisecond); err != nil {
		return res, err
	}
	collect := l.Load.Listen()
	var cutAt time.Time
	if !planned {
		lastHeard, err := l.freshReply(ctx, masters, victim.ID)
		if err != nil {
			return res, err
		}
		r.Log("", "node %d has no ping outstanding and heard from %d %s ago", observer, victim.Port, ms(lastHeard))
		// Refuse the replica's login and drop its link, so it cannot resync before the
		// kill. The restarted node reads its users from the file again.
		cutAt = time.Now()
		admin := l.Cluster.Admin(victim.Port)
		if err := admin.Do(ctx, "acl", "setuser", "repl", "off").Err(); err != nil {
			return res, err
		}
		if err := admin.Do(ctx, "client", "kill", "type", "replica").Err(); err != nil {
			return res, err
		}
		r.Log("", "%s: break the replication link of primary %d for %d ms (stands in for a network fault between zones)", label, victim.Port, blip.Milliseconds())
		if err := wait(ctx, blip); err != nil {
			return res, err
		}
	}
	t0 := time.Now()
	if !planned {
		res.cut = t0.Sub(cutAt)
	}
	if planned {
		if err := l.Cluster.Admin(rep.Port).Do(ctx, "cluster", "failover").Err(); err != nil {
			return res, err
		}
		r.Log("act", "%s: CLUSTER FAILOVER on replica %d", label, rep.Port)
	} else {
		l.Cluster.Kill(victim.Port)
		r.Log("act", "%s: SIGKILL primary %d", label, victim.Port)
	}
	for time.Since(t0) < 12*time.Second && res.elected < 0 {
		view := l.Cluster.Members(ctx, victim.Port, rep.Port)
		if planned {
			view = l.Cluster.Members(ctx)
		}
		if v := byPort(view, victim.Port); v != nil && !planned {
			if (v.Suspect || v.Fail) && res.suspect < 0 {
				res.suspect = time.Since(t0)
				r.Log("", "node %d suspects it (PFAIL) after %s", observer, ms(res.suspect))
			}
			if v.Fail && res.failed < 0 {
				res.failed = time.Since(t0)
				r.Log("", "the majority agrees it has failed (FAIL) after %s", ms(res.failed))
			}
		}
		if n := byPort(view, rep.Port); n != nil && n.Primary && n.SlotCount() > 0 {
			res.elected = time.Since(t0)
			r.Log("good", "replica %d is elected primary after %s", rep.Port, ms(res.elected))
		}
		if err := wait(ctx, 15*time.Millisecond); err != nil {
			return res, err
		}
	}
	if res.elected < 0 {
		return res, errors.New("no replica was elected within 12 s")
	}
	if err := wait(ctx, 6*time.Second); err != nil {
		return res, err
	}
	close(w.stop)
	w.done.Wait()
	stamps := collect()
	var after []Stamped
	for _, s := range stamps {
		if s.Intended.After(t0) {
			after = append(after, s)
		}
	}
	res.stats = Summarise(after)
	// Steady: the first 1.5 s with no error and a p99 under 50 ms.
	const window = 1500 * time.Millisecond
	for from := time.Duration(0); from < time.Since(t0)-window; from += 100 * time.Millisecond {
		var win []Stamped
		for _, s := range after {
			if d := s.Intended.Sub(t0); d >= from && d < from+window {
				win = append(win, s)
			}
		}
		if st := Summarise(win); st.Requests > 0 && st.Errors == 0 && st.P99 < 50 {
			res.steady = from
			break
		}
	}
	for _, s := range after {
		if !s.OK {
			res.lastErr = max(res.lastErr, s.Intended.Sub(t0))
		}
	}
	res.acked, res.unsure = len(w.acked), w.unsure
	lost, err := l.missing(ctx, w.acked)
	if err != nil {
		return res, fmt.Errorf("count lost writes: %w", err)
	}
	res.lost = lost
	r.Log("", "%d caller errors; %d acknowledged writes, %d of them gone", res.stats.Errors, res.acked, lost)
	if !planned {
		r.Log("", "restart node %d; it rejoins as a replica and copies the data", victim.Port)
	}
	if err := l.Cluster.Heal(ctx, func(s string) { r.Log("", "%s", s) }); err != nil {
		return res, err
	}
	return res, nil
}

// freshReply waits until every other primary has nothing outstanding to the
// victim and has just heard from it, so a stall before the kill cannot be
// counted as detection after it.
func (l *Lab) freshReply(ctx context.Context, masters []Member, victim string) (time.Duration, error) {
	deadline := time.Now().Add(5 * time.Second)
	for {
		oldest, ready := time.Duration(0), true
		for _, m := range masters {
			if m.ID == victim {
				continue
			}
			out, err := l.Cluster.Admin(m.Port).ClusterNodes(ctx).Result()
			if err != nil {
				return 0, err
			}
			sent, pong, ok := pingState(out, victim)
			age := time.Since(time.UnixMilli(pong))
			if !ok || sent != 0 || age > freshWithin {
				ready = false
			}
			oldest = max(oldest, age)
		}
		if ready {
			return max(0, oldest), nil
		}
		if time.Now().After(deadline) {
			return 0, errors.New("the primary about to be killed was not answering its peers, so no round was run")
		}
		if err := wait(ctx, 5*time.Millisecond); err != nil {
			return 0, err
		}
	}
}

const freshWithin = 500 * time.Millisecond

// pingState reads ping-sent and pong-recv of one node from CLUSTER NODES.
func pingState(out, id string) (sent, pong int64, ok bool) {
	for _, line := range strings.Split(out, "\n") {
		f := strings.Fields(line)
		if len(f) >= 6 && f[0] == id {
			sent, _ = strconv.ParseInt(f[4], 10, 64)
			pong, _ = strconv.ParseInt(f[5], 10, 64)
			return sent, pong, true
		}
	}
	return 0, 0, false
}

// valid says whether a kill round measured detection: Redis suspects a node only
// after cluster-node-timeout without an answer.
func (f failover) valid() bool { return f.suspect < 0 || f.suspect >= NodeTimeout }

// waitPrice times SET alone and SET followed by WAIT 1 on one healthy primary.
func (l *Lab) waitPrice(ctx context.Context, r *Run) error {
	masters := Masters(l.Cluster.Members(ctx))
	if len(masters) != 3 {
		return errors.New("expected 3 primaries")
	}
	conn := l.Cluster.Admin(masters[0].Port).Conn()
	defer conn.Close()
	tag := keyOn(masters[0], "p")
	for _, useWait := range []bool{false, true} {
		var ds []float64
		for i := 0; i < 600; i++ {
			t := time.Now()
			if err := conn.Set(ctx, "ack:{"+tag+"}:price", i, time.Minute).Err(); err != nil {
				return err
			}
			if useWait {
				if err := conn.Do(ctx, "wait", 1, 100).Err(); err != nil {
					return err
				}
			}
			ds = append(ds, float64(time.Since(t).Microseconds())/1000)
		}
		sort.Float64s(ds)
		name := "SET"
		if useWait {
			name = "SET then WAIT 1"
		}
		r.Row("What WAIT costs (600 writes each, same host, no network distance)", []string{"write", "p50 ms", "p99 ms"},
			name, fmt.Sprintf("%.3f", Percentile(ds, 0.5)), fmt.Sprintf("%.3f", Percentile(ds, 0.99)))
	}
	return nil
}

func (l *Lab) proofFailover(ctx context.Context, r *Run) error {
	r.Log("", "load at %d lookups a second; cluster-node-timeout %s", l.FullRate.Load(), ms(NodeTimeout))
	if err := l.waitPrice(ctx, r); err != nil {
		return err
	}
	rounds := []struct {
		label            string
		cfg              ClientSettings
		useWait, planned bool
	}{
		{"A  primary dies, default client", Plain, false, false},
		{"B  primary dies, tuned client, WAIT 1", Tuned, true, false},
		{"C  planned failover, default client", Plain, false, true},
	}
	var got []failover
	title := "Measured in this run"
	cols := []string{"round", "PFAIL", "FAIL", "new primary", "caller errors", "last error at", "errors went on after election", "p99 ms after", "worst ms", "steady after", "writes acknowledged", "of them lost", "not confirmed"}
	for _, x := range rounds {
		var res failover
		for try := 1; ; try++ {
			var err error
			if res, err = l.failoverRound(ctx, r, x.label, x.cfg, x.useWait, x.planned); err != nil {
				return err
			}
			if x.planned || res.valid() {
				break
			}
			r.Log("bad", "round not valid: suspected after %s, before the %s node timeout, so something stalled before the kill. Running it again.", ms(res.suspect), ms(NodeTimeout))
			if try == 3 {
				return errors.New("three rounds in a row were not valid on this host; try again in a minute")
			}
		}
		got = append(got, res)
		last := "none"
		if res.stats.Errors+res.stats.Shed > 0 {
			last = ms(res.lastErr)
		}
		s, f := ms(res.suspect), ms(res.failed)
		if x.planned {
			s, f = "n/a", "n/a"
		}
		tail := "none"
		if res.stats.Errors > 0 && res.lastErr > res.elected {
			tail = ms(res.lastErr - res.elected)
		}
		unsure := "n/a"
		if x.useWait {
			unsure = itoa(res.unsure)
		}
		r.Row(title, cols, x.label, s, f, ms(res.elected), itoa(res.stats.Errors), last, tail, f1(res.stats.P99), f1(res.stats.Max), ms(res.steady), itoa(res.acked), itoa(res.lost), unsure)
	}
	a, b, c := got[0], got[1], got[2]
	r.Say("A kill took %s to elect a new primary; a planned failover took %s.", ms(a.elected), ms(c.elected))
	r.Say("Callers saw %d errors with the default client and %d with the tuned one, which answers from the store of record while the shard has no primary.", a.stats.Errors, b.stats.Errors)
	if a.lastErr > a.elected+time.Second {
		r.Say("With the default client, errors went on for %s after the cluster had a new primary: that part is the client learning the new layout, and it is yours to tune.", ms(a.lastErr-a.elected))
	}
	r.Say("Without WAIT, %d writes that Redis had acknowledged were gone. The lab cut replication for %s before the kill, so this count follows from that setting.", a.lost, ms(a.cut))
	r.Say("With WAIT 1, %d confirmed writes were lost and %d writes were reported as not confirmed, so the caller knew. With one replica per shard, a write it confirmed cannot be lost in this drill.", b.lost, b.unsure)
	if b.stats.P99 > 500 {
		r.Say("The fallback was not free: it put one shard's traffic on a store sized at %d a second, and the slowest answers in the tuned round took %.0f ms. A fallback needs capacity or a limit (proof 5).", storeSlots*int(time.Second/storeLatency), b.stats.Max)
	}
	r.Say("WAIT narrows the window. It does not make Redis strongly consistent: a replica can confirm and still not be the one promoted, or the data can be lost in a second failure.")
	return nil
}

// ---- proof 2: one customer, one hot shard ----

func (l *Lab) opsShare(ctx context.Context, r *Run, phase string, d time.Duration) error {
	read := func() (map[int]float64, []Member, error) {
		ms := Masters(l.Cluster.Members(ctx))
		out := map[int]float64{}
		for _, m := range ms {
			s, err := l.Cluster.Admin(m.Port).Info(ctx, "stats").Result()
			if err != nil {
				return nil, nil, err
			}
			out[m.Port], _ = strconv.ParseFloat(infoFields(s)["total_commands_processed"], 64)
		}
		return out, ms, nil
	}
	before, _, err := read()
	if err != nil {
		return err
	}
	collect := l.Load.Listen()
	if err := wait(ctx, d); err != nil {
		return err
	}
	st := Summarise(collect())
	after, masters, err := read()
	if err != nil {
		return err
	}
	var total, top float64
	var parts []string
	hot := 0
	for _, m := range masters {
		delta := after[m.Port] - before[m.Port]
		total += delta
		if delta > top {
			top, hot = delta, m.Port
		}
	}
	for _, m := range masters {
		parts = append(parts, fmt.Sprintf("%.0f%%", 100*(after[m.Port]-before[m.Port])/total))
	}
	skew := top / (total / float64(len(masters)))
	slot := slotOf("cust:" + BigCustomer)
	acme := int64(0)
	for _, m := range masters {
		for _, rg := range m.Slots {
			if slot >= rg[0] && slot <= rg[1] {
				acme, _ = l.Cluster.Admin(m.Port).ClusterCountKeysInSlot(ctx, slot).Result()
			}
		}
	}
	r.Row("Commands per shard", []string{"step", "shards", "share by shard", "hottest node (port)", "max / mean", "keys in slot of {cust:acme}", "lookup p99 ms", "errors"},
		phase, itoa(len(masters)), strings.Join(parts, " / "), itoa(hot), fmt.Sprintf("%.2f", skew), strconv.FormatInt(acme, 10), f1(st.P99), itoa(st.Errors))
	r.Log("", "%s: max/mean %.2f", phase, skew)
	return nil
}

// reshard moves count slots from each original primary to the new one.
func (l *Lab) reshard(ctx context.Context, r *Run, perSecond int) (Member, int, error) {
	r.Log("act", "join the spare pair and move 4096 slots to it while serving")
	nm, err := l.Cluster.AddShard(ctx)
	if err != nil {
		return nm, 0, err
	}
	keys := 0
	for _, m := range Masters(l.Cluster.Members(ctx)) {
		var slots []int
		for _, rg := range m.Slots {
			for s := rg[0]; s <= rg[1] && len(slots) < 1365; s++ {
				slots = append(slots, s)
			}
		}
		moved := 0
		err := l.Cluster.Migrate(ctx, slots, m, nm, perSecond, func(done, k int) { moved = k })
		if err != nil {
			return nm, keys, err
		}
		keys += moved
		r.Log("", "%d slots and %d keys moved from %d", len(slots), moved, m.Port)
	}
	return nm, keys, nil
}

func (l *Lab) proofHotKey(ctx context.Context, r *Run) error {
	r.Log("", "one customer onboards with every record under {cust:acme} and takes 55%% of traffic")
	if err := l.onboardBigCustomer(ctx); err != nil {
		return err
	}
	if err := wait(ctx, 2*time.Second); err != nil {
		return err
	}
	if err := l.opsShare(ctx, r, "one tag, 3 shards", 6*time.Second); err != nil {
		return err
	}
	if _, _, err := l.reshard(ctx, r, 1500); err != nil {
		return err
	}
	if err := wait(ctx, 2*time.Second); err != nil {
		return err
	}
	if err := l.opsShare(ctx, r, "one tag, 4 shards", 6*time.Second); err != nil {
		return err
	}
	r.Log("act", "split the customer over %d hash tags {cust:acme:NN}", Buckets)
	if err := l.splitBigCustomer(ctx); err != nil {
		return err
	}
	if err := wait(ctx, 2*time.Second); err != nil {
		return err
	}
	if err := l.opsShare(ctx, r, "32 tags, 4 shards", 6*time.Second); err != nil {
		return err
	}
	r.Say("A hash tag is one slot, and a slot lives on one shard. A fourth shard moved other slots away, so the hot shard stayed hot and the average fell.")
	r.Say("Splitting the key over %d tags spread the same traffic. The price: a read across the whole customer now needs %d round trips or a fan-out.", Buckets, Buckets)
	return nil
}

// ---- proof 4: add a shard under load ----

func (l *Lab) redirects(ctx context.Context) (moved, ask int64) {
	for _, p := range l.Cluster.All() {
		s, err := l.Cluster.Admin(p).Info(ctx, "errorstats").Result()
		if err != nil {
			continue
		}
		f := infoFields(s)
		for k, dst := range map[string]*int64{"errorstat_MOVED": &moved, "errorstat_ASK": &ask} {
			n, _ := strconv.ParseInt(strings.TrimPrefix(f[k], "count="), 10, 64)
			*dst += n
		}
	}
	return
}

// phaseRun is one phase of the scaling proof with every lookup sent in it.
type phaseRun struct {
	name   string
	slots  int
	stamps []Stamped
	// redisP99 is the worst half-second p99 of the time spent in Redis calls.
	redisP99 float64
}

func worstRedisP99(points []Point, from, to time.Time) float64 {
	worst := 0.0
	for _, p := range points {
		if p.T >= from.UnixMilli() && p.T <= to.UnixMilli() {
			worst = max(worst, p.RedisP99)
		}
	}
	return worst
}

// scalingSummary puts the run's own figures into words, so a spike on the chart has a sentence.
func scalingSummary(started time.Time, phases []phaseRun) []string {
	var parts, inRedis []string
	var worst Stats
	var at int
	var during phaseRun
	for _, p := range phases {
		inRedis = append(inRedis, p.name+" "+f1(p.redisP99)+" ms")
		parts = append(parts, p.name+" "+f1(Summarise(p.stamps).P99)+" ms")
		seconds := map[int][]Stamped{}
		for _, s := range p.stamps {
			n := int(s.Intended.Sub(started) / time.Second)
			seconds[n] = append(seconds[n], s)
		}
		for n, s := range seconds {
			if st := Summarise(s); st.P99 > worst.P99 {
				worst, at, during = st, n, p
			}
		}
	}
	out := []string{"Time in Redis calls, worst half-second p99 by phase: " + strings.Join(inRedis, ", ") + ".",
		"p99 of whole lookups by phase, stand-in database included: " + strings.Join(parts, ", ") + ".",
		fmt.Sprintf("The slowest second was %d s into the run, in the phase %q: p99 %s ms, slowest lookup %s ms.", at, during.name, f1(worst.P99), f1(worst.Max))}
	base := Summarise(phases[0].stamps).P99
	if base <= 0 || worst.P99 < 2*base {
		return out
	}
	spike := fmt.Sprintf("That is %.1f times the p99 before the change. ", worst.P99/base)
	if during.slots > 0 {
		return append(out, spike+"Slots were moving then, but this run does not prove that they caused it.")
	}
	return append(out, spike+"In that phase no slots were moving, so the move itself does not explain it. All nodes share one host here, and this run does not show the cause.")
}

func (l *Lab) phase(ctx context.Context, r *Run, name string, f func() (slots, keys int, err error)) (phaseRun, error) {
	m0, a0 := l.redirects(ctx)
	collect := l.Load.Listen()
	start := time.Now()
	slots, keys, err := f()
	if err != nil {
		collect()
		return phaseRun{}, err
	}
	d := time.Since(start)
	stamps := collect()
	st := Summarise(stamps)
	l.mu.Lock()
	// The first half-second bucket still holds lookups from before the phase.
	redisP99 := worstRedisP99(l.points, start.Add(bucketMS*time.Millisecond), start.Add(d))
	l.mu.Unlock()
	m1, a1 := l.redirects(ctx)
	pace := "-"
	if slots > 0 {
		pace = fmt.Sprintf("%.0f", float64(slots)/d.Seconds())
	}
	r.Row("Each phase, measured", []string{"phase", "seconds", "requests", "errors", "Redis p99 ms", "lookup p50 ms", "lookup p99 ms", "worst ms", "MOVED", "ASK", "slots moved", "keys moved", "slots/s"},
		name, f1(d.Seconds()), itoa(st.Requests), itoa(st.Errors), f1(redisP99), f1(st.P50), f1(st.P99), f1(st.Max), strconv.FormatInt(m1-m0, 10), strconv.FormatInt(a1-a0, 10), itoa(slots), itoa(keys), pace)
	return phaseRun{name, slots, stamps, redisP99}, nil
}

func (l *Lab) proofScaling(ctx context.Context, r *Run) error {
	quiet := func() (int, int, error) { return 0, 0, wait(ctx, 5*time.Second) }
	if err := wait(ctx, time.Second); err != nil {
		return err
	}
	var phases []phaseRun
	for _, x := range []struct {
		name string
		f    func() (int, int, error)
	}{
		{"before, 3 shards", quiet},
		{"scale out to 4", func() (int, int, error) {
			_, keys, err := l.reshard(ctx, r, 500)
			return 4095, keys, err
		}},
		{"after, 4 shards", quiet},
		{"scale back in to 3", func() (int, int, error) {
			r.Log("act", "move the slots back and forget the spare pair")
			var keys int
			for _, p := range l.Cluster.Spare()[:1] {
				n, _ := l.Cluster.Admin(p).DBSize(ctx).Result()
				keys = int(n)
			}
			return 4095, keys, l.Cluster.removeSpare(ctx)
		}},
	} {
		p, err := l.phase(ctx, r, x.name, x.f)
		if err != nil {
			return err
		}
		phases = append(phases, p)
	}
	for _, s := range scalingSummary(r.Started, phases) {
		r.Say("%s", s)
	}
	r.Say("Slots move one at a time. A client that asks the old owner for a moved key gets ASK while the slot is in flight and MOVED after; go-redis follows both. The table counts what still reached callers as errors.")
	r.Say("The pace is the control: faster finishes sooner and takes more of the single command thread. A key much larger than these blocks its shard for as long as it takes to send.")
	return nil
}

// ---- proof 5: cold cache ----

func (l *Lab) flush(ctx context.Context) error {
	for _, m := range Masters(l.Cluster.Members(ctx)) {
		if err := l.Cluster.Admin(m.Port).FlushAll(ctx).Err(); err != nil {
			return err
		}
	}
	return nil
}

func (l *Lab) coldRound(ctx context.Context, r *Run, name string, protect bool) (coldResult, error) {
	l.API.Coalesce.Store(protect)
	l.API.Limit.Store(protect)
	if err := l.flush(ctx); err != nil {
		return coldResult{}, err
	}
	r.Log("act", "%s: FLUSHALL on every primary, %d lookups a second keep arriving", name, l.FullRate.Load())
	collect := l.Load.Listen()
	q0 := l.Store.Queries.Load()
	start := time.Now()
	var peak int64
	for time.Since(start) < coldRoundTime {
		if err := wait(ctx, 100*time.Millisecond); err != nil {
			collect()
			return coldResult{}, err
		}
		peak = max(peak, l.Store.Waiting())
	}
	stamps := collect()
	st := Summarise(stamps)
	var fast, served int
	var okMS []float64
	for _, s := range stamps {
		if s.OK {
			served++
			okMS = append(okMS, s.MS)
			if s.MS < 250 {
				fast++
			}
		}
	}
	sort.Float64s(okMS)
	// p99 is judged over one-second windows of answered requests.
	recovered := "not within the round"
	var last []Stamped
	for from := time.Duration(0); from+time.Second <= coldRoundTime; from += 500 * time.Millisecond {
		var win []Stamped
		for _, s := range stamps {
			if d := s.Intended.Sub(start); d >= from && d < from+time.Second && s.OK {
				win = append(win, s)
			}
		}
		if w := Summarise(win); w.Requests > 0 && w.P99 < 100 {
			if recovered == "not within the round" {
				recovered = ms(from)
			}
		} else {
			recovered = "not within the round"
		}
	}
	for _, s := range stamps {
		if s.Intended.Sub(start) >= coldRoundTime-5*time.Second {
			last = append(last, s)
		}
	}
	tail := Summarise(last)
	r.Row("Cold cache, 20 seconds each", []string{"round", "requests", "answered", "answered under 250 ms", "timed out or failed", "shed at once (429)", "p99 ms of answered", "longest store queue", "store queries", "p99 under 100 ms from", "refused or failed, last 5 s"},
		name, itoa(st.Requests), itoa(served), fmt.Sprintf("%.1f%%", 100*float64(fast)/float64(max(1, st.Requests))), itoa(st.Errors), itoa(st.Shed), f1(Percentile(okMS, 0.99)), strconv.FormatInt(peak, 10), strconv.FormatInt(l.Store.Queries.Load()-q0, 10), recovered,
		fmt.Sprintf("%.1f%%", 100*float64(tail.Errors+tail.Shed)/float64(max(1, tail.Requests))))
	return coldResult{served: served, shed: st.Shed, failed: st.Errors, fast: 100 * float64(fast) / float64(max(1, st.Requests))}, nil
}

type coldResult struct {
	served, shed, failed int
	fast                 float64
}

const coldRoundTime = 20 * time.Second

func (l *Lab) proofColdCache(ctx context.Context, r *Run) error {
	r.Log("", "the store of record is a stand-in that runs %d queries at once, %s each: %d a second", storeSlots, ms(storeLatency), storeSlots*int(time.Second/storeLatency))
	if err := wait(ctx, 2*time.Second); err != nil {
		return err
	}
	bare, err := l.coldRound(ctx, r, "no protection", false)
	if err != nil {
		return err
	}
	l.API.Coalesce.Store(false)
	if err := l.Seed(ctx); err != nil {
		return err
	}
	if err := wait(ctx, 3*time.Second); err != nil {
		return err
	}
	guarded, err := l.coldRound(ctx, r, "coalescing, limit and shedding", true)
	if err != nil {
		return err
	}
	r.Log("", "reload the cache from the store")
	if err := l.Seed(ctx); err != nil {
		return err
	}
	r.Say("A cold cache turns every request into a store query. Without protection %d requests were answered, %.0f%% of all within 250 ms, and %d timed out or failed.", bare.served, bare.fast, bare.failed)
	r.Say("With protection %d were answered, %.0f%% of all within 250 ms, and %d were refused at once (429). Protection adds no capacity: it changes who waits, and joins concurrent lookups for one device into one query.", guarded.served, guarded.fast, guarded.shed)
	return nil
}

// ---- proof 3: eviction policies ----

const (
	evictBytes    = 8 << 20
	evictKnown    = 12000
	evictRequests = 120000
)

type policyRun struct {
	name, policy           string
	split                  bool
	identity, short        *redis.Client
	lookups, wrong, failed atomic.Int64
	wrongLine, memLine     []float64
}

func (l *Lab) standalone(ctx context.Context, port, maxmem int, policy string) (*redis.Client, error) {
	c := l.Cluster
	d := c.dir(port)
	if err := c.startStandalone(port, d, maxmem, policy); err != nil {
		return nil, err
	}
	if err := c.waitPing(ctx, []int{port}); err != nil {
		return nil, err
	}
	return c.Admin(port), nil
}

func (l *Lab) proofEviction(ctx context.Context, r *Run) error {
	base := l.Cluster.cfg.BasePort + 100
	specs := []*policyRun{{name: "noeviction", policy: "noeviction"}, {name: "allkeys-lru", policy: "allkeys-lru"},
		{name: "allkeys-lfu", policy: "allkeys-lfu"}, {name: "volatile-lru", policy: "volatile-lru"}, {name: "volatile-ttl", policy: "volatile-ttl"},
		{name: "split: identity apart", policy: "noeviction + allkeys-lru", split: true}}
	port := base
	defer func() {
		for p := base; p < port; p++ {
			l.Cluster.Kill(p)
		}
	}()
	for _, s := range specs {
		size, pol := evictBytes, s.policy
		if s.split {
			size, pol = evictBytes/2, "noeviction"
		}
		c, err := l.standalone(ctx, port, size, pol)
		port++
		if err != nil {
			return err
		}
		s.identity, s.short = c, c
		if s.split {
			c2, err := l.standalone(ctx, port, size, "allkeys-lru")
			port++
			if err != nil {
				return err
			}
			s.short = c2
		}
	}
	r.Log("", "%d fresh redis-server processes, %d MiB each way (the split one is 4 MiB identity + 4 MiB counters)", port-base, evictBytes>>20)
	pad := strings.Repeat("x", 120)
	for _, s := range specs {
		p := s.identity.Pipeline()
		for i := 0; i < evictKnown; i++ {
			p.HSet(ctx, "id:"+DeviceID(i), "visitor", pad[:40], "first", i)
			if i%1000 == 999 || i == evictKnown-1 {
				if _, err := p.Exec(ctx); err != nil {
					return fmt.Errorf("%s: load identity records: %w", s.name, err)
				}
			}
		}
	}
	r.Log("", "%d identity records with no TTL loaded into each; now %d requests, the same stream to all", evictKnown, evictRequests)
	rng := rand.New(rand.NewPCG(42, 42))
	zipf := rand.NewZipf(rng, 1.05, 200, evictKnown-1)
	const batch = 400
	var xs []float64
	for done := 0; done < evictRequests; done += batch {
		start := time.Now()
		devs := make([]int, batch)
		ttls := make([]time.Duration, batch)
		for i := range devs {
			devs[i] = int(zipf.Uint64())
			ttls[i] = time.Duration(60+rng.IntN(1740)) * time.Second
		}
		var wg sync.WaitGroup
		for _, s := range specs {
			wg.Add(1)
			go func(s *policyRun) {
				defer wg.Done()
				p := s.identity.Pipeline()
				gets := make([]*redis.BoolCmd, batch)
				for i, d := range devs {
					gets[i] = p.HExists(ctx, "id:"+DeviceID(d), "visitor")
				}
				p.Exec(ctx)
				ids, short := s.identity.Pipeline(), s.short.Pipeline()
				var writes []redis.Cmder
				for i, d := range devs {
					s.lookups.Add(1)
					if gets[i].Err() == nil && !gets[i].Val() {
						s.wrong.Add(1)
					}
					// The application cannot tell this is a returning device, so it writes it again.
					writes = append(writes, ids.HSet(ctx, "id:"+DeviceID(d), "visitor", pad[:40], "last", done+i))
					writes = append(writes, short.Set(ctx, "sess:"+strconv.Itoa(done+i), pad, ttls[i]))
				}
				ids.Exec(ctx)
				short.Exec(ctx)
				for _, w := range writes {
					if w.Err() != nil {
						s.failed.Add(1)
					}
				}
			}(s)
		}
		wg.Wait()
		if ctx.Err() != nil {
			return ctx.Err()
		}
		if done%4000 == 0 {
			xs = append(xs, float64(done+batch))
			for _, s := range specs {
				s.wrongLine = append(s.wrongLine, float64(s.wrong.Load()))
				info, err := s.identity.Info(ctx, "memory").Result()
				if err != nil {
					return err
				}
				u, _ := strconv.ParseFloat(infoFields(info)["used_memory"], 64)
				if s.short != s.identity {
					info2, _ := s.short.Info(ctx, "memory").Result()
					u2, _ := strconv.ParseFloat(infoFields(info2)["used_memory"], 64)
					u += u2
				}
				s.memLine = append(s.memLine, u/(1<<20))
			}
			wl, ml := map[string][]float64{}, map[string][]float64{}
			for _, s := range specs {
				wl[s.name], ml[s.name] = s.wrongLine, s.memLine
			}
			r.SetCharts([]Series{{Title: "Returning devices wrongly treated as new (running total)", Unit: "devices", X: "requests", Xs: xs, Lines: wl},
				{Title: "Memory used", Unit: "MiB", X: "requests", Xs: xs, Lines: ml}})
		}
		// Paced so a watcher can see it move.
		if d := 45*time.Millisecond - time.Since(start); d > 0 {
			time.Sleep(d)
		}
	}
	for _, s := range specs {
		var evicted int64
		for _, c := range []*redis.Client{s.identity, s.short} {
			info, err := c.Info(ctx, "stats").Result()
			if err != nil {
				return err
			}
			n, _ := strconv.ParseInt(infoFields(info)["evicted_keys"], 10, 64)
			evicted += n
			if s.short == s.identity {
				break
			}
		}
		r.Row("Phase 1: the same requests, six set-ups", []string{"set-up", "maxmemory-policy", "lookups of known devices", "wrongly treated as new", "share wrong", "failed writes", "keys evicted"},
			s.name, s.policy, strconv.FormatInt(s.lookups.Load(), 10), strconv.FormatInt(s.wrong.Load(), 10),
			fmt.Sprintf("%.2f%%", 100*float64(s.wrong.Load())/float64(s.lookups.Load())), strconv.FormatInt(s.failed.Load(), 10), strconv.FormatInt(evicted, 10))
	}
	if err := l.identityGrowth(ctx, r, specs, pad); err != nil {
		return err
	}
	r.Say("Phase 1, identity records fit: allkeys policies keep writes working by forgetting devices; noeviction forgets none and refuses writes once full; volatile-lru and volatile-ttl evict only the churn, lose no device and do as well as the split.")
	r.Say("Phase 2, identity records outgrow the memory: volatile policies run out of keys they may evict and refuse session writes too; allkeys policies forget devices; the split refuses only new identity records, and sessions keep working.")
	r.Say("So the policy that ElastiCache ships, volatile-lru, is right while the records fit. Separate memory turns the limit into one number to watch and size.")
	return nil
}

const identityMore = 48000

// identityGrowth adds identity records until they no longer fit, with session
// writes still arriving, and counts what each set-up refused or forgot.
func (l *Lab) identityGrowth(ctx context.Context, r *Run, specs []*policyRun, pad string) error {
	r.Log("", "phase 2: %d more identity records, one session write beside each", identityMore)
	for _, s := range specs {
		id := func(i int) string { return "id:new:" + strconv.Itoa(i) }
		var refused, sessions int
		for from := 0; from < identityMore; from += 500 {
			ids, short := s.identity.Pipeline(), s.short.Pipeline()
			var a, b []redis.Cmder
			for i := from; i < from+500; i++ {
				a = append(a, ids.HSet(ctx, id(i), "visitor", pad[:40], "first", i))
				b = append(b, short.Set(ctx, "sess2:"+strconv.Itoa(i), pad, time.Duration(600+i%600)*time.Second))
			}
			ids.Exec(ctx)
			short.Exec(ctx)
			for i := range a {
				if a[i].Err() != nil {
					refused++
				}
				if b[i].Err() != nil {
					sessions++
				}
			}
			if err := ctx.Err(); err != nil {
				return err
			}
		}
		held := 0
		for from := 0; from < evictKnown+identityMore; from += 1000 {
			p := s.identity.Pipeline()
			var cmds []*redis.IntCmd
			for i := from; i < min(from+1000, evictKnown+identityMore); i++ {
				k := "id:" + DeviceID(i)
				if i >= evictKnown {
					k = id(i - evictKnown)
				}
				cmds = append(cmds, p.Exists(ctx, k))
			}
			if _, err := p.Exec(ctx); err != nil {
				return fmt.Errorf("%s: count identity records: %w", s.name, err)
			}
			for _, c := range cmds {
				held += int(c.Val())
			}
		}
		lost := max(0, evictKnown+identityMore-refused-held)
		r.Row("Phase 2: identity records grow past the memory", []string{"set-up", "maxmemory-policy", "new identity records refused", "identity records silently gone", "session writes refused", "identity records held"},
			s.name, s.policy, itoa(refused), itoa(lost), itoa(sessions), itoa(held))
	}
	return nil
}

func slotOf(tag string) int { return snapshot.Slot(tag) }
