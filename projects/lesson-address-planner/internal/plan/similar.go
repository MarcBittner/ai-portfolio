package plan

import (
	"hash/fnv"
	"math"

	"lessonaddress/internal/lang"
)

// Same says from which overlap two texts count as copies of each other.
const Same = 0.8

const bands, perBand = 20, 4

// shingles are the runs of three words in a text.
func shingles(text string) map[uint64]struct{} {
	w := lang.Words(text)
	out := make(map[uint64]struct{}, len(w))
	for i := range w {
		h := fnv.New64a()
		for _, s := range w[i:min(i+3, len(w))] {
			h.Write([]byte(s))
			h.Write([]byte{0})
		}
		out[h.Sum64()] = struct{}{}
		if i+3 >= len(w) {
			break
		}
	}
	return out
}

// overlap is the number of shared shingles over the number of all shingles.
func overlap(a, b map[uint64]struct{}) float64 {
	if len(a) > len(b) {
		a, b = b, a
	}
	both := 0
	for k := range a {
		if _, ok := b[k]; ok {
			both++
		}
	}
	if all := len(a) + len(b) - both; all > 0 {
		return float64(both) / float64(all)
	}
	return 0
}

func mix(x, seed uint64) uint64 {
	x ^= seed * 0x9E3779B97F4A7C15
	x = (x ^ x>>30) * 0xBF58476D1CE4E5B9
	x = (x ^ x>>27) * 0x94D049BB133111EB
	return x ^ x>>31
}

type sets struct{ parent []int }

func newSets(n int) *sets {
	s := &sets{make([]int, n)}
	for i := range s.parent {
		s.parent[i] = i
	}
	return s
}
func (s *sets) find(i int) int {
	for s.parent[i] != i {
		s.parent[i] = s.parent[s.parent[i]]
		i = s.parent[i]
	}
	return i
}
func (s *sets) join(a, b int) {
	a, b = s.find(a), s.find(b)
	if a > b {
		a, b = b, a
	}
	s.parent[b] = a
}

// copies joins texts that overlap by at least Same. MinHash finds the pairs worth comparing,
// so that a big site does not need every page compared with every other.
func copies(texts []string) *sets {
	s := newSets(len(texts))
	first := map[string]int{}
	var of []int // one text per distinct wording
	for i, t := range texts {
		if t == "" {
			continue
		}
		if j, ok := first[t]; ok {
			s.join(i, j)
			continue
		}
		first[t] = i
		of = append(of, i)
	}
	sh := make([]map[uint64]struct{}, len(texts))
	buckets := map[uint64][]int{}
	for _, i := range of {
		sh[i] = shingles(texts[i])
		var low [bands * perBand]uint64
		for k := range low {
			low[k] = math.MaxUint64
		}
		for x := range sh[i] {
			for k := range low {
				low[k] = min(low[k], mix(x, uint64(k+1)))
			}
		}
		for b := range bands {
			key := uint64(b)
			for _, v := range low[b*perBand : (b+1)*perBand] {
				key = mix(key^v, 99)
			}
			// Comparing with one page of each group in the bucket is enough, for the rest is joined to it.
			done := map[int]bool{}
			for _, j := range buckets[key] {
				if r := s.find(j); r != s.find(i) && !done[r] {
					done[r] = true
					if overlap(sh[i], sh[j]) >= Same {
						s.join(i, j)
					}
				}
			}
			if len(buckets[key]) < 50 {
				buckets[key] = append(buckets[key], i)
			}
		}
	}
	return s
}
