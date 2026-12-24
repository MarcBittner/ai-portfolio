package recovery

import (
	"bytes"
	"encoding/csv"
	"fmt"
	"slices"
	"strings"
	"time"
)

type Query struct {
	Open   string `json:"open"`
	Group  string `json:"group"`
	Search string `json:"search"`
	Offset int    `json:"offset"`
}

const PageSize = 25

type Row struct {
	ID       string `json:"invoice_id"`
	Merchant string `json:"merchant"`
	Status   string `json:"status"`
	Due      string `json:"due"`
	Taken    string `json:"taken"`
	Action   string `json:"action"`
	Amount   string `json:"amount"`
	Reason   string `json:"reason"`
	Release  bool   `json:"release"`
}

type Group struct {
	Action string   `json:"action"`
	Count  int      `json:"count"`
	Money  []string `json:"money"`
}

type Detail struct {
	Row
	Billed   string     `json:"billed"`
	Verified bool       `json:"verified"`
	Lines    []TextLine `json:"lines"`
	Calls    []TextCall `json:"calls"`
	Charges  []TextLine `json:"charges"`
	Key      string     `json:"key"`
}

type TextLine struct {
	Label  string `json:"label"`
	Amount string `json:"amount"`
	Note   string `json:"note,omitempty"`
}

type TextCall struct {
	At      string `json:"at"`
	Version string `json:"version"`
	Key     string `json:"key"`
	Amount  string `json:"amount"`
	Outcome string `json:"outcome"`
}

type RunView struct {
	Plan    string `json:"plan"`
	Steps   int    `json:"steps"`
	Crashed bool   `json:"crashed"`
	DiedAt  int    `json:"died_at"`
	Tally   Tally  `json:"tally"`
}

type View struct {
	Phase      string        `json:"phase"`
	Sample     bool          `json:"sample"`
	Invoices   int           `json:"invoices"`
	OpenCount  int           `json:"open"`
	Stopped    string        `json:"stopped"`
	Through    string        `json:"export_through"`
	ProvenTo   string        `json:"proven_to"`
	Settings   Settings      `json:"settings"`
	Verdict    string        `json:"verdict"`
	Why        string        `json:"why"`
	Versions   []VersionKeys `json:"versions"`
	Outcomes   []Outcome     `json:"outcomes"`
	Groups     []Group       `json:"groups"`
	Group      string        `json:"group"` // the group the rows come from, empty while searching
	Rows       []Row         `json:"rows"`
	Matching   int           `json:"matching"`
	Offset     int           `json:"offset"`
	Detail     *Detail       `json:"detail"`
	Changes    []Change      `json:"changes"`
	PlanID     string        `json:"plan"`
	Steps      int           `json:"steps"`
	Rounds     int           `json:"rounds"`
	Last       *RunView      `json:"last_run"`
	Journal    []string      `json:"journal"`
	Notes      []string      `json:"notes"`
	RatingDown bool          `json:"rating_down"`
	Update     string        `json:"update"`
}

var groupOrder = []string{Refund, MarkPaid, CarryForward, Dunning, RetrySameKey, ChargeNew, Wait, Hold, None}

func (d *Desk) View(q Query) View {
	versions := ReadKeys(d.files.Calls)
	id, steps := d.plan()
	v := View{Phase: d.Phase(), Sample: d.files.Sample, Invoices: len(d.order), Through: clock(d.through),
		ProvenTo: clock(d.through.Add(-d.settings.Lag())), Settings: d.settings, Versions: versions, Outcomes: d.Outcomes(versions),
		Changes: d.changes, PlanID: id, Steps: len(steps), Rounds: d.rounds, RatingDown: d.ratingErr != nil,
		Notes: slices.Clone(d.files.Notes), Journal: d.journalTail(8), Rows: []Row{}}
	if !d.lastCall.IsZero() {
		v.Stopped = clock(d.lastCall)
	}
	if d.crashed != nil {
		v.PlanID, v.Steps = d.crashed.plan, len(d.crashed.steps)
	}
	if d.last != nil {
		v.Last = &RunView{Plan: d.last.plan, Steps: len(d.last.steps), Crashed: d.crashed != nil, DiedAt: d.last.dieAt, Tally: d.last.tally}
	}
	groups := map[string]*Group{}
	money := map[string]map[string]int64{}
	for _, a := range groupOrder {
		groups[a], money[a] = &Group{Action: a}, map[string]int64{}
	}
	for _, id := range d.order {
		inv, dec := d.invoices[id], d.decisions[id]
		if inv.Status == "open" {
			v.OpenCount++
		}
		g := groups[dec.Action]
		g.Count++
		if dec.Amount > 0 {
			money[dec.Action][inv.Currency] += dec.Amount
		}
	}
	if q.Search == "" {
		v.Group = q.Group
		if g := groups[q.Group]; g == nil || g.Count == 0 {
			v.Group = groupOrder[slices.IndexFunc(groupOrder, func(a string) bool { return groups[a].Count > 0 })]
			q.Open = ""
		}
	}
	v.Offset = max(q.Offset, 0)
	for _, id := range d.order {
		if (v.Group != "" && v.Group != d.decisions[id].Action) || !d.match(id, q.Search) {
			continue
		}
		v.Matching++
		if v.Matching > v.Offset && len(v.Rows) < PageSize {
			v.Rows = append(v.Rows, d.row(id))
		}
	}
	if q.Open == "" && len(v.Rows) > 0 {
		q.Open = v.Rows[0].ID
	}
	for _, a := range groupOrder {
		g := groups[a]
		g.Money = sums(money[a])
		v.Groups = append(v.Groups, *g)
	}
	if d.invoices[q.Open] != nil {
		v.Detail = d.detail(q.Open)
	}
	if n := len(d.unmatched); n > 0 {
		c := d.unmatched[0]
		v.Notes = append(v.Notes, fmt.Sprintf("%s in the export with no invoice here, for example %s of %s. Nothing is done with that money.",
			plural(n, "charge", "charges"), c.ID, Money(c.Amount, c.Currency)))
	}
	if d.strayCall > 0 {
		v.Notes = append(v.Notes, plural(d.strayCall, "call", "calls")+" in the log name an invoice that is not in the invoice file. Skipped.")
	}
	v.Verdict, v.Why = d.verdict(v)
	v.Update = d.update(v, groups)
	return v
}

