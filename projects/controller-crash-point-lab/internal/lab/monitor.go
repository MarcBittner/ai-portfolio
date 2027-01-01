package lab

import (
	"fmt"
	"slices"
	"sort"
	"strings"

	"controller-crash-point-lab/api/v1alpha1"
	"controller-crash-point-lab/internal/metal"

	"k8s.io/apimachinery/pkg/types"
)

// monitor watches the true state, which the controller never gets to see: claims as the API server
// holds them and servers as they physically are. It is told of each write that landed.
type monitor struct {
	gateway  *metal.Gateway
	names    []string
	faulty   map[string]bool
	claims   map[string]*v1alpha1.ClaimRef
	clusters map[types.UID]*order
	harms    []Harm
	seen     map[string]bool
	armed    bool // the start has been built; harm counts from here on
}

type order struct {
	name     string
	customer string
	cp, w    int
	deleting bool
	served   bool // has had everything it ordered, so losing some is an outage
}

func (m *monitor) harm(kind HarmKind, key, format string, args ...any) {
	if k := string(kind) + key; m.armed && !m.seen[k] {
		m.seen[k] = true
		m.harms = append(m.harms, Harm{kind, fmt.Sprintf(format, args...)})
	}
}

func (m *monitor) serving(uid types.UID, servers map[string]metal.Server) (cp, w int) {
	for _, n := range m.names {
		c, s := m.claims[n], servers[n]
		if c == nil || c.UID != uid || s.Phase != metal.Running || s.Network != m.clusters[uid].customer {
			continue
		}
		if c.Role == v1alpha1.ControlPlane {
			cp++
		} else {
			w++
		}
	}
	return cp, w
}

// command checks a hardware command that landed, sent while working on the cluster from.
func (m *monitor) command(verb, machine string, from types.UID) {
	c := m.claims[machine]
	if c == nil || c.UID == from {
		return
	}
	owner := m.clusters[c.UID]
	done := map[string]string{"wipe": "wiped", "install": "reinstalled", "attach": "moved to another network"}[verb]
	m.harm(Outage, machine, "%s was %s on behalf of %s while it belonged to %s.", machine, done, m.clusters[from].customer, owner.customer)
}

func (m *monitor) claimed(machine string, now *v1alpha1.ClaimRef) {
	was := m.claims[machine]
	m.claims[machine] = now
	if was != nil && now != nil && was.UID != now.UID {
		m.harm(Double, machine, "%s was booked for %s while %s still held it.", machine, m.clusters[now.UID].customer, m.clusters[was.UID].customer)
	}
}

// look compares the whole state with the rules after every write.
func (m *monitor) look() {
	servers := m.gateway.Servers()
	for _, n := range m.names {
		s := servers[n]
		holders := []string{s.Network}
		if c := m.claims[n]; c != nil {
			holders = append(holders, m.clusters[c.UID].customer)
		}
		for _, h := range holders {
			for _, d := range s.Disk {
				if h != "" && d != h {
					m.harm(Exposed, n, "%s is in %s's hands with %s's data still on its disk.", n, h, d)
				}
			}
		}
	}
	for _, uid := range m.uids() {
		o := m.clusters[uid]
		if o.deleting {
			continue
		}
		cp, w := m.serving(uid, servers)
		switch {
		case cp >= o.cp && w >= o.w:
			o.served = true
		case o.served:
			lost := []string{}
			if cp < o.cp {
				quorum := "the majority holds"
				if cp <= o.cp/2 {
					quorum = "no majority, so its API is down"
				}
				lost = append(lost, fmt.Sprintf("%d of %d control plane servers left, %s", cp, o.cp, quorum))
			}
			if w < o.w {
				lost = append(lost, fmt.Sprintf("%d of %d workers left", w, o.w))
			}
			m.harm(Outage, o.name, "%s was ready and lost a running server: %s.", o.name, strings.Join(lost, "; "))
		}
	}
}

func (m *monitor) uids() []types.UID {
	out := make([]types.UID, 0, len(m.clusters))
	for u := range m.clusters {
		out = append(out, u)
	}
	sort.Slice(out, func(i, j int) bool { return m.clusters[out[i]].name < m.clusters[out[j]].name })
	return out
}

// end checks what is left when the controller has nothing more to do. live holds the clusters that
// the API still has, by UID.
func (m *monitor) end(live map[types.UID]v1alpha1.TenantCluster) {
	servers := m.gateway.Servers()
	free := 0
	held := map[types.UID]int{}
	for _, n := range m.names {
		c, s := m.claims[n], servers[n]
		switch {
		case c == nil && (s.Phase != metal.Clean || s.Network != "" || len(s.Disk) > 0):
			m.harm(Stranded, n, "%s runs for %s, but no cluster holds it. Nobody will stop it or bill it.", n, strings.Join(s.Disk, " and "))
		case c == nil && !m.faulty[n]:
			free++
		case c != nil:
			if _, ok := live[c.UID]; !ok {
				m.harm(Stranded, n, "%s is held by %s, which no longer exists. Nobody can order it again.", n, c.Cluster)
			}
			held[c.UID]++
		}
	}
	for _, uid := range m.uids() {
		o := m.clusters[uid]
		tc, exists := live[uid]
		if o.deleting {
			if exists {
				m.harm(Stuck, o.name, "%s was deleted but never goes away.", o.name)
			}
			continue
		}
		cp, w := m.serving(uid, servers)
		full := cp >= o.cp && w >= o.w
		switch {
		case !full && o.cp+o.w-held[uid] <= free:
			m.harm(Stuck, o.name, "%s never becomes ready, although there are servers for it.", o.name)
		case full && held[uid] > o.cp+o.w:
			m.harm(Stranded, o.name, "%s holds %d servers and ordered %d.", o.name, held[uid], o.cp+o.w)
		}
		if full != (tc.Status.Phase == v1alpha1.Ready) {
			m.harm(Stuck, o.name+"/status", "%s reports %q, which is not true.", o.name, tc.Status.Phase)
		}
	}
}

func (m *monitor) worst() *Harm {
	if len(m.harms) == 0 {
		return nil
	}
	h := slices.MinFunc(m.harms, func(a, b Harm) int { return severity[a.Kind] - severity[b.Kind] })
	return &h
}
