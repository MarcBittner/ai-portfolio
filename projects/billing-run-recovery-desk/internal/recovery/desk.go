package recovery

import (
	"cmp"
	"context"
	"crypto/sha256"
	"encoding/json"
	"errors"
	"fmt"
	"slices"
	"strings"
	"time"
)

// Op is one thing the reader did. The browser keeps the list and sends all of it, and the server
// replays it. So nothing is stored here: a restart loses nothing and two readers cannot meet.
type Op struct {
	Type          string    `json:"type"`
	Invoices      string    `json:"invoices,omitempty"`
	Log           string    `json:"log,omitempty"`
	Export        string    `json:"export,omitempty"`
	ExportThrough string    `json:"export_through,omitempty"`
	Settings      *Settings `json:"settings,omitempty"`
	Invoice       string    `json:"invoice_id,omitempty"`
	Plan          string    `json:"plan,omitempty"`
	DieAt         int       `json:"die_at,omitempty"`
}

const MaxOps = 100

// Files is what a desk opens with. The Later fields are what the processor knows and the export does
// not show yet; only the sample can know them.
type Files struct {
	Invoices      []Invoice
	Calls         []Call
	Notes         []string
	Charges       []Charge
	ExportThrough time.Time
	Settings      Settings

	Sample       bool
	Later        []Charge
	LaterRefunds map[string]int64
	Declining    []string
}

// OpError says which operation could not be replayed. Retry means the reader's list is still good.
type OpError struct {
	Index int
	Retry bool
	Err   error
}

func (e *OpError) Error() string { return e.Err.Error() }
func (e *OpError) Unwrap() error { return e.Err }

var ErrRating = errors.New("the invoice service did not answer, so no amount can be checked and no plan can be approved. Try again in a moment")

type Rater func(context.Context, []Invoice) (map[string]Rated, error)

type run struct {
	plan  string
	steps []Step
	tally Tally
	dieAt int
}

type Desk struct {
	files     Files
	settings  Settings
	invoices  map[string]*Invoice
	order     []string
	calls     map[string][]Call
	known     []Charge
	through   time.Time
	lastCall  time.Time
	rated     map[string]Rated
	ratingErr error
	released  map[string]bool
	refused   map[string]Result
	refusedAt map[string]time.Time
	processor *Processor
	journal   []byte
	approved  string
	crashed   *run
	last      *run
	rounds    int
	unmatched []Charge
	strayCall int
	changes   []Change
	decisions map[string]Decision
}

type Change struct {
	From    string `json:"from"`
	To      string `json:"to"`
	Count   int    `json:"count"`
	Example string `json:"example"`
	Reason  string `json:"reason"`
}

// Replay builds the desk from the reader's operations.
func Replay(ctx context.Context, ops []Op, sample func() (Files, error), rate Rater) (*Desk, error) {
	if len(ops) > MaxOps {
		return nil, &OpError{Index: MaxOps, Err: fmt.Errorf("more than %d steps on one desk. Reset to start again", MaxOps)}
	}
	if len(ops) == 0 || (ops[0].Type != "sample" && ops[0].Type != "files") {
		ops = append([]Op{{Type: "sample"}}, ops...)
	}
	var files Files
	var err error
	if ops[0].Type == "sample" {
		files, err = sample()
	} else {
		files, err = parseFiles(ops[0])
	}
	if err != nil {
		return nil, &OpError{Err: err}
	}
	d := open(ctx, files, rate)
	for i, op := range ops[1:] {
		d.changes = nil
		if err := d.apply(op); err != nil {
			return nil, &OpError{Index: i + 1, Retry: errors.Is(err, ErrRating), Err: err}
		}
	}
	return d, nil
}