func (d *Desk) verdict(v View) (string, string) {
	if v.Phase == "closed" {
		people := count(v, Hold)
		if people > 0 {
			return "The run is recovered. Keep the old job switched off.",
				plural(people, "invoice still needs", "invoices still need") + " a person, and the desk moves no money for them until then. Every other invoice is settled or with dunning."
		}
		return "The run is recovered. Keep the old job switched off.", "Every invoice is settled or with dunning."
	}
	if v.Phase == "waiting" {
		return "Not finished: some calls still have no proven answer.",
			fmt.Sprintf("%s cannot be decided from an export that runs to %s. Take a fresh one.", plural(count(v, Wait), "invoice", "invoices"), v.Through)
	}
	if v.Phase == "crashed" {
		return "The recovery itself stopped half way.",
			fmt.Sprintf("The worker died at step %d of %d, after the processor acted and before the result was written.", v.Last.DiedAt, v.Steps)
	}
	worst := worstRerun(v)
	if worst == 0 {
		return "A rerun would not charge anyone twice, on this evidence.",
			"It would still leave refunds, wrong amounts and lost ledger writes as they are. The plan below covers those."
	}
	return "Can we rerun the billing job? No, it would charge " + plural(worst, "merchant", "merchants") + " a second time.", d.cause(v.Versions)
}

func worstRerun(v View) int {
	worst := 0
	for _, o := range v.Outcomes[1 : len(v.Outcomes)-1] {
		worst = max(worst, o.Again)
	}
	return worst
}

func (d *Desk) cause(versions []VersionKeys) string {
	var same, changes, varies, unproven *VersionKeys
	for i := range versions {
		switch versions[i].Kind {
		case "same":
			same = &versions[i]
		case "changes":
			changes = &versions[i]
		case "varies":
			varies = &versions[i]
		case "unproven":
			unproven = &versions[i]
		}
	}
	const ledger = "The ledger still shows paid invoices as open, and a rerun trusts the ledger."
	switch {
	case same != nil && changes != nil:
		return fmt.Sprintf("Since %s, worker %s puts something new in the idempotency key on a retry, so the processor sees each retry as a new charge. Rolling back to %s does not help on its own: its keys do not match the ones already used.", changes.Since, changes.Version, same.Version)
	case changes != nil:
		return fmt.Sprintf("Worker %s does not send the same idempotency key twice, so the processor cannot recognise a retry. %s", changes.Version, ledger)
	case varies != nil:
		return fmt.Sprintf("Worker %s does not use one fixed key format, so the processor may not recognise a retry. %s", varies.Version, ledger)
	case unproven != nil:
		return fmt.Sprintf("The log has no retry that shows whether worker %s repeats its idempotency key, so the desk assumes it does not. %s", unproven.Version, ledger)
	}
	return ledger
}

func count(v View, action string) int {
	for _, g := range v.Groups {
		if g.Action == action {
			return g.Count
		}
	}
	return 0
}

func (d *Desk) taken(id string) int64 {
	var n int64
	for _, c := range d.known {
		if c.Invoice == id {
			n += c.Net()
		}
	}
	return n
}

func (d *Desk) row(id string) Row {
	inv, dec := d.invoices[id], d.decisions[id]
	due, _, _ := d.due(inv)
	r := Row{ID: id, Merchant: inv.Merchant, Status: inv.Status, Due: Money(due, inv.Currency), Taken: Money(d.taken(id), inv.Currency),
		Action: dec.Action, Reason: dec.Reason, Release: dec.Releasable}
	if dec.Amount > 0 {
		r.Amount = Money(dec.Amount, inv.Currency)
	}
	return r
}

