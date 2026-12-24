// Package ledger knows, from record numbers alone, which evidence arrived, came late, is missing or is lost.
package ledger

import (
	"sort"
	"time"
)

// LateAfter is how old a record may be when its sensor sends it before it counts as late.
const LateAfter = 6 * time.Second

type Key struct{ Sensor, Stream string }

// Stream is what is known about one log of one sensor. Its records are numbered from 1.
type Stream struct {
	Received   Set   `json:"received"`
	Declared   Set   `json:"declared"`
	Head       int64 `json:"head"`
	Late       int64 `json:"late"`
	Duplicates int64 `json:"duplicates"`
}

// Receive adds records and reports which of them were new.
func (s *Stream) Receive(seqs []int64) []int64 {
	var fresh []int64
	for _, n := range seqs {
		if s.Received.Has(n) {
			s.Duplicates++
			continue
		}
		s.Received.Add(Span{n, n})
		s.Head = max(s.Head, n)
		fresh = append(fresh, n)
	}
	return fresh
}

func (s *Stream) DeclareLost(x Span) { s.Declared.Add(x); s.Head = max(s.Head, x.To) }
func (s *Stream) SetHead(n int64)    { s.Head = max(s.Head, n) }

// last is the highest number that arrived or was declared lost.
func (s *Stream) last() int64 {
	var n int64
	if l := len(s.Received); l > 0 {
		n = s.Received[l-1].To
	}
	if l := len(s.Declared); l > 0 {
		n = max(n, s.Declared[l-1].To)
	}
	return n
}

// LostRecords leaves out what arrived after all.
func (s *Stream) LostRecords() Set { return s.Declared.Minus(s.Received) }

func (s *Stream) Missing() Set {
	if s.Head == 0 {
		return nil
	}
	return Set{{1, s.Head}}.Minus(s.Received).Minus(s.Declared)
}

type Record struct {
	Stream string
	Seq    int64
	At     time.Time
}

// Lost is a range a sensor says it dropped because its spool was full.
type Lost struct {
	Stream string `json:"stream"`
	Span
	FromTime time.Time `json:"from_time"`
	ToTime   time.Time `json:"to_time"`
}

type Batch struct {
	Sensor  string
	SentAt  time.Time
	Records []Record
	Heads   map[string]int64
	Lost    []Lost
}

const (
	Open         = "open"
	Draining     = "draining"
	LateComplete = "late, complete"
	WithLoss     = "lost"
)

type Gap struct {
	ID          int64     `json:"id"`
	Sensor      string    `json:"sensor"`
	Stream      string    `json:"stream"`
	State       string    `json:"state"`
	From        int64     `json:"from"`
	To          int64     `json:"to"` // 0 while nobody knows how far the sensor got
	OpenedAt    time.Time `json:"opened_at"`
	FromTime    time.Time `json:"from_time"`
	ClosedAt    time.Time `json:"closed_at,omitzero"`
	LateRecords int64     `json:"late_records"`
	LostRecords int64     `json:"lost_records"`
	Lost        []Lost    `json:"lost,omitempty"`
}

func (g Gap) Closed() bool { return g.State == LateComplete || g.State == WithLoss }

// Contact is when a sensor was last heard, by the gateway's clock.
type Contact struct {
	Last    time.Time     `json:"last"`
	Newest  time.Time     `json:"newest"` // time of its newest record, corrected for its clock error
	Silence time.Duration `json:"silence"`
	// Next is a shorter silence that starts with the next batch.
	Next time.Duration `json:"next,omitempty"`
}

// Book is the ledger of the whole fleet. It is not safe for concurrent use.
type Book struct {
	Streams  map[Key]*Stream
	Contacts map[string]*Contact
	Gaps     []*Gap
	nextID   int64
}

func NewBook() *Book {
	return &Book{Streams: map[Key]*Stream{}, Contacts: map[string]*Contact{}}
}

// Restore puts back a stored gap.
func (b *Book) Restore(g Gap) {
	b.Gaps = append(b.Gaps, &g)
	b.nextID = max(b.nextID, g.ID)
}

// Expect sets how long a sensor may be silent before its evidence counts as missing. A shorter time
// counts from the next batch on, because the silence until then was allowed.
func (b *Book) Expect(sensor string, silence time.Duration) {
	c := b.contact(sensor)
	if silence < c.Silence && !c.Last.IsZero() {
		c.Next = silence
		return
	}
	c.Silence, c.Next = silence, 0
}

func (b *Book) contact(sensor string) *Contact {
	c := b.Contacts[sensor]
	if c == nil {
		c = &Contact{}
		b.Contacts[sensor] = c
	}
	return c
}

