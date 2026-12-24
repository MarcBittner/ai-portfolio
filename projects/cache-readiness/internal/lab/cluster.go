// Package lab runs a real Redis Cluster as child processes, puts load on it and
// breaks it on purpose. Nothing here is part of the review tool.
package lab

import (
	"context"
	"crypto/rand"
	"encoding/hex"
	"errors"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"sort"
	"strconv"
	"strings"
	"sync"
	"syscall"
	"time"

	"github.com/redis/go-redis/v9"
)

const (
	NodeTimeout = 2000 * time.Millisecond
	MaxMemory   = 40 << 20
	Policy      = "volatile-lru"
)

type Config struct {
	Dir         string
	RedisServer string
	BasePort    int
}

type proc struct {
	cmd  *exec.Cmd
	done chan struct{}
}

// Cluster is 3 primaries, 3 replicas and a spare pair, as real processes.
type Cluster struct {
	cfg                         Config
	AdminPass, ReadPass, ExPass string
	appPass, replPass           string
	mu                          sync.Mutex
	procs                       map[int]*proc
	admins                      map[int]*redis.Client
}

func secret() string {
	b := make([]byte, 16)
	rand.Read(b)
	return hex.EncodeToString(b)
}

func NewCluster(cfg Config) *Cluster {
	if cfg.RedisServer == "" {
		cfg.RedisServer = "redis-server"
	}
	if cfg.BasePort == 0 {
		cfg.BasePort = 7001
	}
	return &Cluster{cfg: cfg, AdminPass: secret(), ReadPass: secret(), ExPass: secret(), appPass: secret(), replPass: secret(),
		procs: map[int]*proc{}, admins: map[int]*redis.Client{}}
}

// Base ports form the cluster; Spare ports wait for a scale-out.
func (c *Cluster) Base() []int {
	p := c.cfg.BasePort
	return []int{p, p + 1, p + 2, p + 3, p + 4, p + 5}
}
func (c *Cluster) Spare() []int { return []int{c.cfg.BasePort + 6, c.cfg.BasePort + 7} }
func (c *Cluster) All() []int   { return append(c.Base(), c.Spare()...) }

func Addr(port int) string { return "127.0.0.1:" + strconv.Itoa(port) }

// ACL is the file every node loads. The cachecheck line is the access the review tool needs.
func (c *Cluster) acl() string {
	return "user default on >" + c.AdminPass + " ~* &* +@all\n" +
		"user cachecheck on >" + c.ReadPass + " " + ReadOnlyRules + "\n" +
		"user app on >" + c.appPass + " ~* +@all -@dangerous +info +cluster|slots +cluster|shards +cluster|nodes\n" +
		"user exporter on >" + c.ExPass + " ~* +ping +info +client|setname +slowlog|len +slowlog|get +latency|latest +latency|histogram +cluster|info +select\n" +
		"user repl on >" + c.replPass + " +psync +replconf +ping\n"
}

// ReadOnlyRules is the whole access of the review user.
const ReadOnlyRules = "%R~* resetchannels -@all +ping +hello +info +cluster|info +cluster|shards +cluster|slots +slowlog|get +scan +type +ttl +memory|usage +readonly"

func (c *Cluster) dir(port int) string { return filepath.Join(c.cfg.Dir, strconv.Itoa(port)) }

func (c *Cluster) Alive(port int) bool {
	c.mu.Lock()
	defer c.mu.Unlock()
	p := c.procs[port]
	if p == nil {
		return false
	}
	select {
	case <-p.done:
		return false
	default:
		return true
	}
}

// Admin is the lab operator's connection to one node. The review tool never uses it.
func (c *Cluster) Admin(port int) *redis.Client {
	c.mu.Lock()
	defer c.mu.Unlock()
	if cl := c.admins[port]; cl != nil {
		return cl
	}
	cl := redis.NewClient(&redis.Options{Addr: Addr(port), Password: c.AdminPass, DisableIdentity: true,
		DialTimeout: 500 * time.Millisecond, ReadTimeout: 6 * time.Second, MaxRetries: -1, PoolSize: 8})
	c.admins[port] = cl
	return cl
}