func (d *Desk) detail(id string) *Detail {
	inv := d.invoices[id]
	_, _, verified := d.due(inv)
	out := &Detail{Row: d.row(id), Billed: Money(inv.Billed, inv.Currency), Verified: verified, Key: d.decisions[id].Key,
		Lines: []TextLine{}, Calls: []TextCall{}, Charges: []TextLine{}}
	for _, l := range d.rated[id].Lines {
		out.Lines = append(out.Lines, TextLine{Label: l.Label, Amount: Money(l.Minor, inv.Currency)})
	}
	for _, c := range d.calls[id] {
		outcome := c.Outcome
		if outcome == "unknown" {
			outcome = "no answer"
		}
		out.Calls = append(out.Calls, TextCall{At: c.At.Format("15:04:05"), Version: c.Version, Key: c.Key, Amount: Money(c.Amount, c.Currency), Outcome: outcome})
	}
	for _, c := range d.known {
		if c.Invoice != id {
			continue
		}
		note := c.Status + " " + c.At.Format("15:04:05")
		if c.Refunded > 0 {
			note += ", returned " + Money(c.Refunded, c.Currency)
		}
		out.Charges = append(out.Charges, TextLine{Label: c.ID, Amount: Money(c.Amount, c.Currency), Note: note})
	}
	return out
}

func (d *Desk) journalTail(n int) []string {
	lines := strings.Split(strings.TrimSpace(string(d.journal)), "\n")
	if len(lines) == 1 && lines[0] == "" {
		return []string{}
	}
	return lines[max(0, len(lines)-n):]
}

// update is the message for people who do not read logs. It repeats counts from the plan and adds none.
func (d *Desk) update(v View, groups map[string]*Group) string {
	var b strings.Builder
	line := func(format string, a ...any) { fmt.Fprintf(&b, format+"\n", a...) }
	line("Billing run update, %s UTC", clock(d.settings.Now))
	line("")
	switch v.Phase {
	case "closed":
		line("The recovery is finished. The old billing job stays off until its fix is released.")
	case "crashed":
		line("The recovery stopped part way and has to be resumed. Finished steps are not sent again.")
	case "waiting":
		line("The first part of the recovery is done. We are waiting for newer data from the processor.")
	default:
		if v.Rounds > 0 {
			line("The first part of the recovery is done. This is what the newer processor data still asks for.")
		} else if v.Stopped != "" {
			line("The run stopped at %s.", v.Stopped)
		}
		if n := worstRerun(v); n > 0 {
			line("We are not rerunning the old job, because it would charge %s twice.", plural(n, "merchant", "merchants"))
		}
	}
	line("")
	say := func(action, one, many string) {
		g := groups[action]
		if g.Count == 0 {
			return
		}
		text := "- " + plural(g.Count, one, many)
		if len(g.Money) > 0 {
			text += " (" + strings.Join(g.Money, ", ") + ")"
		}
		line("%s", text)
	}
	say(Refund, "merchant gets money back", "merchants get money back")
	say(MarkPaid, "invoice is settled but shows as open", "invoices are settled but show as open")
	say(CarryForward, "merchant was charged too little: the rest goes on the next invoice", "merchants were charged too little: the rest goes on the next invoice")
	say(Dunning, "card was declined: normal reminders follow", "cards were declined: normal reminders follow")
	say(RetrySameKey, "charge had no answer and is asked again under the same key", "charges had no answer and are asked again under the same key")
	say(ChargeNew, "merchant has not paid yet and is charged once", "merchants have not paid yet and are charged once")
	say(Wait, "invoice waits for newer processor data", "invoices wait for newer processor data")
	say(Hold, "invoice needs a person to decide", "invoices need a person to decide")
	line("")
	line("Support: if a merchant asks about a double charge, look the invoice up on this desk before promising a refund.")
	return b.String()
}

// CSV is the whole plan as a file. Cells that a spreadsheet would run as a formula are quoted.
func (d *Desk) CSV() ([]byte, error) {
	var b bytes.Buffer
	w := csv.NewWriter(&b)
	rows := [][]string{{"invoice_id", "merchant", "currency", "action", "amount_minor", "idempotency_key", "wait_until", "reason"}}
	for _, id := range d.order {
		dec, inv := d.decisions[id], d.invoices[id]
		until := ""
		if !dec.Until.IsZero() {
			until = dec.Until.Format(time.RFC3339)
		}
		rows = append(rows, []string{plain(id), plain(inv.Merchant), inv.Currency, dec.Action, fmt.Sprint(dec.Amount), plain(dec.Key), until, plain(dec.Reason)})
	}
	err := w.WriteAll(rows)
	return b.Bytes(), err
}

func plain(cell string) string {
	if cell != "" && strings.ContainsRune("=+-@\t\r", rune(cell[0])) {
		return "'" + cell
	}
	return cell
}
