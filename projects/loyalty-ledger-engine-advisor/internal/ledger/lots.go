package ledger

import "sort"

type Lot struct {
	ID     uint64
	Day    int32
	Expire int32
	Rem    int64
}

type consumption struct {
	lot *Lot
	amt int64
}

// lotBook tracks earned lots; burns drain the soonest-expiring unexpired lot first.
type lotBook struct {
	lots     []*Lot
	byID     map[uint64]*Lot
	consumed map[uint64][]consumption
}

func newLotBook() *lotBook {
	return &lotBook{byID: map[uint64]*Lot{}, consumed: map[uint64][]consumption{}}
}

func (b *lotBook) earn(id uint64, day int32, pts int64) {
	l := &Lot{ID: id, Day: day, Expire: day + ExpiryDays, Rem: pts}
	b.lots = append(b.lots, l)
	b.byID[id] = l
}

func (b *lotBook) available(day int32) int64 {
	var n int64
	for _, l := range b.lots {
		if l.Expire > day {
			n += l.Rem
		}
	}
	return n
}

func (b *lotBook) burn(id uint64, day int32, pts int64) (shortfall int64) {
	order := make([]*Lot, 0, len(b.lots))
	for _, l := range b.lots {
		if l.Expire > day && l.Rem > 0 {
			order = append(order, l)
		}
	}
	sort.SliceStable(order, func(i, j int) bool { return order[i].Expire < order[j].Expire })
	need := pts
	for _, l := range order {
		if need == 0 {
			break
		}
		take := min(l.Rem, need)
		l.Rem -= take
		need -= take
		b.consumed[id] = append(b.consumed[id], consumption{l, take})
	}
	return need
}

func (b *lotBook) unburn(id uint64) {
	for _, c := range b.consumed[id] {
		c.lot.Rem += c.amt
	}
	delete(b.consumed, id)
}

func (b *lotBook) expireDue(day int32) []Lot {
	var out []Lot
	for _, l := range b.lots {
		if l.Expire == day && l.Rem > 0 {
			out = append(out, *l)
		}
	}
	return out
}