// Start runs one node. No persistence: the data is synthetic and the point is what
// memory and failover do. In production, a primary without persistence must not
// restart by itself before a failover, or it can empty its replicas.
func (c *Cluster) Start(port int) error {
	if c.Alive(port) {
		return nil
	}
	return c.run(port, c.dir(port), []string{"cluster-enabled yes", "cluster-config-file nodes.conf",
		"cluster-node-timeout " + strconv.Itoa(int(NodeTimeout/time.Millisecond)), "cluster-announce-ip 127.0.0.1",
		"masteruser repl", "masterauth " + c.replPass, "maxmemory " + strconv.Itoa(MaxMemory), "maxmemory-policy " + Policy,
		"repl-diskless-sync-delay 0", "repl-backlog-size 1mb",
		// ElastiCache's default: a lost shard fails only its own slots.
		"cluster-require-full-coverage no",
		// Keep an emptied primary a primary while its last slot is being handed over.
		"cluster-allow-replica-migration no", "slowlog-log-slower-than 10000"})
}

func (c *Cluster) run(port int, d string, extra []string) error {
	if err := os.MkdirAll(d, 0o700); err != nil {
		return err
	}
	aclPath := filepath.Join(d, "users.acl")
	if err := os.WriteFile(aclPath, []byte(c.acl()), 0o600); err != nil {
		return err
	}
	conf := strings.Join(append([]string{"port " + strconv.Itoa(port), "bind 127.0.0.1", `save ""`, "appendonly no",
		"dir " + d, "aclfile " + aclPath, "logfile redis.log"}, extra...), "\n") + "\n"
	confPath := filepath.Join(d, "redis.conf")
	if err := os.WriteFile(confPath, []byte(conf), 0o600); err != nil {
		return err
	}
	cmd := exec.Command(c.cfg.RedisServer, confPath)
	cmd.Stdout, cmd.Stderr = io.Discard, os.Stderr
	cmd.SysProcAttr = &syscall.SysProcAttr{Pdeathsig: syscall.SIGKILL}
	p := &proc{cmd: cmd, done: make(chan struct{})}
	started := make(chan error, 1)
	go func() {
		// Pdeathsig fires when the starting thread exits, so keep the thread.
		lockThread()
		err := cmd.Start()
		started <- err
		if err == nil {
			cmd.Wait()
		}
		close(p.done)
	}()
	if err := <-started; err != nil {
		return err
	}
	c.mu.Lock()
	c.procs[port] = p
	c.mu.Unlock()
	return nil
}

// Signal sends sig to one node's process.
func (c *Cluster) Signal(port int, sig syscall.Signal) error {
	c.mu.Lock()
	p := c.procs[port]
	c.mu.Unlock()
	if p == nil {
		return fmt.Errorf("node %d is not running", port)
	}
	return p.cmd.Process.Signal(sig)
}

// Kill is SIGKILL: no shutdown handshake, as when a host disappears.
func (c *Cluster) Kill(port int) {
	c.mu.Lock()
	p := c.procs[port]
	c.mu.Unlock()
	if p == nil {
		return
	}
	p.cmd.Process.Signal(syscall.SIGKILL)
	<-p.done
}

func (c *Cluster) Stop() {
	for _, p := range c.All() {
		c.Kill(p)
	}
}

func (c *Cluster) waitPing(ctx context.Context, ports []int) error {
	for _, p := range ports {
		for {
			if err := c.Admin(p).Ping(ctx).Err(); err == nil {
				break
			}
			if err := wait(ctx, 50*time.Millisecond); err != nil {
				return fmt.Errorf("node %d did not start: %w", p, err)
			}
		}
	}
	return nil
}

func wait(ctx context.Context, d time.Duration) error {
	select {
	case <-ctx.Done():
		return ctx.Err()
	case <-time.After(d):
		return nil
	}
}

