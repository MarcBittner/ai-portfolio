package horizon

import (
	"errors"
	"fmt"
	"sort"
	"strings"
)

// Goal is the question asked. It decides which transactions count, because Postgres keeps a
// separate cutoff for ordinary tables and for the catalogs shared by all databases.
type Goal string

const (
	Space  Goal = "space"  // why do dead rows stay in my table?
	Freeze Goal = "freeze" // why does the age of the oldest transaction ID not fall?
)

const (
	stopAge     = 1<<31 - 1 - 3_000_000 // Postgres refuses new transaction IDs from here
	failsafeAge = 1_600_000_000         // default of vacuum_failsafe_age
	youngTx     = 60                    // seconds: a transaction younger than this is left to finish
)

// Dead counts the dead row versions of one table by the transaction that deleted them.
type Dead struct {
	ByXID   map[int64]int64
	Aborted int64 // written by a transaction that rolled back: removable at once
}

func (d Dead) below(cutoff int64) int64 {
	sum := d.Aborted
	for xid, rows := range d.ByXID {
		if xid < cutoff {
			sum += rows
		}
	}
	return sum
}

// Finding is one suspect: either it holds the cutoff, or it is cleared and Why says so.
type Finding struct {
	ID        string `json:"id"`
	Kind      string `json:"kind"` // session, prepared, slot, replica
	Name      string `json:"name"`
	What      string `json:"what"`
	Why       string `json:"why"`
	XID       int64  `json:"xid"` // 0 when it has none
	Age       int64  `json:"age"`
	Open      int64  `json:"open"`
	OnReplica bool   `json:"on_replica"`
	PID       int    `json:"pid"`

	Action string `json:"action"` // end, cancel, settle, drop, or empty when nothing may be done from here
	Cost   string `json:"cost"`
	SQL    string `json:"sql"`
	Guard  string `json:"guard"`

	Brief      bool  `json:"brief"`       // young: wait for it, there is nothing to release
	Tied       bool  `json:"tied"`        // the next holder sits at the same transaction
	Alone      int64 `json:"alone"`       // rows freed by releasing only this one
	Step       int64 `json:"step"`        // rows freed by releasing it after those above it
	Sum        int64 `json:"sum"`         // rows freed by releasing it and all above it
	NextCutoff int64 `json:"next_cutoff"` // cutoff after that
	NextAge    int64 `json:"next_age"`
}

type Report struct {
	Goal      Goal      `json:"goal"`
	Database  string    `json:"database"`
	Top       int64     `json:"top"`
	Cutoff    int64     `json:"cutoff"`
	CutoffAge int64     `json:"cutoff_age"`
	Removable int64     `json:"removable"`
	Stuck     int64     `json:"stuck"`
	Holders   []Finding `json:"holders"`
	Cleared   []Finding `json:"cleared"`
	Warnings  []string  `json:"warnings"`
	Clear     bool      `json:"clear"`
	FrozenAge int64     `json:"frozen_age"`
	Oldest    Oldest    `json:"oldest"` // the database that sets the limit for the whole server
	IDsLeft   int64     `json:"ids_left"`
	Level     string    `json:"level"` // calm, forced, failsafe, stopped
	FreezeMax int64     `json:"freeze_max"`
	Tables    []Table   `json:"tables"`
}

func quote(s string) string { return "'" + strings.ReplaceAll(s, "'", "''") + "'" }

func oldest(s Snapshot, ages ...*int64) int64 {
	var xid int64
	for _, a := range ages {
		if a != nil && (xid == 0 || s.xid(*a) < xid) {
			xid = s.xid(*a)
		}
	}
	return xid
}

