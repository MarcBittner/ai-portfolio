package ledger

import "sort"

var tiers = []struct {
	Name string
	Min  int64
}{{"platinum", 15000}, {"gold", 5000}, {"silver", 1000}, {"base", 0}}

func TierFor(earned int64) string {
	for _, t := range tiers {
		if earned >= t.Min {
			return t.Name
		}
	}
	return "base"
}

type MemberState struct {
	ID           uint32
	Balance      int64
	Earned365    int64
	Tier         string
	Overdraft    int64
	Orphans      []Entry
	Duplicates   []Entry
	MissedExpiry []Lot
	Entries      int
}

type Replay struct {
	AsOf    int32
	Members map[uint32]*MemberState
	ByID    map[uint64]Entry
}

func (r *Replay) IDs() []uint32 {
	ids := make([]uint32, 0, len(r.Members))
	for id := range r.Members {
		ids = append(ids, id)
	}
	sort.Slice(ids, func(i, j int) bool { return ids[i] < ids[j] })
	return ids
}

func valid(t Entry, e Entry, reversed map[uint64]bool) bool {
	return t.ID != 0 && t.Member == e.Member && (t.Kind == Earn || t.Kind == Burn) &&
		!reversed[t.ID] && e.Points == -t.Points
}

func Run(entries []Entry, asOf int32) *Replay {
	sorted := append([]Entry(nil), entries...)
	sort.Slice(sorted, func(i, j int) bool { return sorted[i].ID < sorted[j].ID })
	r := &Replay{AsOf: asOf, Members: map[uint32]*MemberState{}, ByID: map[uint64]Entry{}}
	voided := map[uint64]bool{}
	for _, e := range sorted {
		r.ByID[e.ID] = e
		if e.Kind == Void {
			voided[e.Ref] = true
		}
	}
	books := map[uint32]*lotBook{}
	reversed := map[uint64]bool{}
	earns := map[uint32][]Entry{}
	for _, e := range sorted {
		m := r.Members[e.Member]
		if m == nil {
			m = &MemberState{ID: e.Member}
			r.Members[e.Member] = m
			books[e.Member] = newLotBook()
		}
		m.Entries++
		b := books[e.Member]
		switch e.Kind {
		case Earn:
			b.earn(e.ID, e.Day, e.Points)
			m.Balance += e.Points
			earns[e.Member] = append(earns[e.Member], e)
		case Burn:
			m.Overdraft += b.burn(e.ID, e.Day, -e.Points)
			m.Balance += e.Points
		case Expire:
			if l := b.byID[e.Ref]; l != nil {
				l.Rem = max(0, l.Rem+e.Points)
			}
			m.Balance += e.Points
		case Reverse:
			t := r.ByID[e.Ref]
			if !valid(t, e, reversed) {
				if !voided[e.ID] {
					m.Orphans = append(m.Orphans, e)
				}
				continue
			}
			reversed[t.ID] = true
			if t.Kind == Earn {
				if l := b.byID[t.ID]; l != nil {
					l.Rem = max(0, l.Rem+e.Points)
				}
			} else {
				b.unburn(t.ID)
			}
			m.Balance += e.Points
		}
	}
	for id, m := range r.Members {
		seen := map[string]bool{}
		for _, e := range earns[id] {
			if reversed[e.ID] {
				continue
			}
			if e.Key != "" && seen[e.Key] {
				m.Duplicates = append(m.Duplicates, e)
			}
			seen[e.Key] = true
			if e.Day > asOf-ExpiryDays {
				m.Earned365 += e.Points
			}
		}
		for _, l := range books[id].lots {
			if l.Expire <= asOf && l.Rem > 0 {
				m.MissedExpiry = append(m.MissedExpiry, *l)
			}
		}
		m.Tier = TierFor(m.Earned365)
	}
	return r
}
