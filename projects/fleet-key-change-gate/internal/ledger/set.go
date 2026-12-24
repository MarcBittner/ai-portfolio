package ledger

import "sort"

// Span is a range of record numbers, both ends included.
type Span struct {
	From int64 `json:"from"`
	To   int64 `json:"to"`
}

// Set is a sorted list of spans that neither overlap nor touch.
type Set []Span

func (s Set) Has(n int64) bool {
	i := sort.Search(len(s), func(i int) bool { return s[i].To >= n })
	return i < len(s) && s[i].From <= n
}

func (s Set) Count() int64 {
	var n int64
	for _, x := range s {
		n += x.To - x.From + 1
	}
	return n
}

func (s *Set) Add(x Span) {
	if x.To < x.From {
		return
	}
	old := *s
	lo := sort.Search(len(old), func(i int) bool { return old[i].To >= x.From-1 })
	hi := lo
	for hi < len(old) && old[hi].From <= x.To+1 {
		x.From, x.To = min(x.From, old[hi].From), max(x.To, old[hi].To)
		hi++
	}
	out := make(Set, 0, len(old)+1)
	out = append(append(append(out, old[:lo]...), x), old[hi:]...)
	*s = out
}

func (s Set) Minus(o Set) Set {
	var out Set
	for _, x := range s {
		from := x.From
		for _, y := range o {
			if y.To < from {
				continue
			}
			if y.From > x.To {
				break
			}
			if y.From > from {
				out = append(out, Span{from, y.From - 1})
			}
			from = y.To + 1
		}
		if from <= x.To {
			out = append(out, Span{from, x.To})
		}
	}
	return out
}

func (s Set) Within(x Span) Set {
	var out Set
	for _, y := range s {
		if f, t := max(x.From, y.From), min(x.To, y.To); f <= t {
			out = append(out, Span{f, t})
		}
	}
	return out
}