// Diagnose lists what holds the cutoff in the order it must be released. The replica's snapshot
// is optional: without it a busy replica can be blamed but its query cannot be named.
func Diagnose(p Snapshot, replica *Snapshot, goal Goal, dead Dead) (Report, error) {
	if p.InRecovery {
		return Report{}, errors.New("this snapshot was taken on a replica: take it on the primary, and put this one in the replica field")
	}
	if replica != nil && !replica.InRecovery {
		return Report{}, errors.New("the replica field holds a snapshot taken on a primary")
	}
	if goal != Space && goal != Freeze {
		return Report{}, errors.New("unknown question")
	}
	top := p.top()
	r := Report{Goal: goal, Database: p.Database, Top: top, Cutoff: top, Holders: []Finding{}, Cleared: []Finding{},
		Warnings: []string{}, FrozenAge: p.FrozenAge, FreezeMax: p.FreezeMaxAge, Tables: p.Tables}

	add := func(f Finding, holds bool) {
		if f.XID > 0 {
			f.Age = top - f.XID
		}
		switch {
		case !holds:
			r.Cleared = append(r.Cleared, f)
		case f.XID > 0 && f.XID < top:
			r.Holders = append(r.Holders, f)
		}
	}
	reports := len(p.Walsenders) // replicas that send hot_standby_feedback
	for _, x := range p.Slots {
		if x.reports() {
			reports++
		}
	}
	for _, s := range p.Sessions {
		add(session(p, s, goal, false, reports > 0))
	}
	for _, x := range p.Prepared {
		add(prepared(p, x, goal, reports > 0))
	}
	for _, x := range p.Slots {
		if x.reports() && (goal == Space || oldest(p, x.XminAge) == oldest(p, x.XminAge, x.CatalogXminAge)) {
			fs, holds := onReplica(p, speaksFor(replica, x.Name, reports), x.Name, oldest(p, x.XminAge))
			for _, f := range fs {
				f.ID = "slot:" + x.Name + ":" + f.ID
				add(f, holds)
			}
		} else if f, holds, ok := slot(p, x, goal); ok {
			add(f, holds)
		}
	}
	for _, x := range p.Walsenders {
		fs, holds := onReplica(p, speaksFor(replica, "", reports), x.App, p.xid(x.XminAge))
		for _, f := range fs {
			f.ID = fmt.Sprintf("walsender:%d:%d:%s", x.PID, p.xid(x.XminAge), f.ID)
			add(f, holds)
		}
	}

	sort.SliceStable(r.Holders, func(i, j int) bool { return r.Holders[i].XID < r.Holders[j].XID })
	sort.SliceStable(r.Cleared, func(i, j int) bool { return r.Cleared[i].Open > r.Cleared[j].Open })
	r.ladder(top, dead)

	if !p.SeesAll {
		r.Warnings = append(r.Warnings, "The role that took this snapshot cannot see other roles' sessions, so a holder may be missing. Grant it pg_monitor and take the snapshot again.")
	}
	if p.DeferCleanupAge > 0 {
		r.Warnings = append(r.Warnings, fmt.Sprintf("vacuum_defer_cleanup_age is %d. Postgres moves its own cutoff back by that many transactions, and the numbers here leave that out.", p.DeferCleanupAge))
	}
	r.Clear = len(r.Holders) == 0 && p.SeesAll
	r.Oldest = p.Oldest
	if r.Oldest.Age <= p.FrozenAge {
		r.Oldest = Oldest{Name: p.Database, Age: p.FrozenAge}
	}
	r.IDsLeft = max(0, stopAge-r.Oldest.Age)
	switch {
	case r.IDsLeft == 0:
		r.Level = "stopped"
	case r.Oldest.Age >= failsafeAge:
		r.Level = "failsafe"
	case p.FreezeMaxAge > 0 && r.Oldest.Age >= p.FreezeMaxAge:
		r.Level = "forced"
	default:
		r.Level = "calm"
	}
	return r, nil
}