func parseFiles(op Op) (Files, error) {
	bad := &BadInput{}
	collect := func(err error) {
		var b *BadInput
		if errors.As(err, &b) {
			for _, p := range b.Problems {
				bad.add("%s", p)
			}
		}
	}
	var f Files
	var err error
	f.Invoices, err = ParseInvoices(op.Invoices)
	collect(err)
	f.Calls, f.Notes, err = ParseLog(op.Log)
	collect(err)
	f.Charges, err = ParseCharges(op.Export)
	collect(err)
	f.ExportThrough, err = time.Parse(time.RFC3339, op.ExportThrough)
	if err != nil {
		bad.add("export runs to: give the time the export was made, like 2026-12-01T03:00:00Z")
	}
	f.ExportThrough = f.ExportThrough.UTC()
	if op.Settings == nil {
		bad.add("the settings are missing")
	} else {
		f.Settings = *op.Settings
		if err := f.Settings.Validate(); err != nil {
			bad.add("%s", err.Error())
		} else if f.Settings.Now.Before(f.ExportThrough) {
			bad.add("the time of the decision is before the end of the export")
		} else {
			for _, c := range f.Calls {
				if c.At.After(f.Settings.Now) {
					bad.add("worker log: call %s is later than the time of the decision", c.ID)
				}
			}
		}
	}
	return f, bad.orNil()
}

func open(ctx context.Context, f Files, rate Rater) *Desk {
	d := &Desk{files: f, settings: f.Settings, through: f.ExportThrough, invoices: map[string]*Invoice{}, calls: map[string][]Call{},
		released: map[string]bool{}, refused: map[string]Result{}, refusedAt: map[string]time.Time{}, known: slices.Clone(f.Charges)}
	for i := range f.Invoices {
		inv := f.Invoices[i]
		d.invoices[inv.ID] = &inv
		d.order = append(d.order, inv.ID)
	}
	for _, c := range f.Calls {
		if d.invoices[c.Invoice] == nil {
			d.strayCall++
			continue
		}
		d.calls[c.Invoice] = append(d.calls[c.Invoice], c)
	}
	d.rated, d.ratingErr = rate(ctx, f.Invoices)

	// An export row may come without our reference. The key in the log then says whose charge it is.
	owner := map[string]string{}
	for _, c := range f.Calls {
		owner[c.Key] = c.Invoice
		if c.At.After(d.lastCall) {
			d.lastCall = c.At
		}
		if c.Outcome == "declined" {
			f.Declining = append(f.Declining, c.Invoice)
		}
	}
	for i := range d.known {
		if c := &d.known[i]; c.Invoice == "" && c.Key != "" {
			c.Invoice = owner[c.Key]
		}
	}
	d.processor = NewProcessor(d.known, f.Declining)
	if f.Sample {
		d.processor.charges = append(d.processor.charges, f.Later...)
		for i := range d.processor.charges {
			c := &d.processor.charges[i]
			c.Refunded += f.LaterRefunds[c.ID]
		}
	} else {
		d.assumeTheWorst()
	}
	d.processor.keyLife = d.settings.KeyLife()
	d.decide()
	return d
}

// assumeTheWorst fills the practice processor for the reader's own files: every pending charge,
// and every unanswered call the export is too old to speak about, is taken to have gone through.
func (d *Desk) assumeTheWorst() {
	for i := range d.processor.charges {
		if c := &d.processor.charges[i]; c.Status == "pending" {
			c.Status = "succeeded"
		}
	}
	have := map[string]bool{}
	for _, c := range d.known {
		have[c.Key] = true
	}
	for _, c := range d.files.Calls {
		recent := c.At.Add(d.settings.Lag()).After(d.through)
		if have[c.Key] || !recent || (c.Outcome != "unknown" && c.Outcome != "succeeded") {
			continue
		}
		have[c.Key] = true
		id := c.ChargeID
		if id == "" {
			id = "assumed-" + c.ID
		}
		d.processor.charges = append(d.processor.charges, Charge{ID: id, At: c.At, Key: c.Key, Invoice: c.Invoice,
			Amount: c.Amount, Currency: c.Currency, Status: "succeeded"})
	}
}

