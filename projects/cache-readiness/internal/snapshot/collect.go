package snapshot

import (
	"context"
	"crypto/tls"
	"errors"
	"fmt"
	"net"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"

	"github.com/redis/go-redis/v9"
)

type Options struct {
	Addr     string
	User     string
	Password string
	TLS      bool
	// SampleKeys caps the SCAN sample per shard. Zero turns sampling off.
	SampleKeys    int
	ScanPause     time.Duration
	ScanOnPrimary bool
	KeepKeyNames  bool
	Window        time.Duration
}

func (o *Options) defaults() {
	if o.SampleKeys == 0 {
		o.SampleKeys = 3000
	}
	if o.ScanPause == 0 {
		o.ScanPause = 2 * time.Millisecond
	}
	if o.Window == 0 {
		o.Window = 2 * time.Second
	}
}

// maxScanPages bounds one shard's walk to about two million keys.
const maxScanPages = 2000

type collector struct {
	o  Options
	mu sync.Mutex
	s  *Snapshot
}

func (c *collector) issued(name string, n int) {
	c.mu.Lock()
	c.s.Issued[name] += n
	c.mu.Unlock()
}

func (c *collector) gap(what string, err error) {
	why := err.Error()
	if strings.HasPrefix(why, "NOPERM") {
		why = "the user is not allowed to run it (NOPERM)"
	} else if strings.Contains(why, "unknown command") {
		why = "the server does not offer this command"
	}
	c.mu.Lock()
	defer c.mu.Unlock()
	if _, ok := c.s.Gap(what); !ok {
		c.s.Gaps = append(c.s.Gaps, Gap{What: what, Why: why})
	}
}

func (c *collector) client(addr string) *redis.Client {
	opt := &redis.Options{Addr: addr, Username: c.o.User, Password: c.o.Password, DisableIdentity: true,
		DialTimeout: 3 * time.Second, ReadTimeout: 3 * time.Second, PoolSize: 2, MaxRetries: 1}
	if c.o.TLS {
		host, _, _ := net.SplitHostPort(addr)
		opt.TLSConfig = &tls.Config{ServerName: host, MinVersion: tls.VersionTLS12}
	}
	return redis.NewClient(opt)
}

