package lab

import (
	"context"
	"errors"
	"fmt"
	"slices"

	coordinationv1 "k8s.io/api/coordination/v1"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/apimachinery/pkg/types"
	ctrl "sigs.k8s.io/controller-runtime"
	"sigs.k8s.io/controller-runtime/pkg/client"

	"controller-crash-point-lab/api/v1alpha1"
	"controller-crash-point-lab/internal/controller"
	"controller-crash-point-lab/internal/metal"
)

// maxRounds is far above what the largest scenario needs; reaching it means the controller is stuck.
const maxRounds = 60

const leaseName = "bare-metal-controller"

// Write is one thing the controller changes: an object in the API or a server.
type Write struct {
	Side   string `json:"side"` // "api" or "metal"
	Target string `json:"target"`
	Text   string `json:"text"`
}

// Cost is what the controller asked for during the change.
type Cost struct {
	Writes     int `json:"writes"`
	CacheReads int `json:"cacheReads"`
	LiveReads  int `json:"liveReads"`
	Inspects   int `json:"inspects"`
}

// Step is one line of a run's story.
type Step struct {
	Leader  int            `json:"leader"` // 1 or 2; 0 for the lab itself
	Text    string         `json:"text"`
	Side    string         `json:"side,omitempty"`
	Write   int            `json:"write,omitempty"`
	Error   string         `json:"error,omitempty"`
	Harms   []Harm         `json:"harms,omitempty"`
	Servers []ServerOnPage `json:"servers"`
}

// ServerOnPage is the true state of one server after a step.
type ServerOnPage struct {
	Name    string      `json:"name"`
	Rack    string      `json:"rack"`
	Faulty  bool        `json:"faulty"`
	HeldBy  string      `json:"heldBy"`
	Role    string      `json:"role"`
	Phase   metal.Phase `json:"phase"`
	Network string      `json:"network"`
	Disk    []string    `json:"disk"`
}

type world struct {
	ctx      context.Context
	scenario Scenario
	guards   controller.Guards
	plan     Schedule
	api      client.Client
	ns       string
	gateway  *metal.Gateway
	monitor  *monitor

	writes   [3]int // per controller, since the change began
	log      []Write
	cost     Cost
	before   *snapshot // what an old cache still shows
	oldRound bool      // the next round reads from it

	frozen            *frozen
	writesWhenSettled int // of the replacement, before the old leader woke

	tell  bool // keep the story
	steps []Step
	told  int // harms already in the story
}

type frozen struct {
	stopped chan struct{} // closed when the old leader stands still
	wake    chan struct{}
	done    chan struct{} // closed when its pass has ended
}

func newWorld(ctx context.Context, store Store, s Scenario, g controller.Guards, plan Schedule, tell bool) (*world, error) {
	api, ns, err := store(ctx)
	if err != nil {
		return nil, err
	}
	gw := metal.NewGateway(s.machineNames()...)
	w := &world{
		ctx: ctx, scenario: s, guards: g, api: api, ns: ns, gateway: gw, tell: tell,
		monitor: &monitor{
			gateway: gw, names: s.machineNames(), faulty: map[string]bool{}, claims: map[string]*v1alpha1.ClaimRef{},
			clusters: map[types.UID]*order{}, seen: map[string]bool{},
		},
	}
	slices.Sort(w.monitor.names)
	for _, m := range s.Machines {
		obj := &v1alpha1.Machine{ObjectMeta: metav1.ObjectMeta{Name: m.Name, Namespace: ns}, Spec: v1alpha1.MachineSpec{Rack: m.Rack}}
		if err := api.Create(ctx, obj); err != nil {
			return nil, err
		}
	}
	for _, c := range s.Clusters {
		if c.Then != "" {
			if err := w.order(c); err != nil {
				return nil, err
			}
		}
	}
	builder, err := w.start(0, controller.AllGuards())
	if err != nil {
		return nil, err
	}
	if ok := w.settle(builder, false); !ok {
		return nil, fmt.Errorf("the clusters that exist at the start could not be built")
	}
	if err := w.change(); err != nil {
		return nil, err
	}
	w.plan, w.cost, w.monitor.armed = plan, Cost{}, true
	w.monitor.look()
	return w, nil
}

func (w *world) order(c Cluster) error {
	// The in-memory client does not hand out UIDs; a real API server replaces this one.
	tc := &v1alpha1.TenantCluster{
		ObjectMeta: metav1.ObjectMeta{Name: c.Name, Namespace: w.ns, UID: types.UID("uid-" + c.Name)},
		Spec:       c.Spec,
	}
	if err := w.api.Create(w.ctx, tc); err != nil {
		return err
	}
	w.monitor.clusters[tc.UID] = &order{name: c.Name, customer: c.Spec.Customer, cp: c.Spec.ControlPlanes, w: c.Spec.Workers}
	return nil
}