func (d *Desk) due(inv *Invoice) (int64, string, bool) {
	if inv.Plan == "" {
		return inv.Billed, "", false
	}
	r, ok := d.rated[inv.ID]
	if !ok {
		return inv.Billed, "", false
	}
	return r.Due, r.Error, r.Error == ""
}

func (d *Desk) evidence() map[string]*Evidence {
	out := make(map[string]*Evidence, len(d.order))
	owner := map[string]string{}
	for _, id := range d.order {
		inv := d.invoices[id]
		due, rateError, _ := d.due(inv)
		r := d.refused[id]
		out[id] = &Evidence{Invoice: *inv, Due: due, RateError: rateError, Calls: d.calls[id], Released: d.released[id],
			RefusedAt: d.refusedAt[id], RefusedWhy: r.Why, ExportThrough: d.through}
	}
	for _, id := range d.order {
		for _, c := range d.calls[id] {
			if first, seen := owner[c.Key]; seen && first != id {
				why := fmt.Sprintf("%s and %s were sent with the same key. The processor answers one with the other's charge.", first, id)
				out[first].Conflict, out[id].Conflict = why, why
				continue
			}
			owner[c.Key] = id
		}
	}
	d.unmatched = nil
	for _, c := range d.known {
		byKey, byRef := owner[c.Key], c.Invoice
		if c.Key == "" {
			byKey = ""
		}
		if byKey != "" && byRef != "" && byKey != byRef {
			why := fmt.Sprintf("Charge %s names %s, but its key was sent for %s. Nobody can say yet whose money it is.", c.ID, byRef, byKey)
			out[byKey].Conflict = why
			if out[byRef] != nil {
				out[byRef].Conflict = why
			}
			continue
		}
		id := cmp.Or(byRef, byKey)
		if out[id] == nil {
			d.unmatched = append(d.unmatched, c)
			continue
		}
		out[id].Charges = append(out[id].Charges, c)
	}
	return out
}

func (d *Desk) decide() {
	d.decisions = make(map[string]Decision, len(d.order))
	for id, e := range d.evidence() {
		d.decisions[id] = Classify(*e, d.settings)
	}
}

// Refunds go first because they end harm that already happened. New charges go last, so a run that
// stops early leaves invoices unbilled and not merchants overcharged.
var stepOrder = []string{Refund, MarkPaid, CarryForward, Dunning, RetrySameKey, ChargeNew}

func (d *Desk) plan() (string, []Step) {
	var steps []Step
	for _, action := range stepOrder {
		for _, id := range d.order {
			if dec := d.decisions[id]; dec.Action == action {
				steps = append(steps, StepsFor(*d.invoices[id], dec)...)
			}
		}
	}
	raw, err := json.Marshal([]any{steps, d.settings, d.through, d.rounds})
	if err != nil {
		panic(err)
	}
	return fmt.Sprintf("%x", sha256.Sum256(raw))[:8], steps
}

func (d *Desk) apply(op Op) error {
	if d.crashed != nil && op.Type != "resume" {
		return errors.New("the recovery stopped half way. Resume it before anything else")
	}
	switch op.Type {
	case "settings":
		return d.changeSettings(op.Settings)
	case "release":
		if dec, ok := d.decisions[op.Invoice]; !ok || !dec.Releasable {
			return fmt.Errorf("%s has no refund waiting for a release", op.Invoice)
		}
		d.released[op.Invoice] = true
		d.decide()
	case "approve":
		if d.ratingErr != nil {
			return ErrRating
		}
		id, steps := d.plan()
		if len(steps) == 0 {
			return errors.New("there is nothing to approve: no step is left to run")
		}
		if op.Plan != id {
			return fmt.Errorf("plan %s is out of date. The plan is now %s, so read it and approve again", op.Plan, id)
		}
		d.approved = id
	case "run":
		id, steps := d.plan()
		if d.approved != id {
			return errors.New("this plan is not approved. Anything that changes the plan also cancels its approval")
		}
		if op.DieAt < 0 || op.DieAt > len(steps) {
			return fmt.Errorf("the worker can only be killed at a step from 1 to %d", len(steps))
		}
		d.rounds++
		d.execute(&run{plan: id, steps: steps, dieAt: op.DieAt}, op.DieAt)
	case "resume":
		if d.crashed == nil {
			return errors.New("no recovery is waiting to be resumed")
		}
		d.execute(d.crashed, 0)
	case "export":
		// An export taken too early would leave the same calls open, so this one waits until it can speak.
		d.settings.Now = d.settings.Now.Add(30 * time.Minute)
		for _, dec := range d.decisions {
			if dec.Until.After(d.settings.Now) {
				d.settings.Now = dec.Until
			}
		}
		d.through = d.settings.Now
		d.known = d.processor.Export()
		d.approved = ""
		d.decide()
	default:
		return fmt.Errorf("unknown step %q", op.Type)
	}
	return nil
}