func (r *Report) ladder(top int64, dead Dead) {
	h := r.Holders
	if len(h) > 0 {
		r.Cutoff = h[0].XID
	}
	r.CutoffAge = top - r.Cutoff
	r.Removable = dead.below(r.Cutoff)
	r.Stuck = dead.below(top) - r.Removable
	var before int64
	for i := range h {
		next := top
		if i+1 < len(h) {
			next = h[i+1].XID
			h[i].Tied = next == h[i].XID
		}
		h[i].NextCutoff, h[i].NextAge = next, top-next
		h[i].Sum = dead.below(next) - r.Removable
		h[i].Step = h[i].Sum - before
		before = h[i].Sum
		if i == 0 {
			h[i].Alone = h[i].Sum
		}
	}
}

// reports says that a connected replica sends its oldest transaction through this slot.
func (x Slot) reports() bool {
	return x.Type == "physical" && x.Active && x.XminAge != nil && x.WALStatus != "lost"
}

// speaksFor returns the replica's snapshot only when it was taken on the replica behind this slot.
// A replica without a slot can be told apart only while it is the one replica that reports.
func speaksFor(replica *Snapshot, slot string, reports int) *Snapshot {
	if replica == nil || replica.UsesSlot != slot && (replica.UsesSlot != "" || reports > 1) ||
		slot == "" && reports > 1 {
		return nil
	}
	return replica
}

// relayed explains why work in another database counts here: a replica sends one oldest
// transaction for all databases, and Postgres applies it to every table.
const relayed = "It is in another database, but it has written, and a replica with hot_standby_feedback passes its transaction on. That holds every database on this server, %s too."

func session(s Snapshot, x Session, goal Goal, replica, relay bool) (Finding, bool) {
	f := Finding{
		ID:   fmt.Sprintf("session:%d:%d:%t", x.PID, x.Started, replica),
		Kind: "session", Name: x.App, Open: x.OpenSeconds, OnReplica: replica, PID: x.PID,
		XID:  oldest(s, x.XIDAge, x.XminAge),
		What: fmt.Sprintf("Session %d in database %s, %s", x.PID, x.Database, x.State),
	}
	if f.Name == "" {
		f.Name = fmt.Sprintf("session %d", x.PID)
	}
	if x.State == "active" {
		f.Action, f.SQL = "cancel", fmt.Sprintf("SELECT pg_cancel_backend(%d);", x.PID)
		f.Cost = "The running statement stops with an error and has to be started again."
		f.Guard = "Set a statement_timeout on the role that runs it."
	} else {
		f.Action, f.SQL = "end", fmt.Sprintf("SELECT pg_terminate_backend(%d);", x.PID)
		f.Cost = "The application loses its connection."
		f.Guard = "Set idle_in_transaction_session_timeout on the role, and find the code that leaves the transaction open."
	}
	if x.XIDAge != nil {
		f.Cost += " It has written, and those writes are rolled back."
	} else if x.State != "active" {
		f.Cost += " It has written nothing that could be lost."
	}
	switch {
	case x.Vacuuming:
		f.Why = "This is a VACUUM. Postgres leaves its own transaction out of the cutoff."
		f.Action, f.SQL, f.Cost = "", "", ""
		return f, false
	case f.XID == 0:
		f.Why = "Open, but with no snapshot and no transaction ID, so VACUUM does not wait for it. It can still hold locks."
		return f, false
	case goal == Space && x.Database != s.Database && x.XIDAge != nil && relay:
		f.XID = s.xid(*x.XIDAge)
		f.Why = fmt.Sprintf(relayed, s.Database)
	case goal == Space && x.Database != s.Database:
		f.Why = fmt.Sprintf("Old, but connected to another database. It cannot read tables in %s, so VACUUM there ignores it.", s.Database)
		return f, false
	case x.XIDAge != nil && s.xid(*x.XIDAge) == f.XID:
		f.Why = "It wrote something and never finished. Rows deleted since then must stay until it ends."
	default:
		f.Why = "Its snapshot may still read any row that was deleted after it was taken."
	}
	if !s.AllAges && x.OpenSeconds < youngTx {
		f.Brief = true
		f.Why = fmt.Sprintf("Its transaction has been open for %d s. It holds the cutoff only until it ends.", x.OpenSeconds)
		f.Action, f.SQL, f.Guard, f.Cost = "", "", "", "Nothing to do yet. If it is still here in a minute, take the snapshot again."
		return f, true
	}
	if goal == Freeze && x.Database != s.Database {
		f.Why = "It is in another database, but it can read the catalogs all databases share, and their age counts here too."
	}
	return f, true
}