// Member is one line of CLUSTER NODES.
type Member struct {
	ID        string   `json:"id"`
	Port      int      `json:"port"`
	Primary   bool     `json:"primary"`
	Fail      bool     `json:"fail"`
	Suspect   bool     `json:"suspect"`
	MasterID  string   `json:"master_id,omitempty"`
	Slots     [][2]int `json:"slots,omitempty"`
	Connected bool     `json:"connected"`
}

func (m Member) SlotCount() int {
	n := 0
	for _, r := range m.Slots {
		n += r[1] - r[0] + 1
	}
	return n
}

// ParseNodes reads CLUSTER NODES output.
func ParseNodes(out string) []Member {
	var ms []Member
	for _, line := range strings.Split(out, "\n") {
		f := strings.Fields(line)
		if len(f) < 8 {
			continue
		}
		hp, _, _ := strings.Cut(f[1], "@")
		_, ps, _ := strings.Cut(hp, ":")
		port, _ := strconv.Atoi(ps)
		flags := "," + f[2] + ","
		m := Member{ID: f[0], Port: port, Primary: strings.Contains(flags, ",master,"), Connected: f[7] == "connected",
			Fail: strings.Contains(flags, ",fail,"), Suspect: strings.Contains(flags, ",fail?,")}
		if f[3] != "-" {
			m.MasterID = f[3]
		}
		for _, s := range f[8:] {
			if strings.HasPrefix(s, "[") {
				continue
			}
			a, b, ok := strings.Cut(s, "-")
			if !ok {
				b = a
			}
			x, _ := strconv.Atoi(a)
			y, _ := strconv.Atoi(b)
			m.Slots = append(m.Slots, [2]int{x, y})
		}
		ms = append(ms, m)
	}
	sort.Slice(ms, func(i, j int) bool { return ms[i].Port < ms[j].Port })
	return ms
}

// Members is the view of the first node that answers, skipping the ports given.
func (c *Cluster) Members(ctx context.Context, skip ...int) []Member {
next:
	for _, p := range c.Base() {
		for _, s := range skip {
			if s == p {
				continue next
			}
		}
		if !c.Alive(p) {
			continue
		}
		cctx, cancel := context.WithTimeout(ctx, 800*time.Millisecond)
		out, err := c.Admin(p).ClusterNodes(cctx).Result()
		cancel()
		if err == nil {
			return ParseNodes(out)
		}
	}
	return nil
}

func byPort(ms []Member, port int) *Member {
	for i := range ms {
		if ms[i].Port == port {
			return &ms[i]
		}
	}
	return nil
}

// Masters returns primaries that own slots, ordered by first slot.
func Masters(ms []Member) []Member {
	var out []Member
	for _, m := range ms {
		if m.Primary && !m.Fail && m.SlotCount() > 0 {
			out = append(out, m)
		}
	}
	sort.Slice(out, func(i, j int) bool { return out[i].Slots[0][0] < out[j].Slots[0][0] })
	return out
}

func ReplicasOf(ms []Member, id string) []Member {
	var out []Member
	for _, m := range ms {
		if !m.Primary && m.MasterID == id {
			out = append(out, m)
		}
	}
	return out
}

