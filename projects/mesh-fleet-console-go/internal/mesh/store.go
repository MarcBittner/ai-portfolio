package mesh

import (
	"errors"
	"fmt"
	"regexp"
	"sort"
	"sync"
)

type Peer struct {
	ID    string `json:"id"`
	Name  string `json:"name"`
	Site  string `json:"site"`
	IP    string `json:"ip"`
	State string `json:"state"`
}

type Link struct {
	A         string  `json:"a"`
	B         string  `json:"b"`
	LatencyMS int     `json:"latency_ms"`
	LossPct   float64 `json:"loss_pct"`
}

type Event struct {
	Seq  int    `json:"seq"`
	Kind string `json:"kind"`
	Text string `json:"text"`
}

type Network struct {
	mu     sync.Mutex
	peers  []*Peer
	links  []Link
	events []Event
	idem   map[string]idemEntry
	next   int
}

type idemEntry struct {
	fingerprint string
	peer        Peer
}

var (
	ErrInvalid  = errors.New("invalid")
	ErrNotFound = errors.New("not found")
	ErrConflict = errors.New("conflict")
	nameRe      = regexp.MustCompile(`^[a-z][a-z0-9-]{1,30}$`)
	siteRe      = regexp.MustCompile(`^[a-z][a-z0-9-]{1,20}$`)
)

const maxPeers = 40

func New() *Network {
	n := &Network{idem: map[string]idemEntry{}, next: 1}
	seed := []struct{ name, site string }{
		{"hq-gateway", "chicago"}, {"plant-gw", "indianapolis"}, {"lab-edge", "seattle"},
		{"warehouse-gw", "austin"}, {"branch-sf", "sf"},
	}
	for _, s := range seed {
		n.addLocked(s.name, s.site)
	}
	n.links = []Link{
		{"p1", "p2", 12, 0.1}, {"p1", "p3", 48, 0.4}, {"p1", "p4", 31, 0.2},
		{"p2", "p4", 38, 0.3}, {"p3", "p5", 22, 0.1}, {"p4", "p5", 44, 0.6},
	}
	n.events = nil
	n.log("seed", "network created with 5 peers and 6 links")
	return n
}

func (n *Network) log(kind, text string) {
	n.events = append(n.events, Event{Seq: len(n.events) + 1, Kind: kind, Text: text})
}

func (n *Network) addLocked(name, site string) Peer {
	id := fmt.Sprintf("p%d", n.next)
	p := &Peer{ID: id, Name: name, Site: site, IP: fmt.Sprintf("10.64.%d.%d", n.next/250, n.next%250+1), State: "up"}
	n.next++
	n.peers = append(n.peers, p)
	return *p
}

func (n *Network) find(id string) *Peer {
	for _, p := range n.peers {
		if p.ID == id {
			return p
		}
	}
	return nil
}

// AddPeer is idempotent per key: the same key and body returns the first result, a different body is a conflict.
func (n *Network) AddPeer(key, name, site string) (Peer, bool, error) {
	if !nameRe.MatchString(name) || !siteRe.MatchString(site) {
		return Peer{}, false, fmt.Errorf("%w: name and site are 2-31 lowercase letters, digits or dashes, starting with a letter", ErrInvalid)
	}
	n.mu.Lock()
	defer n.mu.Unlock()
	fp := name + "|" + site
	if key != "" {
		if e, ok := n.idem[key]; ok {
			if e.fingerprint != fp {
				return Peer{}, false, fmt.Errorf("%w: Idempotency-Key was already used with a different request", ErrConflict)
			}
			return e.peer, true, nil
		}
	}
	for _, p := range n.peers {
		if p.Name == name {
			return Peer{}, false, fmt.Errorf("%w: peer name %q exists", ErrConflict, name)
		}
	}
	if len(n.peers) >= maxPeers {
		return Peer{}, false, fmt.Errorf("%w: peer limit %d reached", ErrConflict, maxPeers)
	}
	p := n.addLocked(name, site)
	// A new peer is joined to the two lowest-latency-looking neighbours: the first two peers that are up.
	joined := 0
	for _, o := range n.peers {
		if o.ID != p.ID && o.State == "up" && joined < 2 {
			n.links = append(n.links, Link{p.ID, o.ID, 20 + 9*joined + n.next%7, 0.2})
			joined++
		}
	}
	if key != "" {
		n.idem[key] = idemEntry{fp, p}
	}
	n.log("peer.added", fmt.Sprintf("%s (%s) joined at %s with %d links", p.Name, p.Site, p.IP, joined))
	return p, false, nil
}