// Collect reads a cluster. It issues only the read commands listed in docs/RUN-ON-YOURS.md.
func Collect(ctx context.Context, o Options) (*Snapshot, error) {
	o.defaults()
	start := time.Now()
	c := &collector{o: o, s: &Snapshot{Version: Version, TakenAt: start.UTC(), Issued: map[string]int{}, Slowlog: []SlowEntry{}, Gaps: []Gap{}}}
	seed := c.client(o.Addr)
	defer seed.Close()
	if err := seed.Ping(ctx).Err(); err != nil {
		return nil, fmt.Errorf("connect %s: %w", o.Addr, err)
	}
	c.issued("ping", 1)
	if err := c.topology(ctx, seed); err != nil {
		return nil, err
	}
	var nodes []*Node
	for i := range c.s.Shards {
		sh := &c.s.Shards[i]
		if sh.Primary != nil {
			nodes = append(nodes, sh.Primary)
		}
		for j := range sh.Replicas {
			nodes = append(nodes, &sh.Replicas[j])
		}
	}
	clients := map[string]*redis.Client{}
	for _, n := range nodes {
		clients[n.Addr] = c.client(n.Addr)
		defer clients[n.Addr].Close()
	}
	first := map[string]map[string]string{}
	each := func(f func(n *Node)) {
		var wg sync.WaitGroup
		for _, n := range nodes {
			wg.Add(1)
			go func(n *Node) { defer wg.Done(); f(n) }(n)
		}
		wg.Wait()
	}
	var mu sync.Mutex
	t0 := time.Now()
	each(func(n *Node) {
		m, err := c.info(ctx, clients[n.Addr])
		if err != nil {
			c.gap("info "+n.Addr, err)
			return
		}
		mu.Lock()
		first[n.Addr] = m
		mu.Unlock()
	})
	if err := sleep(ctx, o.Window); err != nil {
		return nil, err
	}
	second := func(n *Node) {
		before, ok := first[n.Addr]
		if !ok {
			return
		}
		after, err := c.info(ctx, clients[n.Addr])
		if err != nil {
			c.gap("info "+n.Addr, err)
			return
		}
		if _, ok := after["used_cpu_sys_main_thread"]; !ok {
			c.gap("cpu "+n.Addr, errors.New("INFO has no main thread CPU field"))
		}
		fillNode(n, before, after, time.Since(t0).Seconds())
	}
	// Replicas first, so a primary's offset is never older than its replica's.
	for _, replicas := range []bool{true, false} {
		var wg sync.WaitGroup
		for i := range c.s.Shards {
			sh := &c.s.Shards[i]
			var group []*Node
			if replicas {
				for j := range sh.Replicas {
					group = append(group, &sh.Replicas[j])
				}
			} else if sh.Primary != nil {
				group = []*Node{sh.Primary}
			}
			for _, n := range group {
				wg.Add(1)
				go func(n *Node) { defer wg.Done(); second(n) }(n)
			}
		}
		wg.Wait()
	}
	c.s.WindowMS = time.Since(t0).Milliseconds()

	for i := range c.s.Shards {
		sh := &c.s.Shards[i]
		if sh.Primary == nil || !sh.Primary.Reachable {
			continue
		}
		target := sh.Primary
		if !o.ScanOnPrimary {
			for j := range sh.Replicas {
				if sh.Replicas[j].Reachable {
					target = &sh.Replicas[j]
					break
				}
			}
		}
		if o.SampleKeys > 0 {
			smp, err := c.sample(ctx, clients[target.Addr], target, sh.Primary)
			if err != nil {
				c.gap("key sample", err)
			} else {
				sh.Sample = smp
			}
		}
	}
	for _, n := range nodes {
		if n.Reachable {
			c.slowlog(ctx, clients[n.Addr], n.Addr)
		}
	}
	sort.Slice(c.s.Slowlog, func(i, j int) bool { return c.s.Slowlog[i].Micros > c.s.Slowlog[j].Micros })
	c.s.DurationMS = time.Since(start).Milliseconds()
	return c.s, nil
}

func sleep(ctx context.Context, d time.Duration) error {
	select {
	case <-ctx.Done():
		return ctx.Err()
	case <-time.After(d):
		return nil
	}
}

func (c *collector) topology(ctx context.Context, seed *redis.Client) error {
	c.issued("cluster|info", 1)
	ci, err := seed.ClusterInfo(ctx).Result()
	if err != nil && strings.Contains(err.Error(), "cluster support disabled") {
		return c.standalone(ctx, seed)
	}
	if err != nil {
		return fmt.Errorf("CLUSTER INFO: %w", err)
	}
	c.s.ClusterMode = true
	kv := parseKV(ci)
	c.s.ClusterState = kv["cluster_state"]
	c.s.SlotsAssigned = int(num(kv["cluster_slots_assigned"]))
	c.issued("cluster|shards", 1)
	shards, err := seed.ClusterShards(ctx).Result()
	if err != nil {
		c.issued("cluster|slots", 1)
		slots, serr := seed.ClusterSlots(ctx).Result()
		if serr != nil {
			return fmt.Errorf("CLUSTER SHARDS: %w; CLUSTER SLOTS: %v", err, serr)
		}
		c.gap("shard health", err)
		c.fromSlots(slots)
		return nil
	}
	for _, s := range shards {
		var sh Shard
		for _, r := range s.Slots {
			sh.Slots = append(sh.Slots, SlotRange{From: int(r.Start), To: int(r.End)})
		}
		for _, n := range s.Nodes {
			host := n.Endpoint
			if host == "" || host == "?" {
				host = n.IP
			}
			port := n.Port
			if c.o.TLS && n.TLSPort != 0 {
				port = n.TLSPort
			}
			node := Node{ID: n.ID, Addr: net.JoinHostPort(host, strconv.FormatInt(port, 10)), Health: n.Health}
			if n.Role == "master" && n.Health != "fail" {
				p := node
				sh.Primary = &p
			} else {
				sh.Replicas = append(sh.Replicas, node)
			}
		}
		// A node with no slots and no replica is not part of serving traffic.
		if len(sh.Slots) == 0 && len(sh.Replicas) == 0 {
			continue
		}
		c.s.Shards = append(c.s.Shards, sh)
	}
	sort.Slice(c.s.Shards, func(i, j int) bool { return firstSlot(c.s.Shards[i]) < firstSlot(c.s.Shards[j]) })
	return nil
}