// Form wipes and builds the 3+3 cluster.
func (c *Cluster) Form(ctx context.Context) error {
	c.Stop()
	if err := os.RemoveAll(c.cfg.Dir); err != nil {
		return err
	}
	for _, p := range c.All() {
		if err := c.Start(p); err != nil {
			return fmt.Errorf("start redis-server: %w", err)
		}
	}
	if err := c.waitPing(ctx, c.All()); err != nil {
		return err
	}
	base := c.Base()
	for i, p := range base[:3] {
		if err := c.Admin(p).Do(ctx, "cluster", "set-config-epoch", i+1).Err(); err != nil {
			return err
		}
	}
	for _, p := range base[1:] {
		if err := c.Admin(base[0]).ClusterMeet(ctx, "127.0.0.1", strconv.Itoa(p)).Err(); err != nil {
			return err
		}
	}
	for i, r := range [][2]int{{0, 5460}, {5461, 10922}, {10923, 16383}} {
		if err := c.Admin(base[i]).ClusterAddSlotsRange(ctx, r[0], r[1]).Err(); err != nil {
			return err
		}
	}
	ids := make([]string, 3)
	for i := range ids {
		id, err := c.Admin(base[i]).ClusterMyID(ctx).Result()
		if err != nil {
			return err
		}
		ids[i] = id
	}
	for i := 0; i < 3; i++ {
		for {
			err := c.Admin(base[3+i]).ClusterReplicate(ctx, ids[i]).Err()
			if err == nil {
				break
			}
			if werr := wait(ctx, 100*time.Millisecond); werr != nil {
				return fmt.Errorf("replicate: %w", err)
			}
		}
	}
	for {
		ok, why := c.Healthy(ctx)
		if ok {
			return nil
		}
		if err := wait(ctx, 200*time.Millisecond); err != nil {
			return fmt.Errorf("cluster never became healthy: %s", strings.Join(why, "; "))
		}
	}
}

// Healthy is the gate every proof must pass before the next one may start.
func (c *Cluster) Healthy(ctx context.Context) (bool, []string) {
	var why []string
	for _, p := range c.All() {
		if !c.Alive(p) {
			why = append(why, fmt.Sprintf("node %d is down", p))
		}
	}
	if len(why) > 0 {
		return false, why
	}
	var views [][]Member
	for _, p := range c.Base() {
		info, err := c.Admin(p).ClusterInfo(ctx).Result()
		if err != nil || !strings.Contains(info, "cluster_state:ok") {
			why = append(why, fmt.Sprintf("node %d: cluster state not ok", p))
			continue
		}
		if !strings.Contains(info, "cluster_known_nodes:6\r") {
			why = append(why, fmt.Sprintf("node %d does not see exactly 6 nodes", p))
		}
		out, err := c.Admin(p).ClusterNodes(ctx).Result()
		if err != nil {
			why = append(why, err.Error())
			continue
		}
		views = append(views, ParseNodes(out))
	}
	for _, ms := range views {
		masters := Masters(ms)
		slots := 0
		for _, m := range masters {
			slots += m.SlotCount()
			if n := len(ReplicasOf(ms, m.ID)); n != 1 {
				why = append(why, fmt.Sprintf("primary %d has %d replicas", m.Port, n))
			}
		}
		if len(masters) != 3 || slots != 16384 {
			why = append(why, fmt.Sprintf("%d primaries own %d slots", len(masters), slots))
		}
		if len(why) > 0 {
			return false, why
		}
	}
	for _, p := range c.Base() {
		repl, err := c.Admin(p).Info(ctx, "replication").Result()
		if err != nil {
			why = append(why, err.Error())
		} else if strings.Contains(repl, "role:slave") && !strings.Contains(repl, "master_link_status:up") {
			why = append(why, fmt.Sprintf("replica %d is not linked", p))
		}
		cfg, err := c.Admin(p).ConfigGet(ctx, "maxmemory-policy").Result()
		if err == nil && cfg["maxmemory-policy"] != Policy {
			why = append(why, fmt.Sprintf("node %d policy is %s", p, cfg["maxmemory-policy"]))
		}
	}
	return len(why) == 0, why
}

func (c *Cluster) SetPolicy(ctx context.Context, policy string) error {
	for _, p := range c.All() {
		if !c.Alive(p) {
			continue
		}
		if err := c.Admin(p).ConfigSet(ctx, "maxmemory-policy", policy).Err(); err != nil {
			return err
		}
	}
	return nil
}

