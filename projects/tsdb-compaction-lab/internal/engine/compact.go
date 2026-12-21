package engine

import "time"

type CompactResult struct {
	Merged     int   `json:"segments_merged"`
	Produced   int   `json:"segments_produced"`
	PointsIn   int   `json:"points_in"`
	PointsOut  int   `json:"points_out"`
	Deduped    int   `json:"deduped"`
	Dropped    int   `json:"dropped_retention"`
	BytesIn    int   `json:"bytes_in"`
	BytesOut   int   `json:"bytes_out"`
	Micros     int64 `json:"micros"`
	LockMicros int64 `json:"write_lock_held_micros"`
}

// Compact merges every segment at the lowest level that has reached the fanout
// into one segment of the next level, newest write winning, and drops points
// older than the retention window.
func (e *Engine) Compact(force bool) CompactResult {
	t0 := time.Now()
	var res CompactResult
	coarse := e.Modes().CoarseLock

	e.mu.Lock()
	lockStart := time.Now()
	level, ok := e.pickLevelLocked(force)
	if !ok {
		e.mu.Unlock()
		return res
	}
	var picked []*Segment
	for _, s := range e.segs {
		if s.Level == level {
			picked = append(picked, s)
		}
	}
	cutoff := int64(-1 << 62)
	if e.opts.RetentionSecs > 0 {
		cutoff = e.maxT - e.opts.RetentionSecs
	}
	id := e.nextID
	e.nextID++
	if !coarse {
		e.mu.Unlock()
		res.LockMicros = time.Since(lockStart).Microseconds()
	}

	merged, in, out, dd, dr := mergeSegments(picked, cutoff)
	seg := newSegment(id, level+1, merged)

	if !coarse {
		e.mu.Lock()
		lockStart = time.Now()
	}
	pickedSet := map[int]bool{}
	for _, s := range picked {
		pickedSet[s.ID] = true
		res.BytesIn += s.bytes
	}
	next := make([]*Segment, 0, len(e.segs))
	for _, s := range e.segs {
		if !pickedSet[s.ID] {
			next = append(next, s)
		}
	}
	if seg.points > 0 {
		next = append(next, seg)
		res.Produced = 1
		res.BytesOut = seg.bytes
	}
	e.segs = next
	e.stats.Compactions++
	e.stats.CompactedBytes += int64(seg.bytes)
	e.stats.Dropped += int64(dr)
	e.stats.Deduped += int64(dd)
	e.mu.Unlock()
	if coarse {
		res.LockMicros = time.Since(lockStart).Microseconds()
	} else {
		res.LockMicros += time.Since(lockStart).Microseconds()
	}
	res.Merged, res.PointsIn, res.PointsOut, res.Deduped, res.Dropped = len(picked), in, out, dd, dr
	res.Micros = time.Since(t0).Microseconds()
	return res
}

func (e *Engine) pickLevelLocked(force bool) (int, bool) {
	counts := map[int]int{}
	for _, s := range e.segs {
		counts[s.Level]++
	}
	for lvl := 0; lvl < 8; lvl++ {
		if c := counts[lvl]; c >= e.opts.Fanout || (force && c >= 2) {
			return lvl, true
		}
	}
	return 0, false
}

func mergeSegments(segs []*Segment, cutoff int64) (map[string][]Point, int, int, int, int) {
	names := map[string]bool{}
	for _, s := range segs {
		for n := range s.cols {
			names[n] = true
		}
	}
	out := map[string][]Point{}
	var in, kept, dd, dr int
	for n := range names {
		var runs [][]Point
		for _, s := range segs {
			if c, ok := s.cols[n]; ok {
				r := c.decode()
				in += len(r)
				runs = append(runs, r)
			}
		}
		m := mergeSorted(runs...)
		var live []Point
		for _, p := range m {
			if p.TS < cutoff {
				dr++
				continue
			}
			live = append(live, p)
		}
		out[n] = live
		kept += len(live)
	}
	dd = in - kept - dr
	return out, in, kept, dd, dr
}