func (n *Network) SetState(id, state string) (Peer, error) {
	if state != "up" && state != "down" {
		return Peer{}, fmt.Errorf("%w: state must be up or down", ErrInvalid)
	}
	n.mu.Lock()
	defer n.mu.Unlock()
	p := n.find(id)
	if p == nil {
		return Peer{}, ErrNotFound
	}
	if p.State != state {
		p.State = state
		n.log("peer."+state, fmt.Sprintf("%s went %s", p.Name, state))
	}
	return *p, nil
}

type Snapshot struct {
	Peers   []Peer  `json:"peers"`
	Links   []Link  `json:"links"`
	Summary Summary `json:"summary"`
}

type Summary struct {
	Up         int `json:"up"`
	Down       int `json:"down"`
	Partitions int `json:"partitions"`
}

func (n *Network) Snapshot() Snapshot {
	n.mu.Lock()
	defer n.mu.Unlock()
	s := Snapshot{Peers: make([]Peer, 0, len(n.peers)), Links: append([]Link{}, n.links...)}
	for _, p := range n.peers {
		s.Peers = append(s.Peers, *p)
		if p.State == "up" {
			s.Summary.Up++
		} else {
			s.Summary.Down++
		}
	}
	s.Summary.Partitions = n.partitionsLocked()
	return s
}

func (n *Network) Events() []Event {
	n.mu.Lock()
	defer n.mu.Unlock()
	return append([]Event{}, n.events...)
}

func (n *Network) usable(l Link) bool {
	a, b := n.find(l.A), n.find(l.B)
	return a != nil && b != nil && a.State == "up" && b.State == "up"
}

func (n *Network) partitionsLocked() int {
	seen := map[string]bool{}
	count := 0
	for _, p := range n.peers {
		if p.State != "up" || seen[p.ID] {
			continue
		}
		count++
		stack := []string{p.ID}
		seen[p.ID] = true
		for len(stack) > 0 {
			cur := stack[len(stack)-1]
			stack = stack[:len(stack)-1]
			for _, l := range n.links {
				if !n.usable(l) {
					continue
				}
				o := ""
				if l.A == cur {
					o = l.B
				} else if l.B == cur {
					o = l.A
				}
				if o != "" && !seen[o] {
					seen[o] = true
					stack = append(stack, o)
				}
			}
		}
	}
	return count
}

type Route struct {
	Reachable bool     `json:"reachable"`
	Path      []string `json:"path"`
	LatencyMS int      `json:"latency_ms"`
	Why       string   `json:"why"`
}

// Route finds the lowest-latency path over links whose two ends are up.
func (n *Network) Route(from, to string) (Route, error) {
	n.mu.Lock()
	defer n.mu.Unlock()
	a, b := n.find(from), n.find(to)
	if a == nil || b == nil {
		return Route{}, ErrNotFound
	}
	if a.State != "up" || b.State != "up" {
		return Route{Why: "an end of the route is down"}, nil
	}
	dist := map[string]int{from: 0}
	prev := map[string]string{}
	done := map[string]bool{}
	for {
		cur, best := "", -1
		ids := make([]string, 0, len(dist))
		for id := range dist {
			ids = append(ids, id)
		}
		sort.Strings(ids)
		for _, id := range ids {
			if !done[id] && (best < 0 || dist[id] < best) {
				cur, best = id, dist[id]
			}
		}
		if cur == "" {
			break
		}
		done[cur] = true
		for _, l := range n.links {
			if !n.usable(l) {
				continue
			}
			o := ""
			if l.A == cur {
				o = l.B
			} else if l.B == cur {
				o = l.A
			}
			if o == "" || done[o] {
				continue
			}
			if d, ok := dist[o]; !ok || best+l.LatencyMS < d {
				dist[o] = best + l.LatencyMS
				prev[o] = cur
			}
		}
	}
	if _, ok := dist[to]; !ok {
		return Route{Why: "no path of live links connects these peers"}, nil
	}
	path := []string{to}
	for path[0] != from {
		path = append([]string{prev[path[0]]}, path...)
	}
	return Route{Reachable: true, Path: path, LatencyMS: dist[to], Why: fmt.Sprintf("%d hop(s) over live links", len(path)-1)}, nil
}