func prepared(s Snapshot, x Prepared, goal Goal, relay bool) (Finding, bool) {
	f := Finding{
		ID: "prepared:" + x.GID, Kind: "prepared", Name: x.GID, Open: x.OpenSeconds, XID: s.xid(x.XIDAge),
		What:   fmt.Sprintf("Prepared transaction in database %s, owner %s", x.Database, x.Owner),
		Why:    "First half of a two-phase commit. No session owns it, so it does not show in pg_stat_activity and survives a restart.",
		Action: "settle",
		Cost:   "It must end the way its coordinator decided. The wrong choice leaves two systems that disagree.",
		SQL:    fmt.Sprintf("COMMIT PREPARED %s; -- or ROLLBACK PREPARED, as the coordinator recorded", quote(x.GID)),
		Guard:  "Alert on the age of pg_prepared_xacts, and set max_prepared_transactions to 0 where nothing uses it.",
	}
	if x.Database != s.Database {
		f.SQL = fmt.Sprintf("-- connected to database %s\n%s", x.Database, f.SQL)
	}
	if goal == Space && x.Database != s.Database && relay {
		f.Why = fmt.Sprintf(relayed, s.Database)
		return f, true
	}
	if goal == Space && x.Database != s.Database {
		f.Why = fmt.Sprintf("Old, but it belongs to another database, so VACUUM in %s ignores it.", s.Database)
		return f, false
	}
	return f, true
}

func slot(s Snapshot, x Slot, goal Goal) (Finding, bool, bool) {
	data, all := oldest(s, x.XminAge), oldest(s, x.XminAge, x.CatalogXminAge)
	if all == 0 {
		return Finding{}, false, false
	}
	f := Finding{
		ID: "slot:" + x.Name, Kind: "slot", Name: x.Name, XID: all,
		What:  fmt.Sprintf("Replication slot (%s), %s, keeps %s of WAL", x.Type, map[bool]string{true: "in use", false: "not in use"}[x.Active], size(x.KeptWAL)),
		Guard: "Set max_slot_wal_keep_size, and alert on slots that are not in use.",
	}
	if !x.Active {
		f.Action, f.SQL = "drop", fmt.Sprintf("SELECT pg_drop_replication_slot(%s);", quote(x.Name))
		f.Cost = "Whatever reads this slot cannot continue and has to be loaded again from the start."
		if x.Type == "physical" {
			f.Cost = "If the replica comes back after its WAL is gone, it has to be rebuilt."
		}
	}
	if x.WALStatus == "lost" {
		f.Why = "Postgres has already given this slot up, and it no longer counts. Its replica or reader needs a rebuild."
		return f, false, true
	}
	if goal == Space && data == 0 {
		f.Why = fmt.Sprintf("It pins only the system catalogs, not your tables, so dropping it frees no row in %s. The WAL it keeps is a problem of its own.", s.Database)
		return f, false, true
	}
	if goal == Space {
		f.XID = data
	}
	switch {
	case !x.Active && x.Type == "physical":
		f.Why = "Its replica is not connected, and the slot still keeps rows for the last query it reported."
	case !x.Active:
		f.Why = "Nothing reads it, and it pins the system catalogs. Their age counts here as much as your tables do."
	case x.Type == "physical":
		f.Why = "Its replica feeds a logical slot of its own, and that one pins the system catalogs here."
	default:
		f.Why = "Its reader is connected but has not confirmed progress. Mend the reader: a slot in use cannot be dropped."
	}
	return f, true, true
}