func firstSlot(s Shard) int {
	if len(s.Slots) == 0 {
		return 1 << 20
	}
	return s.Slots[0].From
}

func (c *collector) fromSlots(slots []redis.ClusterSlot) {
	byPrimary := map[string]int{}
	for _, sl := range slots {
		if len(sl.Nodes) == 0 {
			continue
		}
		i, ok := byPrimary[sl.Nodes[0].Addr]
		if !ok {
			sh := Shard{Primary: &Node{ID: sl.Nodes[0].ID, Addr: sl.Nodes[0].Addr}}
			for _, r := range sl.Nodes[1:] {
				sh.Replicas = append(sh.Replicas, Node{ID: r.ID, Addr: r.Addr})
			}
			c.s.Shards = append(c.s.Shards, sh)
			i = len(c.s.Shards) - 1
			byPrimary[sl.Nodes[0].Addr] = i
		}
		c.s.Shards[i].Slots = append(c.s.Shards[i].Slots, SlotRange{From: sl.Start, To: sl.End})
	}
}

func (c *collector) standalone(ctx context.Context, seed *redis.Client) error {
	m, err := c.info(ctx, seed)
	if err != nil {
		return fmt.Errorf("INFO: %w", err)
	}
	sh := Shard{Primary: &Node{Addr: c.o.Addr}}
	for i := 0; ; i++ {
		v, ok := m["slave"+strconv.Itoa(i)]
		if !ok {
			break
		}
		f := fields(v)
		sh.Replicas = append(sh.Replicas, Node{Addr: net.JoinHostPort(f["ip"], f["port"])})
	}
	c.s.Shards = []Shard{sh}
	return nil
}

func (c *collector) info(ctx context.Context, cl *redis.Client) (map[string]string, error) {
	c.issued("info", 1)
	// Plain INFO holds every section used here, and Redis 6.x refuses a list.
	s, err := cl.Info(ctx).Result()
	if err != nil {
		return nil, err
	}
	return parseKV(s), nil
}

func parseKV(s string) map[string]string {
	m := map[string]string{}
	for _, l := range strings.Split(s, "\n") {
		l = strings.TrimSpace(l)
		if k, v, ok := strings.Cut(l, ":"); ok && !strings.HasPrefix(l, "#") {
			m[k] = v
		}
	}
	return m
}

func fields(v string) map[string]string {
	m := map[string]string{}
	for _, p := range strings.Split(v, ",") {
		if k, val, ok := strings.Cut(p, "="); ok {
			m[k] = val
		}
	}
	return m
}

func num(s string) float64 {
	f, _ := strconv.ParseFloat(s, 64)
	return f
}