// change makes the change the scenario describes and keeps the view an old cache would still have.
func (w *world) change() error {
	for _, m := range w.scenario.Machines {
		if !m.Faulty {
			continue
		}
		var obj v1alpha1.Machine
		if err := w.api.Get(w.ctx, client.ObjectKey{Namespace: w.ns, Name: m.Name}, &obj); err != nil {
			return err
		}
		obj.Spec.Faulty = true
		if err := w.api.Update(w.ctx, &obj); err != nil {
			return err
		}
		w.monitor.faulty[m.Name] = true
	}
	for _, c := range w.scenario.Clusters {
		if c.Then == "" {
			if err := w.order(c); err != nil {
				return err
			}
			continue
		}
		var tc v1alpha1.TenantCluster
		if err := w.api.Get(w.ctx, client.ObjectKey{Namespace: w.ns, Name: c.Name}, &tc); err != nil {
			return err
		}
		switch o := w.monitor.clusters[tc.UID]; c.Then {
		case "delete":
			o.deleting = true
			if err := w.api.Delete(w.ctx, &tc); err != nil {
				return err
			}
		case "workers":
			o.w, o.served = c.Workers, false
			tc.Spec.Workers = c.Workers
			if err := w.api.Update(w.ctx, &tc); err != nil {
				return err
			}
		}
	}
	w.before = &snapshot{}
	if err := w.api.List(w.ctx, &w.before.clusters, client.InNamespace(w.ns)); err != nil {
		return err
	}
	return w.api.List(w.ctx, &w.before.machines, client.InNamespace(w.ns))
}

// start brings up a controller process the way a new leader comes up: it takes the lease, and with
// it a higher term, and tells the gateway before it does anything else.
func (w *world) start(id int, g controller.Guards) (*reconciling, error) {
	me := fmt.Sprintf("controller-%d", id)
	key := client.ObjectKey{Namespace: w.ns, Name: leaseName}
	var lease coordinationv1.Lease
	if err := w.api.Get(w.ctx, key, &lease); client.IgnoreNotFound(err) != nil {
		return nil, err
	} else if err != nil {
		var none int32
		lease = coordinationv1.Lease{
			ObjectMeta: metav1.ObjectMeta{Name: leaseName, Namespace: w.ns},
			Spec:       coordinationv1.LeaseSpec{HolderIdentity: &me, LeaseTransitions: &none},
		}
		if err := w.api.Create(w.ctx, &lease); err != nil {
			return nil, err
		}
	} else {
		next := *lease.Spec.LeaseTransitions + 1
		lease.Spec.HolderIdentity, lease.Spec.LeaseTransitions = &me, &next
		if err := w.api.Update(w.ctx, &lease); err != nil {
			return nil, err
		}
	}
	p := &process{Client: w.api, w: w, id: id}
	term, err := controller.StartTerm(w.ctx, liveReader{p}, hardware{p}, key, me)
	if err != nil {
		return nil, err
	}
	return &reconciling{p, &controller.Reconciler{Client: p, Live: liveReader{p}, Metal: hardware{p}, Term: term, Guards: g}}, nil
}

type reconciling struct {
	*process
	*controller.Reconciler
}

// pass runs one reconcile. It reports whether the process survived it and whether it failed.
func (w *world) pass(c *reconciling, name string) (alive, failed bool) {
	alive = true
	func() {
		defer func() {
			if r := recover(); r != nil {
				if _, ok := r.(crashed); !ok {
					panic(r)
				}
				alive = false
			}
		}()
		_, err := c.Reconcile(w.ctx, ctrl.Request{NamespacedName: types.NamespacedName{Namespace: w.ns, Name: name}})
		failed = err != nil
	}()
	return alive, failed
}

// settle runs rounds until a round changes nothing. false means that never happened. When the first
// controller is lost on the way, its replacement carries on.
func (w *world) settle(c *reconciling, reverse bool) bool {
	for range maxRounds {
		if w.ctx.Err() != nil {
			return false
		}
		before, failed := w.writes, false
		names, err := w.queue(reverse)
		if err != nil {
			return false
		}
		for _, name := range names {
			alive, f := w.step(c, name)
			failed = failed || f
			if !alive {
				return w.takeOver()
			}
			if w.oldRound {
				w.oldRound, failed = false, true
				w.note(0, "The watch has stalled. For one round the controller reads its cache as it was when the change began.")
				c.cache = w.before
				for _, tc := range w.before.clusters.Items {
					w.pass(c, tc.Name)
				}
				c.cache = nil
				w.note(0, "The cache is up to date again.")
			}
		}
		if busy := w.gateway.Tick(); !busy && !failed && before == w.writes {
			return true
		}
	}
	return false
}