// onReplica explains a cutoff that a connected replica reports through hot_standby_feedback. It lists
// each query there, oldest first, because the next one holds as soon as the first is gone.
func onReplica(p Snapshot, replica *Snapshot, name string, xid int64) ([]Finding, bool) {
	f := Finding{
		ID: "unknown", Kind: "replica", Name: name, XID: xid, OnReplica: true,
		What:  "Replica, connected, sends hot_standby_feedback",
		Guard: "Set a statement_timeout for reports on the replica. Turning hot_standby_feedback off moves the cost: long reports there are then cancelled.",
	}
	if replica == nil {
		f.Why = "A query on the replica still needs old rows, and the primary keeps them for it. Without a snapshot of this replica the query has no name."
		f.Cost = "Do not drop the slot: the replica is using it. Take the same snapshot on the replica to name the query."
		same := ""
		for _, x := range p.Prepared {
			if p.xid(x.XIDAge) == xid {
				same = x.GID
			}
		}
		for _, x := range p.Sessions {
			if x.XIDAge != nil && p.xid(*x.XIDAge) == xid {
				same = x.App
				if same == "" {
					same = fmt.Sprintf("session %d", x.PID)
				}
			}
		}
		if same != "" {
			f.Why = fmt.Sprintf("It sits at the same transaction as %s, so the replica may only be repeating it. A snapshot of this replica would tell.", same)
		}
		return []Finding{f}, true
	}
	var queries []Finding
	for _, x := range replica.Sessions {
		if s, _ := session(*replica, x, Freeze, true, false); s.XID > 0 { // feedback covers every database on the replica
			s.Kind = "replica"
			s.What = "On the replica: " + strings.ToLower(s.What[:1]) + s.What[1:]
			if !s.Brief {
				s.Why = "The replica sends hot_standby_feedback, so the primary keeps every row this query may still read. On the primary you see only " + name + "."
				s.SQL = "-- on the replica\n" + s.SQL
				s.Guard = f.Guard
			}
			queries = append(queries, s)
		}
	}
	sort.SliceStable(queries, func(i, j int) bool { return queries[i].XID < queries[j].XID })
	if len(queries) > 0 && queries[0].XID <= xid {
		queries[0].XID = xid
		return queries, true
	}
	for _, x := range replica.Walsenders {
		if replica.xid(x.XminAge) <= xid {
			return further(f, x.App), true
		}
	}
	for _, x := range replica.Slots {
		if x.XminAge != nil && x.WALStatus != "lost" && replica.xid(*x.XminAge) <= xid {
			return further(f, x.Name), true
		}
	}
	f.Why = "No query on the replica needs old rows. It repeats the oldest transaction open on the primary and moves on by itself."
	return []Finding{f}, false
}

func further(f Finding, name string) []Finding {
	f.Why = fmt.Sprintf("No query on this replica needs old rows, but it passes on the oldest transaction of %s, which is fed from it.", name)
	f.Cost = "Do not drop the slot: the replica is using it. Look for the query behind " + name + "."
	return []Finding{f}
}

func size(b int64) string {
	switch {
	case b >= 1<<30:
		return fmt.Sprintf("%.1f GB", float64(b)/(1<<30))
	case b >= 1<<20:
		return fmt.Sprintf("%.0f MB", float64(b)/(1<<20))
	}
	return fmt.Sprintf("%d kB", b>>10)
}

// SettlePrepared refuses to end a prepared transaction against, or without, its coordinator's record.
func SettlePrepared(gid, recorded, asked string) error {
	if asked != "commit" && asked != "rollback" {
		return errors.New("choose commit or roll back")
	}
	if recorded == "" {
		return fmt.Errorf("refused: the coordinator has no decision for %s, and Postgres cannot know it", gid)
	}
	if recorded != asked {
		word := map[string]string{"commit": "COMMIT", "rollback": "ROLLBACK"}
		return fmt.Errorf("refused: the coordinator recorded %s for %s, so the other system has already done its half. %s here would leave the two disagreeing", word[recorded], gid, word[asked])
	}
	return nil
}