func fillNode(n *Node, before, after map[string]string, secs float64) {
	i := func(k string) int64 { return int64(num(after[k])) }
	n.Reachable = true
	n.Version = after["redis_version"]
	n.UsedMemory, n.MaxMemory = i("used_memory"), i("maxmemory")
	n.DatasetSize = i("used_memory_dataset")
	n.Policy = after["maxmemory_policy"]
	n.Clients = i("connected_clients")
	n.Evicted = i("evicted_keys")
	if secs > 0 {
		n.EvictedRate = max(0, (num(after["evicted_keys"])-num(before["evicted_keys"]))/secs)
		n.OpsPerSec = max(0, (num(after["total_commands_processed"])-num(before["total_commands_processed"]))/secs)
		cpu := func(m map[string]string) float64 {
			return num(m["used_cpu_sys_main_thread"]) + num(m["used_cpu_user_main_thread"])
		}
		n.CPUPct = max(0, 100*(cpu(after)-cpu(before))/secs)
	}
	if db0, ok := after["db0"]; ok {
		f := fields(db0)
		n.Keys, n.Expires = int64(num(f["keys"])), int64(num(f["expires"]))
	}
	n.ReplOffset = i("master_repl_offset")
	if after["role"] == "slave" {
		n.ReplOffset = i("slave_repl_offset")
		n.LinkUp = after["master_link_status"] == "up"
	}
	for k := 0; ; k++ {
		v, ok := after["slave"+strconv.Itoa(k)]
		if !ok {
			break
		}
		f := fields(v)
		n.Links = append(n.Links, ReplicaLink{Addr: net.JoinHostPort(f["ip"], f["port"]), State: f["state"],
			Offset: int64(num(f["offset"])), LagSec: int(num(f["lag"]))})
	}
}

var variable = regexp.MustCompile(`[0-9A-Za-z]*[0-9][0-9A-Za-z]*`)

// Pattern hides the identifying parts of a key name and keeps its hash tag.
func Pattern(key string) string {
	tag := Tag(key)
	if tag == "" {
		return variable.ReplaceAllString(key, "*")
	}
	pre, post, _ := strings.Cut(key, "{"+tag+"}")
	if variable.MatchString(tag) && !strings.ContainsAny(tag, ":") {
		tag = "*"
	}
	return variable.ReplaceAllString(pre, "*") + "{" + tag + "}" + variable.ReplaceAllString(post, "*")
}

// Tag is the Redis Cluster hash tag of a key, or "" when the whole key is hashed.
func Tag(key string) string {
	i := strings.IndexByte(key, '{')
	if i < 0 {
		return ""
	}
	j := strings.IndexByte(key[i+1:], '}')
	if j <= 0 {
		return ""
	}
	return key[i+1 : i+1+j]
}

// Slot is the cluster hash slot (CRC16 XMODEM of the hash tag or key, mod 16384).
func Slot(key string) int {
	if t := Tag(key); t != "" {
		key = t
	}
	var crc uint16
	for i := 0; i < len(key); i++ {
		crc ^= uint16(key[i]) << 8
		for b := 0; b < 8; b++ {
			if crc&0x8000 != 0 {
				crc = crc<<1 ^ 0x1021
			} else {
				crc <<= 1
			}
		}
	}
	return int(crc) % 16384
}

