package lab

import (
	"context"
	"fmt"
	"runtime"
	"sync"

	apierrors "k8s.io/apimachinery/pkg/api/errors"

	"controller-crash-point-lab/internal/controller"
)

// Cell is one fault at one write. Several runs stand behind it; Schedule is the worst of them.
type Cell struct {
	Write    int      `json:"write"`
	Fault    Fault    `json:"fault"`
	Runs     int      `json:"runs"`
	Bad      int      `json:"bad"` // runs that ended in harm
	Harm     *Harm    `json:"harm"`
	Schedule Schedule `json:"schedule"`
}

type Report struct {
	Writes  []Write `json:"writes"`
	Cost    Cost    `json:"cost"`
	Cells   []Cell  `json:"cells"`
	Harmful int     `json:"harmful"` // cells with harm
	Runs    int     `json:"runs"`
	BadRuns int     `json:"badRuns"`
	// Kinds counts the cells by their worst harm.
	Kinds map[HarmKind]int `json:"kinds"`
}

// Progress is told how an exploration goes. Cells come one at a time and in no fixed order.
type Progress struct {
	Begin func(writes []Write, cost Cost)
	Cell  func(Cell)
}

// Run is one schedule with its whole story.
type Run struct {
	Schedule Schedule `json:"schedule"`
	Steps    []Step   `json:"steps"`
	Harms    []Harm   `json:"harms"`
	Cost     Cost     `json:"cost"`
}

func play(ctx context.Context, store Store, s Scenario, g controller.Guards, plan Schedule, tell bool) (*world, error) {
	w, err := newWorld(ctx, store, s, g, plan, tell)
	if err != nil {
		return nil, err
	}
	first, err := w.start(1, g)
	if err != nil {
		return nil, err
	}
	w.cost = Cost{}
	return w, w.finish(w.settle(first, false))
}

// Replay runs one schedule and tells its story.
func Replay(ctx context.Context, store Store, s Scenario, g controller.Guards, plan Schedule) (*Run, error) {
	w, err := play(ctx, store, s, g, plan, true)
	if err != nil {
		return nil, err
	}
	if plan.Write > len(w.log) {
		return nil, fmt.Errorf("the controller makes only %d writes", len(w.log))
	}
	return &Run{plan, w.steps, w.monitor.harms, w.cost}, nil
}

// Explore runs the change undisturbed, then once for every schedule of every fault at every write.
func Explore(ctx context.Context, store Store, s Scenario, g controller.Guards, on *Progress) (*Report, error) {
	if err := s.Check(); err != nil {
		return nil, err
	}
	clean, err := play(ctx, store, s, g, Schedule{}, false)
	if err != nil {
		return nil, err
	}
	if h := clean.monitor.worst(); h != nil {
		return nil, fmt.Errorf("the undisturbed run already ends badly: %s", h.Text)
	}
	r := &Report{Writes: clean.log, Cost: clean.cost, Kinds: map[HarmKind]int{}}
	if on != nil {
		on.Begin(r.Writes, r.Cost)
	}
	for i := range r.Writes {
		for _, f := range Faults {
			r.Cells = append(r.Cells, Cell{Write: i + 1, Fault: f})
		}
	}

	ctx, stop := context.WithCancel(ctx)
	defer stop()
	var (
		wg    sync.WaitGroup
		mu    sync.Mutex
		first error
		todo  = make(chan int)
	)
	for range runtime.GOMAXPROCS(0) {
		wg.Go(func() {
			for i := range todo {
				c, err := cell(ctx, store, s, g, r.Cells[i])
				mu.Lock()
				if err != nil && first == nil {
					first = err
					stop()
				}
				if err == nil {
					r.Cells[i] = c
					r.Runs, r.BadRuns = r.Runs+c.Runs, r.BadRuns+c.Bad
					if c.Harm != nil {
						r.Harmful++
						r.Kinds[c.Harm.Kind]++
					}
					if on != nil {
						on.Cell(c)
					}
				}
				mu.Unlock()
			}
		})
	}
	for i := range r.Cells {
		select {
		case todo <- i:
		case <-ctx.Done():
		}
	}
	close(todo)
	wg.Wait()
	if first == nil {
		first = ctx.Err()
	}
	return r, first
}

// more lists the further runs of a cell once its first one is known. A crash is tried with both queue
// orders. A frozen leader first wakes when its replacement has settled, then after each of the
// replacement's writes in turn.
func more(c Cell, first *world) []Schedule {
	base := Schedule{Write: c.Write, Fault: c.Fault}
	var out []Schedule
	switch c.Fault {
	case Crash:
		base.SameOrder = true
		out = append(out, base)
	case Freeze:
		for base.Wake = 1; base.Wake < first.writesWhenSettled; base.Wake++ {
			out = append(out, base)
		}
	}
	return out
}

func cell(ctx context.Context, store Store, s Scenario, g controller.Guards, c Cell) (Cell, error) {
	plans := []Schedule{{Write: c.Write, Fault: c.Fault}}
	if c.Fault == Freeze {
		plans[0].Wake = Settled
	}
	for i := 0; i < len(plans); i++ {
		w, err := play(ctx, store, s, g, plans[i], false)
		if err != nil {
			return c, err
		}
		if i == 0 {
			plans = append(plans, more(c, w)...)
		}
		c.Runs++
		h := w.monitor.worst()
		if h != nil {
			c.Bad++
		}
		if i == 0 || h != nil && (c.Harm == nil || severity[h.Kind] < severity[c.Harm.Kind]) {
			c.Schedule, c.Harm = plans[i], h
		}
	}
	return c, nil
}

func reason(err error) string {
	switch {
	case apierrors.IsConflict(err):
		return "the object has changed since it was read"
	case apierrors.IsNotFound(err):
		return "the object no longer exists"
	}
	return err.Error()
}