// Migrate moves slots between two primaries with keys being served, the same
// commands redis-cli --cluster reshard uses.
func (c *Cluster) Migrate(ctx context.Context, slots []int, src, dst Member, perSecond int, progress func(done, keys int)) error {
	s, d := c.Admin(src.Port), c.Admin(dst.Port)
	start := time.Now()
	moved := 0
	others := Masters(c.Members(ctx))
	for i, slot := range slots {
		if err := d.Do(ctx, "cluster", "setslot", slot, "importing", src.ID).Err(); err != nil {
			return fmt.Errorf("slot %d importing: %w", slot, err)
		}
		if err := s.Do(ctx, "cluster", "setslot", slot, "migrating", dst.ID).Err(); err != nil {
			return fmt.Errorf("slot %d migrating: %w", slot, err)
		}
		for {
			keys, err := s.ClusterGetKeysInSlot(ctx, slot, 100).Result()
			if err != nil {
				return err
			}
			if len(keys) == 0 {
				break
			}
			args := []any{"migrate", "127.0.0.1", dst.Port, "", 0, 5000, "replace", "auth2", "default", c.AdminPass, "keys"}
			for _, k := range keys {
				args = append(args, k)
			}
			// A node that has just joined can refuse for a moment; the keys stay on the source.
			for try := 0; ; try++ {
				err = s.Do(ctx, args...).Err()
				if err == nil {
					break
				}
				if try == 40 || !strings.Contains(err.Error(), "CLUSTERDOWN") {
					return fmt.Errorf("slot %d migrate: %w", slot, err)
				}
				if werr := wait(ctx, 100*time.Millisecond); werr != nil {
					return werr
				}
			}
			moved += len(keys)
		}
		if err := d.Do(ctx, "cluster", "setslot", slot, "node", dst.ID).Err(); err != nil {
			return err
		}
		if err := s.Do(ctx, "cluster", "setslot", slot, "node", dst.ID).Err(); err != nil {
			return err
		}
		for _, m := range others {
			if m.ID != src.ID && m.ID != dst.ID {
				c.Admin(m.Port).Do(ctx, "cluster", "setslot", slot, "node", dst.ID)
			}
		}
		if progress != nil && (i%64 == 0 || i == len(slots)-1) {
			progress(i+1, moved)
		}
		if perSecond > 0 {
			due := start.Add(time.Duration(i+1) * time.Second / time.Duration(perSecond))
			if d := time.Until(due); d > 2*time.Millisecond {
				if err := wait(ctx, d); err != nil {
					return err
				}
			}
		}
	}
	return nil
}

// AddShard joins the spare pair as a primary with no slots and its replica.
func (c *Cluster) AddShard(ctx context.Context) (Member, error) {
	sp := c.Spare()
	seed := c.Base()[0]
	for _, p := range sp {
		if err := c.Admin(seed).ClusterMeet(ctx, "127.0.0.1", strconv.Itoa(p)).Err(); err != nil {
			return Member{}, err
		}
	}
	id, err := c.Admin(sp[0]).ClusterMyID(ctx).Result()
	if err != nil {
		return Member{}, err
	}
	for {
		if err = c.Admin(sp[1]).ClusterReplicate(ctx, id).Err(); err == nil {
			// Every primary must know the new one before slots can move to it.
			known := true
			for _, p := range c.Base() {
				out, e := c.Admin(p).ClusterNodes(ctx).Result()
				known = known && e == nil && strings.Contains(out, id) && !strings.Contains(out, "handshake")
			}
			// The newcomer must know every slot owner too, or it refuses the keys.
			for _, p := range sp {
				info, e := c.Admin(p).ClusterInfo(ctx).Result()
				known = known && e == nil && strings.Contains(info, "cluster_state:ok")
			}
			if known {
				return Member{ID: id, Port: sp[0], Primary: true}, nil
			}
		}
		if werr := wait(ctx, 100*time.Millisecond); werr != nil {
			return Member{}, fmt.Errorf("join spare: %v", errors.Join(err, werr))
		}
	}
}