func (d *Desk) changeSettings(s *Settings) error {
	if s == nil {
		return errors.New("the settings are missing")
	}
	if err := s.Validate(); err != nil {
		return err
	}
	if s.Now.Before(d.settings.Now) && d.rounds > 0 {
		return errors.New("the clock cannot go back after a recovery has run")
	}
	if s.Now.Before(d.through) {
		return fmt.Errorf("the decision cannot be earlier than the end of the export, %s", clock(d.through))
	}
	if s.Now.Before(d.lastCall) {
		return fmt.Errorf("the decision cannot be earlier than the last call in the log, %s", clock(d.lastCall))
	}
	before := d.decisions
	d.settings = *s
	d.settings.Now = s.Now.UTC()
	d.processor.keyLife = d.settings.KeyLife()
	d.decide()
	index := map[[2]string]int{}
	for _, id := range d.order {
		from, to := before[id].Action, d.decisions[id].Action
		if from == to {
			continue
		}
		pair := [2]string{from, to}
		n, ok := index[pair]
		if !ok {
			n = len(d.changes)
			index[pair] = n
			d.changes = append(d.changes, Change{From: from, To: to, Example: id, Reason: d.decisions[id].Reason})
		}
		d.changes[n].Count++
	}
	return nil
}

func (d *Desk) execute(r *run, dieAt int) {
	tally, died := Execute(r.plan, r.steps, &d.journal, d.processor, d, d.settings.Now, dieAt)
	r.tally, d.last = tally, r
	if died {
		d.crashed = r
		return
	}
	d.crashed, d.approved = nil, ""
	d.decide()
}

// Record writes a finished step into our ledger. Every write sets a value and none adds to one, so
// writing the same step twice leaves the same books.
func (d *Desk) Record(s Step, r Result, at time.Time) {
	inv := d.invoices[s.Invoice]
	if r.Outcome == "refused" {
		d.refused[s.Invoice], d.refusedAt[s.Invoice] = r, at
		return
	}
	switch s.Action {
	case Refund:
		for i := range d.known {
			if d.known[i].ID == s.ChargeID {
				d.known[i].Refunded = s.Before + s.Amount
			}
		}
		if inv.Status != "void" {
			inv.Status = "paid"
		}
	case MarkPaid:
		inv.Status = "paid"
	case CarryForward:
		inv.Status, inv.Carried = "paid", s.Amount
	case Dunning:
		inv.Status = "past_due"
	case ChargeNew, RetrySameKey:
		inv.Status = "paid"
		if r.Outcome == "declined" {
			inv.Status = "past_due"
		}
		if !slices.ContainsFunc(d.known, func(c Charge) bool { return c.ID == r.ChargeID }) {
			i := slices.IndexFunc(d.processor.charges, func(c Charge) bool { return c.ID == r.ChargeID })
			d.known = append(d.known, d.processor.charges[i])
		}
	}
}

// Outcome compares the ways out of the incident on the same practice processor.
type Outcome struct {
	Name     string   `json:"name"`
	Again    int      `json:"again"`       // merchants who had paid and are charged once more
	AgainSum []string `json:"again_money"` // one amount per currency
	Over     int      `json:"over"`        // merchants who have paid more than they owe afterwards
	Unpaid   int      `json:"unpaid"`      // invoices still not collected, without the ones with dunning
}