func (b *Book) open(k Key) *Gap {
	for i := len(b.Gaps) - 1; i >= 0; i-- {
		if g := b.Gaps[i]; g.Sensor == k.Sensor && g.Stream == k.Stream && !g.Closed() {
			return g
		}
	}
	return nil
}

func (b *Book) add(k Key, now time.Time, from, to int64, fromTime time.Time) *Gap {
	b.nextID++
	g := &Gap{ID: b.nextID, Sensor: k.Sensor, Stream: k.Stream, State: Open, From: from, To: to, OpenedAt: now, FromTime: fromTime}
	b.Gaps = append(b.Gaps, g)
	return g
}

// Tick opens a gap for every sensor that has been silent for too long, and returns the new ones.
func (b *Book) Tick(now time.Time) []*Gap {
	var opened []*Gap
	for k, s := range b.Streams {
		c := b.contact(k.Sensor)
		if c.Last.IsZero() || now.Sub(c.Last) <= c.Silence || b.open(k) != nil {
			continue
		}
		opened = append(opened, b.add(k, now, s.Head+1, 0, c.Newest))
	}
	return opened
}

// Accept books one batch and returns the gaps it changed.
func (b *Book) Accept(now time.Time, in Batch) []*Gap {
	// The sensor's clock may be wrong. Its own send time shows by how much.
	fix := now.Sub(in.SentAt)
	c := b.contact(in.Sensor)
	c.Last = now
	if c.Next > 0 {
		c.Silence, c.Next = c.Next, 0
	}

	seqs, late := map[string][]int64{}, map[string][]int64{}
	for _, r := range in.Records {
		seqs[r.Stream] = append(seqs[r.Stream], r.Seq)
		if in.SentAt.Sub(r.At) > LateAfter {
			late[r.Stream] = append(late[r.Stream], r.Seq)
		}
		if at := r.At.Add(fix); at.After(c.Newest) {
			c.Newest = at
		}
	}
	streams := map[string]bool{}
	for name := range seqs {
		streams[name] = true
	}
	for name := range in.Heads {
		streams[name] = true
	}
	for _, l := range in.Lost {
		streams[l.Stream] = true
	}
	names := make([]string, 0, len(streams))
	for name := range streams {
		names = append(names, name)
	}
	sort.Strings(names)

	var changed []*Gap
	for _, name := range names {
		k := Key{in.Sensor, name}
		s := b.Streams[k]
		if s == nil {
			s = &Stream{}
			b.Streams[k] = s
		}
		var fresh Set
		for _, n := range s.Receive(seqs[name]) {
			fresh.Add(Span{n, n})
		}
		var newLoss []Lost
		for _, l := range in.Lost {
			if l.Stream != name {
				continue
			}
			for _, x := range (Set{l.Span}).Minus(s.Declared).Minus(s.Received) {
				newLoss = append(newLoss, Lost{name, x, l.FromTime.Add(fix), l.ToTime.Add(fix)})
			}
			s.DeclareLost(l.Span)
		}
		s.SetHead(in.Heads[name])

		g := b.open(k)
		missing := s.Missing()
		if g == nil && len(newLoss) > 0 {
			g = b.add(k, now, newLoss[0].From, newLoss[len(newLoss)-1].To, newLoss[0].FromTime)
		}
		// A hole is a number missing below one that arrived. What lies above is still on its way.
		if holes := missing.Within(Span{1, s.last()}); g == nil && len(holes) > 0 {
			g = b.add(k, now, holes[0].From, holes[len(holes)-1].To, c.Newest)
		}
		var lateNow int64
		for _, n := range late[name] {
			if fresh.Has(n) {
				s.Late++
				if g != nil && n >= g.From && (g.To == 0 || n <= g.To) {
					lateNow++
				}
			}
		}
		if g == nil {
			continue
		}
		if g.To == 0 {
			g.To = max(s.Head, g.From)
		}
		g.State = Draining
		g.LateRecords += lateNow
		for _, l := range newLoss {
			g.Lost = append(g.Lost, l)
			g.LostRecords += l.To - l.From + 1
			g.To = max(g.To, l.To)
		}
		if len(missing.Within(Span{g.From, g.To})) == 0 {
			g.State, g.ClosedAt = LateComplete, now
			if g.LostRecords > 0 {
				g.State = WithLoss
			}
		}
		changed = append(changed, g)
	}
	return changed
}

// Delay is the age of the newest record that arrived from a sensor.
func (b *Book) Delay(sensor string, now time.Time) time.Duration {
	c := b.Contacts[sensor]
	if c == nil || c.Newest.IsZero() {
		return 0
	}
	return max(0, now.Sub(c.Newest))
}