// removeSpare hands the spare's slots back and forgets both spare nodes.
func (c *Cluster) removeSpare(ctx context.Context) error {
	sp := c.Spare()
	ms := c.Members(ctx)
	spare := byPort(ms, sp[0])
	if spare == nil && byPort(ms, sp[1]) == nil {
		return nil
	}
	if spare != nil && spare.SlotCount() > 0 {
		// Each slot goes back to the owner of the original range it falls in.
		var base []Member
		for _, m := range Masters(ms) {
			if m.Port != sp[0] {
				base = append(base, m)
			}
		}
		if len(base) != 3 {
			return errors.New("cannot find the three original primaries")
		}
		to := map[int][]int{}
		for _, r := range spare.Slots {
			for s := r[0]; s <= r[1]; s++ {
				i := 0
				if s >= 5461 {
					i = 1
				}
				if s >= 10923 {
					i = 2
				}
				to[i] = append(to[i], s)
			}
		}
		for i, slots := range to {
			if err := c.Migrate(ctx, slots, *spare, base[i], 0, nil); err != nil {
				return err
			}
		}
	}
	ids := map[string]bool{}
	for _, p := range sp {
		if id, err := c.Admin(p).ClusterMyID(ctx).Result(); err == nil {
			ids[id] = true
		}
	}
	for _, p := range []int{sp[1], sp[0]} {
		c.Admin(p).FlushAll(ctx)
		if err := c.Admin(p).ClusterResetHard(ctx).Err(); err != nil {
			return fmt.Errorf("reset spare: %w", err)
		}
	}
	for _, p := range c.Base() {
		for id := range ids {
			c.Admin(p).ClusterForget(ctx, id)
		}
	}
	return nil
}

// Heal brings the cluster back without losing data where it can: restart what is
// dead, return the spare pair, give every primary one replica.
func (c *Cluster) Heal(ctx context.Context, step func(string)) error {
	for _, p := range c.All() {
		if !c.Alive(p) {
			step(fmt.Sprintf("restart node %d", p))
			if err := c.Start(p); err != nil {
				return err
			}
		}
	}
	if err := c.waitPing(ctx, c.All()); err != nil {
		return err
	}
	if err := c.SetPolicy(ctx, Policy); err != nil {
		return err
	}
	for _, p := range c.All() {
		if err := c.Admin(p).Do(ctx, "acl", "setuser", "repl", "on").Err(); err != nil {
			return err
		}
	}
	var why []string
	for attempt := 0; attempt < 60; attempt++ {
		ok, w := c.Healthy(ctx)
		if ok {
			return nil
		}
		why = w
		ms := c.Members(ctx)
		if byPort(ms, c.Spare()[0]) != nil || byPort(ms, c.Spare()[1]) != nil {
			step("return the spare shard")
			if err := c.removeSpare(ctx); err != nil {
				why = append(why, err.Error())
			}
		} else if masters := Masters(ms); len(masters) == 3 {
			c.balanceReplicas(ctx, ms, masters, step)
		}
		if err := wait(ctx, 500*time.Millisecond); err != nil {
			return err
		}
	}
	return fmt.Errorf("not healthy after healing: %s", strings.Join(why, "; "))
}

func (c *Cluster) balanceReplicas(ctx context.Context, ms, masters []Member, step func(string)) {
	var free []Member
	var bare []Member
	for _, m := range ms {
		if m.Primary && m.SlotCount() == 0 && !m.Fail {
			free = append(free, m)
		}
	}
	for _, m := range masters {
		r := ReplicasOf(ms, m.ID)
		if len(r) == 0 {
			bare = append(bare, m)
		}
		if len(r) > 1 {
			free = append(free, r[1:]...)
		}
	}
	for i := 0; i < len(free) && i < len(bare); i++ {
		step(fmt.Sprintf("make node %d the replica of %d", free[i].Port, bare[i].Port))
		c.Admin(free[i].Port).ClusterReplicate(ctx, bare[i].ID)
	}
}

// startStandalone is a single node outside the cluster, for side-by-side proofs.
func (c *Cluster) startStandalone(port int, dir string, maxmem int, policy string) error {
	os.RemoveAll(dir)
	return c.run(port, dir, []string{"maxmemory " + strconv.Itoa(maxmem), "maxmemory-policy " + policy, "maxmemory-samples 10"})
}
