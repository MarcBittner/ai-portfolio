package main

import (
	"fmt"
	"slices"
	"strings"
)

type Node struct {
	Name  string `json:"name"`
	Zone  string `json:"zone"`
	Size  string `json:"size"`
	Role  string `json:"role"`
	State string `json:"state"`
	GTID  int    `json:"gtid"`
}

// Observed is what exists in the cloud, as opposed to what the caller asked for.
type Observed struct {
	Network             bool     `json:"network"`
	StorageGB           int      `json:"storage_gb"`
	BackupRetentionDays int      `json:"backup_retention_days"`
	AllowedCIDRs        []string `json:"allowed_cidrs"`
	Nodes               []*Node  `json:"nodes"`
}

type Event struct {
	Step      int    `json:"step"`
	Condition string `json:"condition"`
	Message   string `json:"message"`
}

type Service struct {
	ID         string   `json:"id"`
	Spec       Spec     `json:"spec"`
	Generation int      `json:"generation"`
	Observed   Observed `json:"observed"`
	Condition  string   `json:"condition"`
	Endpoint   string   `json:"endpoint,omitempty"`
	// Acked is the last transaction a client was told had committed.
	Acked      int     `json:"acknowledged_gtid"`
	Lost       int     `json:"lost_transactions"`
	Deleting   bool    `json:"deleting"`
	NoCapacity bool    `json:"no_capacity"`
	Events     []Event `json:"-"`
	step       int
	nextNode   int
}

const writesPerStep, asyncLag = 40, 12

func (s *Service) primary() *Node {
	for _, n := range s.Observed.Nodes {
		if n.Role == "primary" {
			return n
		}
	}
	return nil
}

// traffic moves simulated writes forward. Semi-synchronous replication means one
// standby holds every acknowledged transaction; the others may trail.
func (s *Service) traffic() {
	p := s.primary()
	if p == nil || p.State != "ready" {
		return
	}
	p.GTID += writesPerStep
	s.Acked = p.GTID
	semiSync := true
	for _, n := range s.Observed.Nodes {
		if n.Role != "replica" || n.State != "ready" {
			continue
		}
		if semiSync {
			n.GTID, semiSync = p.GTID, false
		} else {
			n.GTID = p.GTID - asyncLag
		}
	}
}

func (s *Service) mostCaughtUp() *Node {
	var best *Node
	for _, n := range s.Observed.Nodes {
		if n.Role == "replica" && n.State == "ready" && (best == nil || n.GTID > best.GTID) {
			best = n
		}
	}
	return best
}

func (s *Service) remove(n *Node) {
	s.Observed.Nodes = slices.DeleteFunc(s.Observed.Nodes, func(x *Node) bool { return x == n })
}

func (s *Service) emit(condition, format string, a ...any) Event {
	s.step++
	s.Condition = condition
	e := Event{s.step, condition, fmt.Sprintf(format, a...)}
	s.Events = append(s.Events, e)
	if len(s.Events) > 100 {
		s.Events = s.Events[len(s.Events)-100:]
	}
	return e
}