func (d *Desk) measure(name string, before, after *Processor, carried map[string]int64) Outcome {
	o := Outcome{Name: name}
	was, is := net(before), net(after)
	declined := map[string]bool{}
	for _, c := range after.charges {
		if c.Status == "declined" {
			declined[c.Invoice] = true
		}
	}
	extra := map[string]int64{}
	for _, id := range d.order {
		inv := d.invoices[id]
		due, _, _ := d.due(inv)
		if inv.Status == "void" {
			due = 0
		}
		if over := is[id] - max(was[id], due); over > 0 && was[id] > 0 {
			o.Again++
			extra[inv.Currency] += over
		}
		switch {
		case is[id] > due:
			o.Over++
		case is[id]+carried[id] < due && !declined[id] && inv.Status != "past_due":
			o.Unpaid++
		}
	}
	o.AgainSum = sums(extra)
	return o
}

func net(p *Processor) map[string]int64 {
	out := map[string]int64{}
	for _, c := range p.charges {
		out[c.Invoice] += c.Net()
	}
	return out
}

func sums(by map[string]int64) []string {
	var codes []string
	for c := range by {
		codes = append(codes, c)
	}
	slices.Sort(codes)
	out := []string{}
	for _, c := range codes {
		out = append(out, Money(by[c], c))
	}
	return out
}

// Rerun does what the scheduler would do: charge every open invoice again, with the key that worker
// version would build.
func (d *Desk) Rerun(v VersionKeys) Outcome {
	p := d.processor.Clone()
	for _, id := range d.order {
		inv := d.invoices[id]
		if inv.Status != "open" || inv.Billed == 0 {
			continue
		}
		key := v.next(id)
		if key == "" {
			key = "rerun:" + id
		}
		p.Charge(d.settings.Now, key, id, inv.Billed, inv.Currency)
	}
	return d.measure(strings.TrimSpace("Rerun on "+v.Version), d.processor, p, d.carried())
}

func (d *Desk) carried() map[string]int64 {
	out := map[string]int64{}
	for id, inv := range d.invoices {
		out[id] = inv.Carried
	}
	return out
}

type noBooks struct{}

func (noBooks) Record(Step, Result, time.Time) {}

func (d *Desk) Outcomes(versions []VersionKeys) []Outcome {
	out := []Outcome{d.measure("Leave it", d.processor, d.processor, d.carried())}
	if len(versions) == 0 {
		versions = []VersionKeys{{Version: "a new worker"}}
	}
	for i := len(versions) - 1; i >= 0 && len(out) < 4; i-- {
		out = append(out, d.Rerun(versions[i]))
	}
	_, steps := d.plan()
	p, carried := d.processor.Clone(), d.carried()
	Execute("trial", steps, new([]byte), p, noBooks{}, d.settings.Now, 0)
	for _, s := range steps {
		if s.Action == CarryForward {
			carried[s.Invoice] = s.Amount
		}
	}
	return append(out, d.measure("Recovery plan", d.processor, p, carried))
}

// Phase is where the reader stands: plan, approved, crashed, waiting or closed.
func (d *Desk) Phase() string {
	id, steps := d.plan()
	switch {
	case d.crashed != nil:
		return "crashed"
	case len(steps) > 0 && d.approved == id:
		return "approved"
	case len(steps) > 0:
		return "plan"
	}
	for _, dec := range d.decisions {
		if dec.Action == Wait {
			return "waiting"
		}
	}
	return "closed"
}

func plural(n int, one, many string) string {
	if n == 1 {
		return "1 " + one
	}
	return fmt.Sprintf("%d %s", n, many)
}

func (d *Desk) match(id, query string) bool {
	return query == "" || strings.Contains(strings.ToLower(id+" "+d.invoices[id].Merchant), strings.ToLower(query))
}
