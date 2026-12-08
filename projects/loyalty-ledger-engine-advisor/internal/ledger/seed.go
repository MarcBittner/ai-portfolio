package ledger

import (
	"fmt"
	"math/rand"
	"sort"
)

type Snap struct {
	Balance int64
	Tier    string
}

type Snapshot map[uint32]Snap

const (
	MemberDrift   = 2104
	MemberDup     = 2211
	MemberOrphan  = 2318
	MemberMissed  = 2425
	StaleTierSize = 12
	bulkMembers   = 140
	tmpBase       = uint64(1) << 40
)

// Seed writes the synthetic program into the store and returns the stored
// per-member projection, with the projection defects injected.
func Seed(s *Store) (Snapshot, error) {
	rng := rand.New(rand.NewSource(7))
	var pend []Entry
	tmp := tmpBase
	add := func(day int32, k Kind, member uint32, pts int64, ref uint64, key string) uint64 {
		tmp++
		pend = append(pend, Entry{ID: tmp, Day: day, Kind: k, Member: member, Points: pts, Ref: ref, Key: key})
		return tmp
	}

	for i := 1; i <= bulkMembers; i++ {
		m := uint32(1000 + i)
		book := newLotBook()
		n := 0
		for day := int32(0); day <= AsOf; day++ {
			if rng.Float64() < 0.04 {
				pts := int64(50 * (1 + rng.Intn(12)))
				n++
				id := add(day, Earn, m, pts, 0, fmt.Sprintf("ord-%d-%d", m, n))
				book.earn(id, day, pts)
			}
			if rng.Float64() < 0.015 {
				if av := book.available(day); av >= 200 {
					amt := int64(100 * (1 + rng.Intn(int(min(av/100, 5)))))
					id := add(day, Burn, m, -amt, 0, "")
					book.burn(id, day, amt)
				}
			}
			for _, l := range book.expireDue(day) {
				add(day, Expire, m, -l.Rem, l.ID, "")
				book.byID[l.ID].Rem = 0
			}
		}
	}

	// Seeded problems.
	a := add(100, Earn, MemberDrift, 1200, 0, "ord-2104-1")
	add(300, Earn, MemberDrift, 800, 0, "ord-2104-2")
	add(350, Burn, MemberDrift, -500, 0, "")
	add(465, Expire, MemberDrift, -700, a, "")

	add(480, Earn, MemberDup, 800, 0, "ord-2211-77")
	add(480, Earn, MemberDup, 800, 0, "ord-2211-77")
	add(500, Earn, MemberDup, 300, 0, "ord-2211-80")

	add(400, Earn, MemberOrphan, 1500, 0, "ord-2318-1")
	add(510, Reverse, MemberOrphan, -500, 9999999, "")

	add(120, Earn, MemberMissed, 600, 0, "ord-2425-1")
	add(400, Earn, MemberMissed, 700, 0, "ord-2425-2")

	// Legitimate look-alikes the advisor must leave alone.
	e := add(450, Earn, 3101, 900, 0, "ord-3101-1")
	add(455, Reverse, 3101, -900, e, "")
	add(500, Earn, 3102, 400, 0, "ord-3102-1")
	add(500, Earn, 3102, 400, 0, "ord-3102-2")
	add(176, Earn, 3103, 1000, 0, "ord-3103-1")
	add(300, Earn, 3104, 6000, 0, "ord-3104-1")
	add(520, Burn, 3104, -5800, 0, "")
	add(400, Earn, 3105, 1000, 0, "ord-3105-1")
	b := add(450, Burn, 3105, -400, 0, "")
	add(452, Reverse, 3105, 400, b, "")

	sort.SliceStable(pend, func(i, j int) bool {
		if pend[i].Day != pend[j].Day {
			return pend[i].Day < pend[j].Day
		}
		if pend[i].Member != pend[j].Member {
			return pend[i].Member < pend[j].Member
		}
		return pend[i].ID < pend[j].ID
	})
	idmap := map[uint64]uint64{}
	for i := range pend {
		idmap[pend[i].ID] = uint64(i + 1)
	}
	for i := range pend {
		pend[i].ID = uint64(i + 1)
		if nid, ok := idmap[pend[i].Ref]; ok {
			pend[i].Ref = nid
		}
		if _, err := s.Append(pend[i]); err != nil {
			return nil, err
		}
	}

	all, err := s.Scan()
	if err != nil {
		return nil, err
	}
	r := Run(all, AsOf)
	snap := Snapshot{}
	for id, m := range r.Members {
		snap[id] = Snap{m.Balance, m.Tier}
	}
	d := snap[MemberDrift]
	d.Balance += 300
	snap[MemberDrift] = d

	stale := 0
	for _, id := range r.IDs() {
		if id > 1000+bulkMembers || stale == StaleTierSize {
			continue
		}
		if t := snap[id].Tier; t != "base" {
			snap[id] = Snap{snap[id].Balance, lowerTier(t)}
			stale++
		}
	}
	return snap, nil
}

func lowerTier(t string) string {
	for i, x := range tiers {
		if x.Name == t && i+1 < len(tiers) {
			return tiers[i+1].Name
		}
	}
	return t
}
