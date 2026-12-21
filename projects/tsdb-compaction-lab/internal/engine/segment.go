package engine

import (
	"encoding/binary"
	"math"
	"sort"
)

type Point struct {
	TS int64
	V  float64
}

// column holds one series inside an immutable segment: delta-of-timestamp
// varints and XOR-of-previous-value varints, so steady series shrink to ~2 bytes a point.
type column struct {
	n    int
	data []byte
}

type Segment struct {
	ID         int
	Level      int
	MinT, MaxT int64
	cols       map[string]column
	points     int
	bytes      int
}

func encode(pts []Point) column {
	buf := make([]byte, 0, len(pts)*3)
	var tmp [binary.MaxVarintLen64]byte
	var prevT int64
	var prevV uint64
	for i, p := range pts {
		d := p.TS
		if i > 0 {
			d = p.TS - prevT
		}
		n := binary.PutVarint(tmp[:], d)
		buf = append(buf, tmp[:n]...)
		bits := math.Float64bits(p.V)
		n = binary.PutUvarint(tmp[:], bits^prevV)
		buf = append(buf, tmp[:n]...)
		prevT, prevV = p.TS, bits
	}
	return column{n: len(pts), data: buf}
}

func (c column) decode() []Point {
	out := make([]Point, 0, c.n)
	var t int64
	var v uint64
	b := c.data
	for i := 0; i < c.n; i++ {
		d, n := binary.Varint(b)
		b = b[n:]
		x, n := binary.Uvarint(b)
		b = b[n:]
		if i == 0 {
			t = d
		} else {
			t += d
		}
		v ^= x
		out = append(out, Point{TS: t, V: math.Float64frombits(v)})
	}
	return out
}

func newSegment(id, level int, data map[string][]Point) *Segment {
	s := &Segment{ID: id, Level: level, cols: map[string]column{}, MinT: math.MaxInt64, MaxT: math.MinInt64}
	for name, pts := range data {
		if len(pts) == 0 {
			continue
		}
		c := encode(pts)
		s.cols[name] = c
		s.points += len(pts)
		s.bytes += len(c.data)
		if pts[0].TS < s.MinT {
			s.MinT = pts[0].TS
		}
		if pts[len(pts)-1].TS > s.MaxT {
			s.MaxT = pts[len(pts)-1].TS
		}
	}
	return s
}

func (s *Segment) overlaps(from, to int64) bool { return s.MaxT >= from && s.MinT <= to }

func (s *Segment) read(series string, from, to int64) []Point {
	c, ok := s.cols[series]
	if !ok {
		return nil
	}
	all := c.decode()
	lo := sort.Search(len(all), func(i int) bool { return all[i].TS >= from })
	hi := sort.Search(len(all), func(i int) bool { return all[i].TS > to })
	return all[lo:hi]
}

// mergeSorted combines runs ordered oldest to newest; on equal timestamps the newest run wins.
func mergeSorted(runs ...[]Point) []Point {
	var all []Point
	for _, r := range runs {
		all = append(all, r...)
	}
	sort.SliceStable(all, func(i, j int) bool { return all[i].TS < all[j].TS })
	out := all[:0]
	for _, p := range all {
		if n := len(out); n > 0 && out[n-1].TS == p.TS {
			out[n-1] = p
			continue
		}
		out = append(out, p)
	}
	return out
}