// Reconcile takes at most one action that brings the cloud closer to the spec.
// done is true when there was nothing to do.
func (s *Service) Reconcile() (e Event, done bool) {
	s.traffic()
	o, want := &s.Observed, s.Spec

	if s.Deleting {
		switch {
		case o.Network && len(o.Nodes) > 0 && s.Condition != "Deleting":
			return s.emit("Deleting", "final backup taken at GTID %s", gtid(s.Acked)), false
		case len(o.Nodes) > 0:
			n := o.Nodes[len(o.Nodes)-1]
			s.remove(n)
			return s.emit("Deleting", "removed node %s and its disk", n.Name), false
		case o.Network:
			o.Network, s.Endpoint = false, ""
			return s.emit("Deleted", "terraform destroy: network rules and node pool removed; the final backup is kept"), false
		}
		return Event{}, true
	}

	if !o.Network {
		o.Network, o.BackupRetentionDays, o.StorageGB = true, want.BackupRetentionDays, want.StorageGB
		o.AllowedCIDRs = slices.Clone(want.AllowedCIDRs)
		return s.emit("Provisioning", "terraform apply in %s %s: node pool, firewall and backup bucket (%d days)", want.Cloud, want.Region, want.BackupRetentionDays), false
	}

	p := s.primary()
	if p != nil && p.State == "failed" {
		if c := s.mostCaughtUp(); c != nil {
			s.Lost += max(0, s.Acked-c.GTID)
			s.remove(p)
			c.Role = "primary"
			return s.emit("Degraded", "promoted %s (GTID %s, the most caught-up standby); acknowledged writes lost: %d; endpoint moved to it", c.Name, gtid(c.GTID), max(0, s.Acked-c.GTID)), false
		}
		s.remove(p)
		return s.emit("Degraded", "no standby to promote: a new primary must be restored from the last backup, so writes since then are at risk"), false
	}

	if len(o.Nodes) < want.Replicas || p == nil {
		for _, n := range o.Nodes {
			if n.State != "ready" {
				return s.advance(n), false
			}
		}
		if s.NoCapacity {
			return s.emit("Blocked", "%s %s has no %s capacity; nothing was changed, the controller will retry", want.Cloud, want.Region, sizes[want.Size].machine(want.Cloud)), false
		}
		s.nextNode++
		role := "replica"
		if p == nil {
			role = "primary"
		}
		n := &Node{Name: fmt.Sprintf("%s-%d", want.Name, s.nextNode-1), Zone: s.freeZone(), Size: want.Size, Role: role, State: "provisioning"}
		o.Nodes = append(o.Nodes, n)
		return s.emit("Provisioning", "creating %s %s in zone %s (%s)", n.Role, n.Name, n.Zone, sizes[n.Size].machine(want.Cloud)), false
	}
	for _, n := range o.Nodes {
		if n.State != "ready" {
			return s.advance(n), false
		}
	}
	if len(o.Nodes) > want.Replicas {
		n := o.Nodes[len(o.Nodes)-1]
		if n.Role == "primary" {
			n = o.Nodes[len(o.Nodes)-2]
		}
		s.remove(n)
		return s.emit("Updating", "removed standby %s", n.Name), false
	}
	for _, n := range o.Nodes {
		if n.Size != want.Size && n.Role == "replica" {
			if s.NoCapacity {
				return s.emit("Blocked", "%s %s has no %s capacity; %s keeps its old size", want.Cloud, want.Region, sizes[want.Size].machine(want.Cloud), n.Name), false
			}
			n.Size, n.State = want.Size, "syncing"
			return s.emit("Updating", "resized standby %s to %s; it rejoins before the next node is touched", n.Name, want.Size), false
		}
	}
	if p.Size != want.Size {
		if c := s.mostCaughtUp(); c != nil {
			c.GTID, c.Role, p.Role = p.GTID, "primary", "replica"
			return s.emit("Updating", "planned switchover to %s after it caught up, so %s can be resized as a standby", c.Name, p.Name), false
		}
		p.Size = want.Size
		return s.emit("Updating", "resized %s in place; a single node is offline while this happens", p.Name), false
	}
	if o.StorageGB < want.StorageGB {
		o.StorageGB = want.StorageGB
		return s.emit("Updating", "grew every data volume claim to %d GB without a restart", want.StorageGB), false
	}
	if o.BackupRetentionDays != want.BackupRetentionDays {
		had := o.BackupRetentionDays
		o.BackupRetentionDays = want.BackupRetentionDays
		return s.emit("Updating", "drift: backup retention in the cloud was set to %d, the spec says %d days; terraform apply put it back", had, want.BackupRetentionDays), false
	}
	if !slices.Equal(o.AllowedCIDRs, want.AllowedCIDRs) {
		had := strings.Join(o.AllowedCIDRs, ", ")
		o.AllowedCIDRs = slices.Clone(want.AllowedCIDRs)
		return s.emit("Updating", "drift: firewall allowed %s; restored to %s", had, strings.Join(want.AllowedCIDRs, ", ")), false
	}
	if s.Condition != "Ready" {
		s.Endpoint = fmt.Sprintf("%s.%s.%s.db.example:3306", want.Name, want.Region, want.Cloud)
		return s.emit("Ready", "serving on %s with %d node(s)", s.Endpoint, len(o.Nodes)), false
	}
	return Event{}, true
}

// advance moves one new or resized node a single state towards ready.
func (s *Service) advance(n *Node) Event {
	if n.State == "provisioning" && n.Role == "replica" {
		n.State = "syncing"
		return s.emit("Provisioning", "%s restored the latest backup and is replaying the binary log", n.Name)
	}
	n.State = "ready"
	if p := s.primary(); p != nil {
		n.GTID = p.GTID
	}
	return s.emit("Provisioning", "%s is ready at GTID %s", n.Name, gtid(n.GTID))
}

func (s *Service) freeZone() string {
	used := map[string]int{}
	for _, n := range s.Observed.Nodes {
		used[n.Zone]++
	}
	best := ""
	for _, z := range zones(s.Spec.Cloud, s.Spec.Region) {
		if best == "" || used[z] < used[best] {
			best = z
		}
	}
	return best
}

// Settle reconciles until nothing changes or the controller is blocked.
func (s *Service) Settle() []Event {
	out := []Event{}
	for range 60 {
		e, done := s.Reconcile()
		if done {
			break
		}
		out = append(out, e)
		if e.Condition == "Blocked" {
			break
		}
	}
	return out
}

// Fault simulates something going wrong outside the controller.
func (s *Service) Fault(kind string) (Event, error) {
	switch kind {
	case "kill_primary":
		p := s.primary()
		if p == nil || p.State != "ready" {
			return Event{}, fmt.Errorf("there is no healthy primary to kill")
		}
		s.traffic()
		p.State = "failed"
		return s.emit("Degraded", "fault: primary %s stopped answering", p.Name), nil
	case "edit_backup":
		if !s.Observed.Network {
			return Event{}, fmt.Errorf("nothing has been provisioned yet")
		}
		s.Observed.BackupRetentionDays = 1
		return s.emit("Degraded", "fault: someone set backup retention to 1 day in the cloud console"), nil
	case "no_capacity":
		s.NoCapacity = true
		return s.emit(s.Condition, "fault: the region stopped handing out machines"), nil
	case "restore_capacity":
		s.NoCapacity = false
		return s.emit(s.Condition, "capacity is available again"), nil
	}
	return Event{}, fmt.Errorf("unknown fault %q", kind)
}

// gtid formats a sequence number as domain-server-sequence.
func gtid(seq int) string { return fmt.Sprintf("0-1-%d", seq) }