// step is a pass that the first controller may freeze in, which needs a goroutine to stand still in.
func (w *world) step(c *reconciling, name string) (bool, bool) {
	if c.id != 1 || w.plan.Fault != Freeze {
		return w.pass(c, name)
	}
	f := &frozen{make(chan struct{}), make(chan struct{}), make(chan struct{})}
	w.frozen = f
	var alive, failed bool
	go func() {
		defer close(f.done)
		alive, failed = w.pass(c, name)
	}()
	select {
	case <-f.done:
		w.frozen = nil
		return alive, failed
	case <-f.stopped:
		return false, false
	}
}

func (w *world) freeze(next Write) {
	w.note(1, "The controller freezes just before: "+next.Text+". Its lease runs out.")
	f := w.frozen // read before the hand-over: from then on the world belongs to the new leader
	close(f.stopped)
	<-f.wake
}

// wake lets the old leader finish the pass it was in. It does not know that it was replaced.
func (w *world) wake() {
	f := w.frozen
	w.frozen = nil
	w.note(0, "The old leader wakes up and carries on with its next line of code.")
	close(f.wake)
	<-f.done
	w.note(0, "The old leader notices that its lease is gone and exits.")
}

func (w *world) takeOver() bool {
	w.note(0, "A new controller takes the lease and starts from what it reads.")
	c, err := w.start(2, w.guards)
	if err != nil {
		if w.frozen != nil {
			w.wake()
		}
		return false
	}
	ok := w.settle(c, !w.plan.SameOrder)
	w.writesWhenSettled = w.writes[2]
	if w.frozen != nil {
		w.wake()
		ok = w.settle(c, !w.plan.SameOrder)
	}
	return ok
}

func (w *world) queue(reverse bool) ([]string, error) {
	var l v1alpha1.TenantClusterList
	if err := w.api.List(w.ctx, &l, client.InNamespace(w.ns)); err != nil {
		return nil, err
	}
	var names []string
	for _, tc := range l.Items {
		names = append(names, tc.Name)
	}
	slices.Sort(names)
	if reverse {
		slices.Reverse(names)
	}
	return names, nil
}

func (w *world) newWrites() int { return w.writes[2] }

func (w *world) begin(p *process, wr Write) int {
	w.writes[p.id]++
	w.cost.Writes++
	if p.id == 1 {
		w.log = append(w.log, wr)
	}
	return w.writes[p.id]
}

func (w *world) record(p *process, n int, wr Write, err error) {
	if !w.tell || !w.monitor.armed {
		return
	}
	s := Step{Leader: p.id, Text: wr.Text, Side: wr.Side}
	if p.id == 1 {
		s.Write = n
	}
	if err != nil {
		s.Error = plain(err)
	}
	w.add(s)
}

func (w *world) note(leader int, text string) {
	if w.tell {
		w.add(Step{Leader: leader, Text: text})
	}
}

func (w *world) add(s Step) {
	s.Harms = append(s.Harms, w.monitor.harms[w.told:]...)
	w.told = len(w.monitor.harms)
	s.Servers = w.onPage()
	w.steps = append(w.steps, s)
}

func (w *world) onPage() []ServerOnPage {
	servers := w.gateway.Servers()
	racks := map[string]string{}
	for _, m := range w.scenario.Machines {
		racks[m.Name] = m.Rack
	}
	var out []ServerOnPage
	for _, n := range w.monitor.names {
		s := servers[n]
		p := ServerOnPage{Name: n, Rack: racks[n], Faulty: w.monitor.faulty[n], Phase: s.Phase, Network: s.Network, Disk: s.Disk}
		if c := w.monitor.claims[n]; c != nil {
			p.HeldBy, p.Role = w.monitor.clusters[c.UID].customer, string(c.Role)
		}
		out = append(out, p)
	}
	return out
}

// finish looks at what is left once nothing more happens.
func (w *world) finish(settled bool) error {
	var l v1alpha1.TenantClusterList
	if err := w.api.List(w.ctx, &l, client.InNamespace(w.ns)); err != nil {
		return err
	}
	live := map[types.UID]v1alpha1.TenantCluster{}
	for _, tc := range l.Items {
		live[tc.UID] = tc
	}
	if !settled {
		w.monitor.harm(Stuck, "", "The controller is still busy after %d rounds.", maxRounds)
	}
	w.monitor.end(live)
	if w.tell {
		w.note(0, "The controller has nothing more to do.")
	}
	return w.ctx.Err()
}

func plain(err error) string {
	switch {
	case errors.Is(err, metal.ErrOldTerm), errors.Is(err, metal.ErrBusy):
		return "Hardware gateway " + err.Error() + "."
	default:
		return "API server refused: " + reason(err) + "."
	}
}
