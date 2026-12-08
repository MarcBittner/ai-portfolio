package advisor

import (
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"sync"
	"time"

	"loyaltyledger/internal/ledger"
)

var (
	ErrNotFound    = errors.New("no such finding")
	ErrBlocked     = errors.New("blocked by the blast-radius check")
	ErrNotApproved = errors.New("approval required before apply")
	ErrState       = errors.New("finding is not in a state that allows this")
)

type AuditEntry struct {
	Seq     int
	Action  string
	Finding string
	Who     string
	Detail  string
}

type Advisor struct {
	mu       sync.Mutex
	dir      string
	store    *ledger.Store
	snap     ledger.Snapshot
	status   map[string]string
	approver map[string]string
	split    map[string]bool
	applied  []*Finding
	audit    []AuditEntry
}

func New(dir string) (*Advisor, error) {
	a := &Advisor{dir: dir}
	return a, a.Reset()
}

func (a *Advisor) Reset() error {
	a.mu.Lock()
	defer a.mu.Unlock()
	if a.store != nil {
		a.store.Close()
	}
	st, err := ledger.OpenStore(filepath.Join(a.dir, fmt.Sprintf("ledger-%d.log", time.Now().UnixNano())))
	if err != nil {
		return err
	}
	snap, err := ledger.Seed(st)
	if err != nil {
		return err
	}
	a.store, a.snap = st, snap
	a.status, a.approver, a.split = map[string]string{}, map[string]string{}, map[string]bool{}
	a.applied, a.audit = nil, nil
	return nil
}

func (a *Advisor) Close() {
	a.mu.Lock()
	defer a.mu.Unlock()
	a.store.Close()
	_ = os.RemoveAll(a.dir)
}

type Stats struct {
	Entries    int
	Members    int
	LogBytes   int
	ReplayTime time.Duration
	AsOf       string
}

func (a *Advisor) replay() (*ledger.Replay, time.Duration, error) {
	t0 := time.Now()
	all, err := a.store.Scan()
	if err != nil {
		return nil, 0, err
	}
	r := ledger.Run(all, ledger.AsOf)
	return r, time.Since(t0), nil
}

func (a *Advisor) Stats() (Stats, error) {
	a.mu.Lock()
	defer a.mu.Unlock()
	r, d, err := a.replay()
	if err != nil {
		return Stats{}, err
	}
	return Stats{a.store.Len(), len(r.Members), a.store.Bytes(), d, ledger.DayDate(ledger.AsOf)}, nil
}

// Findings returns open findings from a fresh replay, plus those already applied.
func (a *Advisor) Findings() ([]*Finding, error) {
	a.mu.Lock()
	defer a.mu.Unlock()
	return a.findings()
}

func (a *Advisor) findings() ([]*Finding, error) {
	r, _, err := a.replay()
	if err != nil {
		return nil, err
	}
	var out []*Finding
	for _, f := range analyze(r, a.snap) {
		if f.Class == ClassTier && a.split[f.ID] {
			for i := 0; i < len(f.Members); i += MaxMembers {
				ms := f.Members[i:min(i+MaxMembers, len(f.Members))]
				c := tierFinding(fmt.Sprintf("%s-m%d", ClassTier, ms[0]), ms, r, a.snap)
				blast(c)
				out = append(out, c)
			}
			continue
		}
		out = append(out, f)
	}
	for _, f := range out {
		f.Status = StatusOpen
		if s, ok := a.status[f.ID]; ok {
			f.Status, f.Approver = s, a.approver[f.ID]
		}
	}
	rank := func(f *Finding) int {
		if f.Blast.Blocked {
			return 1
		}
		return 0
	}
	sort.SliceStable(out, func(i, j int) bool { return rank(out[i]) < rank(out[j]) })
	return append(out, a.applied...), nil
}

func (a *Advisor) find(id string) (*Finding, error) {
	fs, err := a.findings()
	if err != nil {
		return nil, err
	}
	for _, f := range fs {
		if f.ID == id {
			return f, nil
		}
	}
	return nil, ErrNotFound
}

func (a *Advisor) Get(id string) (*Finding, error) {
	a.mu.Lock()
	defer a.mu.Unlock()
	return a.find(id)
}

func (a *Advisor) log(action, finding, who, detail string) {
	a.audit = append(a.audit, AuditEntry{len(a.audit) + 1, action, finding, who, detail})
}

func (a *Advisor) Audit() []AuditEntry {
	a.mu.Lock()
	defer a.mu.Unlock()
	return append([]AuditEntry(nil), a.audit...)
}

func (a *Advisor) Approve(id, who string) error {
	a.mu.Lock()
	defer a.mu.Unlock()
	f, err := a.find(id)
	if err != nil {
		return err
	}
	if f.Status != StatusOpen {
		return ErrState
	}
	if f.Blast.Blocked {
		a.log("approve-refused", id, who, fmt.Sprint(f.Blast.Reasons))
		return ErrBlocked
	}
	a.status[id], a.approver[id] = StatusAppr, who
	a.log("approve", id, who, f.Title)
	return nil
}

// Apply appends the corrective entries to the log and re-projects the touched members.
func (a *Advisor) Apply(id string) error {
	a.mu.Lock()
	defer a.mu.Unlock()
	f, err := a.find(id)
	if err != nil {
		return err
	}
	if f.Blast.Blocked {
		a.log("apply-refused", id, "system", fmt.Sprint(f.Blast.Reasons))
		return ErrBlocked
	}
	if f.Status == StatusDone {
		return ErrState
	}
	if f.Status != StatusAppr {
		a.log("apply-refused", id, "system", "no approval on record")
		return ErrNotApproved
	}
	var ids []uint64
	for _, e := range f.Entries {
		e.ID = 0
		stored, err := a.store.Append(e)
		if err != nil {
			return err
		}
		ids = append(ids, stored.ID)
	}
	r, _, err := a.replay()
	if err != nil {
		return err
	}
	for _, m := range f.Members {
		a.snap[m] = ledger.Snap{Balance: r.Members[m].Balance, Tier: r.Members[m].Tier}
	}
	f.Status = StatusDone
	a.status[id] = StatusDone
	a.applied = append(a.applied, f)
	a.log("apply", id, "system", fmt.Sprintf("simulated apply; appended entries %v; %d member(s) re-projected", ids, len(f.Members)))
	return nil
}

// Split turns a blocked cohort into change sets that fit the blast-radius limit.
func (a *Advisor) Split(id string) error {
	a.mu.Lock()
	defer a.mu.Unlock()
	f, err := a.find(id)
	if err != nil {
		return err
	}
	if !f.Blast.Blocked || f.Class != ClassTier || a.split[id] {
		return ErrState
	}
	a.split[id] = true
	a.log("split", id, "system", fmt.Sprintf("%d members into change sets of at most %d", len(f.Members), MaxMembers))
	return nil
}
