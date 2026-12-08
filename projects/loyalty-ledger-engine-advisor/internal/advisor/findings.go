package advisor

import (
	"fmt"
	"sort"

	"loyaltyledger/internal/ledger"
)

const (
	ClassDrift   = "balance_drift"
	ClassDup     = "duplicate_earn"
	ClassOrphan  = "orphan_reversal"
	ClassMissed  = "missed_expiry"
	ClassTier    = "tier_mismatch"
	MaxMembers   = 10
	MaxPoints    = 5000
	StatusOpen   = "open"
	StatusAppr   = "approved"
	StatusDone   = "applied"
	StatusSplit  = "split"
	maxFactsLine = 600
)

type Patch struct {
	Member uint32
	Field  string
	From   string
	To     string
}

type Blast struct {
	Members     int
	PointsMoved int64
	Entries     int
	Blocked     bool
	Reasons     []string
}

type Finding struct {
	ID       string
	Class    string
	Members  []uint32
	Title    string
	Facts    string
	Entries  []ledger.Entry
	Patches  []Patch
	Points   int64
	Blast    Blast
	Status   string
	Approver string
}

func blast(f *Finding) {
	b := Blast{Members: len(f.Members), PointsMoved: f.Points, Entries: len(f.Entries)}
	if b.Members > MaxMembers {
		b.Blocked = true
		b.Reasons = append(b.Reasons, fmt.Sprintf("touches %d members, limit is %d per change", b.Members, MaxMembers))
	}
	if b.PointsMoved > MaxPoints {
		b.Blocked = true
		b.Reasons = append(b.Reasons, fmt.Sprintf("moves %d points, limit is %d per change", b.PointsMoved, MaxPoints))
	}
	f.Blast = b
}

func num(n int64) string { return fmt.Sprintf("%d", n) }

func analyze(r *ledger.Replay, snap ledger.Snapshot) []*Finding {
	var out []*Finding
	var stale []uint32
	for _, id := range r.IDs() {
		m := r.Members[id]
		s := snap[id]
		if s.Balance != m.Balance {
			d := m.Balance - s.Balance
			f := &Finding{
				ID: fmt.Sprintf("%s-%d", ClassDrift, id), Class: ClassDrift, Members: []uint32{id},
				Title:   "Stored balance disagrees with the ledger",
				Points:  abs(d),
				Patches: []Patch{{id, "balance", num(s.Balance), num(m.Balance)}},
				Facts: fmt.Sprintf("member %d: the stored balance is %d but replaying the ledger gives %d, a difference of %d points. "+
					"Fix: rebuild the stored balance from the ledger (%d to %d); no ledger entry is added.",
					id, s.Balance, m.Balance, abs(d), s.Balance, m.Balance),
			}
			out = append(out, f)
		}
		for _, e := range m.Duplicates {
			first := firstWithKey(r, e)
			fix := ledger.Entry{Day: ledger.AsOf, Kind: ledger.Reverse, Member: id, Points: -e.Points, Ref: e.ID, Key: "fix-dup"}
			out = append(out, &Finding{
				ID: fmt.Sprintf("%s-%d", ClassDup, id), Class: ClassDup, Members: []uint32{id},
				Title:   "The same order was credited twice",
				Entries: []ledger.Entry{fix}, Points: e.Points,
				Patches: []Patch{{id, "balance", num(snap[id].Balance), num(snap[id].Balance - e.Points)}},
				Facts: fmt.Sprintf("member %d: entry %d earned %d points on %s with order key %s, the same key as entry %d (also %d). "+
					"The balance of %d counts both. Fix: append a reverse of entry %d (%d); the balance becomes %d.",
					id, e.ID, e.Points, ledger.DayDate(e.Day), e.Key, first.ID, first.Points, m.Balance, e.ID, -e.Points, m.Balance-e.Points),
			})
		}
		for _, e := range m.Orphans {
			fix := ledger.Entry{Day: ledger.AsOf, Kind: ledger.Void, Member: id, Ref: e.ID, Key: "fix-orphan"}
			out = append(out, &Finding{
				ID: fmt.Sprintf("%s-%d", ClassOrphan, id), Class: ClassOrphan, Members: []uint32{id},
				Title:   "A reversal points at an entry that does not exist",
				Entries: []ledger.Entry{fix}, Points: 0,
				Facts: fmt.Sprintf("member %d: entry %d reverses %d points of entry %d, which is not in the ledger for this member. "+
					"Replay ignores it, so the balance stays %d. Fix: append a void of entry %d so the ledger records that it was reviewed; no points move.",
					id, e.ID, -e.Points, e.Ref, m.Balance, e.ID),
			})
		}
		for _, l := range m.MissedExpiry {
			fix := ledger.Entry{Day: ledger.AsOf, Kind: ledger.Expire, Member: id, Points: -l.Rem, Ref: l.ID, Key: "fix-expiry"}
			out = append(out, &Finding{
				ID: fmt.Sprintf("%s-%d", ClassMissed, id), Class: ClassMissed, Members: []uint32{id},
				Title:   "Points past their expiry date were never expired",
				Entries: []ledger.Entry{fix}, Points: l.Rem,
				Patches: []Patch{{id, "balance", num(snap[id].Balance), num(snap[id].Balance - l.Rem)}},
				Facts: fmt.Sprintf("member %d: entry %d earned %d points on %s and they expired on %s, but no expire entry was posted. "+
					"The balance of %d still counts them. Fix: append an expire entry (%d) for lot %d; the balance becomes %d.",
					id, l.ID, l.Rem, ledger.DayDate(l.Day), ledger.DayDate(l.Expire), m.Balance, -l.Rem, l.ID, m.Balance-l.Rem),
			})
		}
		if s.Tier != m.Tier {
			stale = append(stale, id)
		}
	}
	if len(stale) > 0 {
		out = append(out, tierFinding(fmt.Sprintf("%s-cohort", ClassTier), stale, r, snap))
	}
	for _, f := range out {
		blast(f)
	}
	return out
}

func tierFinding(id string, members []uint32, r *ledger.Replay, snap ledger.Snapshot) *Finding {
	f := &Finding{ID: id, Class: ClassTier, Members: members, Title: "Stored tiers are out of date"}
	for _, m := range members {
		f.Patches = append(f.Patches, Patch{m, "tier", snap[m].Tier, r.Members[m].Tier})
	}
	first := f.Patches[0]
	f.Facts = fmt.Sprintf("%d members have a stored tier that does not match the last 365 days of earning. "+
		"For example member %d is stored as %s but earned %d points, which is %s. "+
		"Fix: rebuild the stored tier for these %d members; no ledger entry is added.",
		len(members), first.Member, first.From, r.Members[first.Member].Earned365, first.To, len(members))
	return f
}

func firstWithKey(r *ledger.Replay, dup ledger.Entry) ledger.Entry {
	ids := make([]uint64, 0)
	for id, e := range r.ByID {
		if e.Member == dup.Member && e.Kind == ledger.Earn && e.Key == dup.Key && id != dup.ID {
			ids = append(ids, id)
		}
	}
	sort.Slice(ids, func(i, j int) bool { return ids[i] < ids[j] })
	return r.ByID[ids[0]]
}

func abs(n int64) int64 {
	if n < 0 {
		return -n
	}
	return n
}
