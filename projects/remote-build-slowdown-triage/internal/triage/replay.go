package triage

import (
	"container/heap"
	"errors"
	"slices"

	"remote-build-slowdown-triage/internal/execlog"
)

// graph links each action to the actions that wrote its inputs.
type graph struct {
	deps, kids [][]int
	order      []int // topological
	rank       []int // place in the order the build started them
	producer   map[string]int
	limit      int // most executions Bazel had in flight at once
}

func newGraph(spawns []*execlog.Spawn) (*graph, error) {
	n := len(spawns)
	g := &graph{deps: make([][]int, n), kids: make([][]int, n), rank: make([]int, n), producer: map[string]int{}}
	for i, s := range spawns {
		for p := range s.Outputs {
			g.producer[p] = i
		}
		for _, p := range s.Listed {
			if _, ok := g.producer[p]; !ok {
				g.producer[p] = i
			}
		}
	}
	for i, s := range spawns {
		seen := map[int]bool{}
		for p := range s.Inputs {
			if j, ok := g.producer[p]; ok && j != i && !seen[j] {
				seen[j] = true
				g.deps[i] = append(g.deps[i], j)
				g.kids[j] = append(g.kids[j], i)
			}
		}
		slices.Sort(g.deps[i])
	}
	left := make([]int, n)
	for i := range spawns {
		left[i] = len(g.deps[i])
		if left[i] == 0 {
			g.order = append(g.order, i)
		}
	}
	for k := 0; k < len(g.order); k++ {
		for _, c := range g.kids[g.order[k]] {
			if left[c]--; left[c] == 0 {
				g.order = append(g.order, c)
			}
		}
	}
	if len(g.order) != n {
		return nil, errors.New("the log has actions that depend on each other in a circle, so it cannot be replayed")
	}
	byStart := make([]int, n)
	for i := range byStart {
		byStart[i] = i
	}
	slices.SortStableFunc(byStart, func(a, b int) int { return spawns[a].Start.Compare(spawns[b].Start) })
	for r, i := range byStart {
		g.rank[i] = r
	}
	g.limit = peak(spawns)
	return g, nil
}

func peak(spawns []*execlog.Spawn) int {
	type edge struct {
		t float64
		d int
	}
	var edges []edge
	for _, s := range spawns {
		if s.CacheHit {
			continue
		}
		if s.Start.IsZero() {
			return len(spawns)
		}
		at := float64(s.Start.UnixMicro()) / 1e6
		edges = append(edges, edge{at, 1}, edge{at + s.Total - 0.002, -1})
	}
	slices.SortFunc(edges, func(a, b edge) int {
		if a.t != b.t {
			if a.t < b.t {
				return -1
			}
			return 1
		}
		return a.d - b.d
	})
	cur, most := 0, 1
	for _, e := range edges {
		cur += e.d
		most = max(most, cur)
	}
	return most
}

type item struct {
	at   float64
	rank int
	i    int
}

type queue []item

func (q queue) Len() int { return len(q) }
func (q queue) Less(a, b int) bool {
	return q[a].at < q[b].at || (q[a].at == q[b].at && q[a].rank < q[b].rank)
}
func (q queue) Swap(a, b int) { q[a], q[b] = q[b], q[a] }
func (q *queue) Push(x any)   { *q = append(*q, x.(item)) }
func (q *queue) Pop() any     { old := *q; x := old[len(old)-1]; *q = old[:len(old)-1]; return x }

type run struct {
	start, end []float64
	after      []int // the action whose finish let this one start
	last       int
	wall       float64
}

// replay schedules the graph with the given durations: an action starts when its inputs
// exist and, if it has to execute, when Bazel has a free job slot.
func (g *graph) replay(dur []float64, executes []bool) run {
	n := len(dur)
	r := run{start: make([]float64, n), end: make([]float64, n), after: make([]int, n), last: -1}
	left := make([]int, n)
	ready, running := &queue{}, &queue{}
	freedBy := make([]int, n)
	for i := range dur {
		left[i], freedBy[i] = len(g.deps[i]), -1
		if left[i] == 0 {
			heap.Push(ready, item{0, g.rank[i], i})
		}
	}
	now, lastDone, busy := 0.0, -1, 0
	waiting := &queue{} // executions with their inputs but no job slot
	for ready.Len()+running.Len()+waiting.Len() > 0 {
		for {
			var it item
			switch {
			case waiting.Len() > 0 && busy < g.limit:
				it = heap.Pop(waiting).(item)
			case ready.Len() > 0:
				it = heap.Pop(ready).(item)
				if executes[it.i] {
					if busy >= g.limit {
						heap.Push(waiting, it)
						continue
					}
				}
			default:
				it.i = -1
			}
			if it.i < 0 {
				break
			}
			if executes[it.i] {
				busy++
			}
			r.start[it.i] = now
			r.end[it.i] = now + dur[it.i]
			// Held back by a full pool of jobs rather than by an input.
			if now > it.at {
				r.after[it.i] = lastDone
			} else {
				r.after[it.i] = freedBy[it.i]
			}
			heap.Push(running, item{r.end[it.i], g.rank[it.i], it.i})
		}
		done := heap.Pop(running).(item)
		now, lastDone = done.at, done.i
		if executes[done.i] {
			busy--
		}
		if now >= r.wall {
			r.wall, r.last = now, done.i
		}
		for _, c := range g.kids[done.i] {
			if left[c]--; left[c] == 0 {
				freedBy[c] = done.i
				heap.Push(ready, item{now, g.rank[c], c})
			}
		}
	}
	return r
}

// path is the chain of actions that set the finish time, first to last.
func (r run) path() []int {
	var p []int
	for i := r.last; i >= 0; i = r.after[i] {
		p = append(p, i)
	}
	slices.Reverse(p)
	return p
}