func (c *collector) sample(ctx context.Context, cl *redis.Client, n, primary *Node) (*Sample, error) {
	out := &Sample{From: n.Addr, Total: primary.Keys, Tags: []TagStat{}, Top: []KeyStat{}}
	// Keyed reads on a replica need READONLY on the same connection.
	conn := cl.Conn()
	defer conn.Close()
	if n != primary && c.s.ClusterMode {
		c.issued("readonly", 1)
		if err := conn.ReadOnly(ctx).Err(); err != nil {
			return nil, err
		}
	}
	// In cluster mode Redis 7.4 keeps one dictionary per slot and SCAN walks them in
	// order, so stopping early would only ever see the low slots. Walk the whole
	// keyspace and inspect every stride-th key.
	stride := int(max(1, (primary.Keys+int64(c.o.SampleKeys)-1)/int64(c.o.SampleKeys)))
	var cursor uint64
	var keys []string
	seen := 0
	for page := 0; ; page++ {
		c.issued("scan", 1)
		got, next, err := conn.Scan(ctx, cursor, "", 1000).Result()
		if err != nil {
			return nil, err
		}
		for _, k := range got {
			if seen%stride == 0 && len(keys) < c.o.SampleKeys {
				keys = append(keys, k)
			}
			seen++
		}
		cursor = next
		if cursor == 0 {
			break
		}
		if page >= maxScanPages {
			out.Partial = true
			break
		}
		if err := sleep(ctx, c.o.ScanPause); err != nil {
			return nil, err
		}
	}
	tags := map[string]*TagStat{}
	var all []KeyStat
	for off := 0; off < len(keys); off += 200 {
		batch := keys[off:min(off+200, len(keys))]
		p := conn.Pipeline()
		ttls := make([]*redis.DurationCmd, len(batch))
		sizes := make([]*redis.IntCmd, len(batch))
		types := make([]*redis.StatusCmd, len(batch))
		for i, k := range batch {
			ttls[i], types[i], sizes[i] = p.TTL(ctx, k), p.Type(ctx, k), p.MemoryUsage(ctx, k)
		}
		c.issued("ttl", len(batch))
		c.issued("type", len(batch))
		c.issued("memory|usage", len(batch))
		if _, err := p.Exec(ctx); err != nil && !errors.Is(err, redis.Nil) {
			// A key can expire between SCAN and here; that is redis.Nil, anything else is real.
			for i := range batch {
				for _, e := range []error{ttls[i].Err(), types[i].Err(), sizes[i].Err()} {
					if e != nil && !errors.Is(e, redis.Nil) {
						return nil, e
					}
				}
			}
		}
		for i, k := range batch {
			b, err := sizes[i].Result()
			if err != nil {
				continue
			}
			ttl := ttls[i].Val()
			if ttl == -2 {
				continue
			}
			hasTTL := ttl >= 0
			out.Scanned++
			out.Bytes += b
			if !hasTTL {
				out.NoTTL++
				out.NoTTLBytes += b
			}
			if t := Tag(k); t != "" {
				st := tags[t]
				if st == nil {
					st = &TagStat{Tag: t, Slot: Slot(k)}
					tags[t] = st
				}
				st.Keys++
				st.Bytes += b
			}
			name := Pattern(k)
			if c.o.KeepKeyNames {
				name = k
			}
			all = append(all, KeyStat{Pattern: name, Type: types[i].Val(), Bytes: b, TTL: hasTTL})
		}
		if err := sleep(ctx, c.o.ScanPause); err != nil {
			return nil, err
		}
	}
	for _, t := range tags {
		if t.Keys > 1 {
			out.Tags = append(out.Tags, *t)
		}
	}
	sort.Slice(out.Tags, func(i, j int) bool { return out.Tags[i].Bytes > out.Tags[j].Bytes })
	if len(out.Tags) > 10 {
		out.Tags = out.Tags[:10]
	}
	sort.Slice(all, func(i, j int) bool { return all[i].Bytes > all[j].Bytes })
	out.Top = append(out.Top, all[:min(10, len(all))]...)
	return out, nil
}

func (c *collector) slowlog(ctx context.Context, cl *redis.Client, addr string) {
	c.issued("slowlog|get", 1)
	entries, err := cl.SlowLogGet(ctx, 128).Result()
	if err != nil {
		c.gap("slowlog", err)
		return
	}
	for _, e := range entries {
		if len(e.Args) == 0 {
			continue
		}
		cmd := strings.ToUpper(e.Args[0])
		if (cmd == "CLUSTER" || cmd == "MEMORY" || cmd == "CONFIG" || cmd == "SLOWLOG") && len(e.Args) > 1 {
			cmd += " " + strings.ToUpper(e.Args[1])
		}
		c.s.Slowlog = append(c.s.Slowlog, SlowEntry{Node: addr, At: e.Time.UTC(), Micros: e.Duration.Microseconds(), Command: cmd, Args: len(e.Args) - 1})
	}
}
