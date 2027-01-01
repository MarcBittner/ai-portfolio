// Package lab runs a real primary and a real replica, builds the incident on them and repairs it.
package lab

import (
	"context"
	"errors"
	"fmt"
	"log"
	"regexp"
	"strconv"
	"strings"
	"sync"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgconn"

	"vacuumhorizon/internal/horizon"
)

// Refusal is an answer for the visitor, not a fault of the server.
type Refusal struct{ Text string }

func (r Refusal) Error() string { return r.Text }

// Run is one VACUUM: what the rules predicted beside what Postgres printed.
type Run struct {
	Goal            horizon.Goal `json:"goal"`
	PredictedCutoff int64        `json:"predicted_cutoff"`
	ActualCutoff    int64        `json:"actual_cutoff"`
	PredictedRows   int64        `json:"predicted_rows"`
	ActualRows      int64        `json:"actual_rows"`
	StuckRows       int64        `json:"stuck_rows"`
	PredictedOldest int64        `json:"predicted_oldest"` // oldest transaction ID left in the database
	ActualOldest    int64        `json:"actual_oldest"`
	AgeBefore       int64        `json:"age_before"`
	AgeAfter        int64        `json:"age_after"`
	Output          string       `json:"output"`
}

type Event struct {
	At   time.Time `json:"at"`
	Kind string    `json:"kind"` // vacuum, release, refused, traffic
	Text string    `json:"text"`
	Run  *Run      `json:"run,omitempty"`
}

type State struct {
	Phase   string         `json:"phase"` // starting, ready, failed
	Gen     int            `json:"gen"`
	BuiltAt time.Time      `json:"built_at"`
	Report  horizon.Report `json:"report"`
	Events  []Event        `json:"events"`
	Table   TableSize      `json:"table"`
}

type TableSize struct {
	Bytes int64 `json:"bytes"`
	Free  int64 `json:"free"`
}

type Lab struct {
	parent string
	turn   chan struct{} // one visitor changes or reads the servers at a time

	mu      sync.Mutex // guards the fields below
	phase   string
	gen     int
	builtAt time.Time

	// Only touched while holding the turn.
	srv     *servers
	held    []*pgx.Conn
	events  []Event
	traffic int
	closed  bool
}

func New(parent string) *Lab {
	return &Lab{parent: parent, turn: make(chan struct{}, 1), phase: "starting"}
}

func (l *Lab) take(ctx context.Context) error {
	ctx, cancel := context.WithTimeout(ctx, 25*time.Second)
	defer cancel()
	select {
	case l.turn <- struct{}{}:
		return nil
	case <-ctx.Done():
		return Refusal{"Another visitor's step is still running. Try again in a moment."}
	}
}

func (l *Lab) give() { <-l.turn }

func (l *Lab) Phase() (string, int) {
	l.mu.Lock()
	defer l.mu.Unlock()
	return l.phase, l.gen
}

func (l *Lab) setPhase(p string) {
	l.mu.Lock()
	defer l.mu.Unlock()
	l.phase = p
	if p == "ready" {
		l.gen++
		l.builtAt = time.Now()
	}
}

// Reset builds the incident again from empty servers. Two visitors who press the button on the
// same lab get one rebuild: seen is the generation their page shows.
func (l *Lab) Reset(ctx context.Context, seen int) error {
	if err := l.take(ctx); err != nil {
		return err
	}
	defer l.give()
	if phase, gen := l.Phase(); l.closed || (phase == "ready" && gen != seen) {
		return nil
	}
	return l.build()
}

func (l *Lab) build() error {
	l.setPhase("starting")
	l.teardown()
	// Not the visitor's context: a closed tab must not leave half a lab.
	ctx, cancel := context.WithTimeout(context.Background(), 60*time.Second)
	defer cancel()
	srv, err := launch(ctx, l.parent)
	if err == nil {
		l.srv = srv
		l.held, err = scene(ctx, srv)
	}
	if err == nil {
		err = l.vacuum(ctx, horizon.Space)
	}
	if err != nil {
		log.Printf("lab: %v", err)
		l.teardown()
		l.setPhase("failed")
		return errors.New("the two Postgres servers did not start")
	}
	l.setPhase("ready")
	go l.watch(srv, time.Now())
	return nil
}

// watch rebuilds the lab when a server dies on its own.
func (l *Lab) watch(srv *servers, since time.Time) {
	select {
	case <-srv.done[0]:
	case <-srv.done[1]:
	}
	l.turn <- struct{}{}
	defer l.give()
	if l.srv != srv {
		return
	}
	log.Print("lab: a Postgres server stopped on its own")
	if time.Since(since) < 30*time.Second { // no loop of rebuilds
		l.teardown()
		l.setPhase("failed")
		return
	}
	_ = l.build()
}

func (l *Lab) teardown() {
	if l.srv != nil {
		srv := l.srv
		l.srv = nil
		srv.stop()
	}
	for _, c := range l.held {
		closeConn(c)
	}
	l.held, l.events, l.traffic = nil, nil, 0
}

func (l *Lab) Close() {
	l.turn <- struct{}{}
	defer l.give()
	l.closed = true
	l.teardown()
	l.setPhase("failed")
}

func (l *Lab) note(kind, text string, run *Run) {
	l.events = append(l.events, Event{At: time.Now(), Kind: kind, Text: text, Run: run})
	if len(l.events) > 40 {
		l.events = l.events[1:]
	}
}

func (l *Lab) ready() error {
	if l.srv == nil {
		return Refusal{"The two Postgres servers are not running. Press Reset sample data."}
	}
	return nil
}

func (l *Lab) State(ctx context.Context, goal horizon.Goal) (State, error) {
	// A page that loads during a build must not wait for it.
	if phase, gen := l.Phase(); phase != "ready" {
		return State{Phase: phase, Gen: gen}, nil
	}
	if err := l.take(ctx); err != nil {
		return State{}, err
	}
	defer l.give()
	l.mu.Lock()
	st := State{Phase: l.phase, Gen: l.gen, BuiltAt: l.builtAt}
	l.mu.Unlock()
	if l.srv == nil {
		return st, nil
	}
	c, err := l.srv.connect(ctx, primaryPort, "shop", "lab")
	if err != nil {
		return st, err
	}
	defer closeConn(c)
	if st.Report, err = l.diagnose(ctx, c, goal); err != nil {
		return st, err
	}
	// Never read orders itself here: a plain SELECT prunes dead versions and would spoil the evidence.
	err = c.QueryRow(ctx, "SELECT pg_relation_size('orders'), (SELECT coalesce(sum(avail), 0)::bigint FROM pg_freespace('orders'))").Scan(&st.Table.Bytes, &st.Table.Free)
	st.Events = append([]Event{}, l.events...)
	return st, err
}

func snapshot(ctx context.Context, c *pgx.Conn) (horizon.Snapshot, error) {
	var raw []byte
	if err := c.QueryRow(ctx, horizon.SnapshotSQL).Scan(&raw); err != nil {
		return horizon.Snapshot{}, err
	}
	return horizon.Parse(raw)
}

// diagnose runs the published query on both servers and counts the dead rows by deleting transaction.
func (l *Lab) diagnose(ctx context.Context, c *pgx.Conn, goal horizon.Goal) (horizon.Report, error) {
	primary, err := snapshot(ctx, c)
	if err != nil {
		return horizon.Report{}, err
	}
	rc, err := l.srv.connect(ctx, replicaPort, "shop", "lab")
	if err != nil {
		return horizon.Report{}, err
	}
	defer closeConn(rc)
	replica, err := snapshot(ctx, rc)
	if err != nil {
		return horizon.Report{}, err
	}
	dead, err := deadRows(ctx, c)
	if err != nil {
		return horizon.Report{}, err
	}
	primary.AllAges, replica.AllAges = true, true
	return horizon.Diagnose(primary, &replica, goal, dead)
}

// deadRows reads every tuple header of orders. Hint bits answer most questions; the commit log the rest.
// The cast from xid to xid8 holds because this lab never uses four billion IDs.
const deadSQL = `
WITH v AS (
  SELECT t_xmin, t_xmax, t_infomask & x'0300'::int AS ins, t_infomask & x'1c80'::int AS del, count(*) AS n
  FROM generate_series(0, pg_relation_size('orders') / 8192 - 1) p, heap_page_items(get_raw_page('orders', p::int))
  WHERE t_xmin IS NOT NULL GROUP BY 1, 2, 3, 4)
SELECT CASE WHEN aborted THEN 0 ELSE t_xmax::text::bigint END, sum(n)::bigint FROM (
  SELECT *, ins = x'0200'::int OR (ins = 0 AND pg_xact_status(t_xmin::text::xid8) = 'aborted') AS aborted,
    del = x'0400'::int OR (del = 0 AND pg_xact_status(t_xmax::text::xid8) = 'committed') AS deleted
  FROM v) s
WHERE aborted OR deleted GROUP BY 1`

func deadRows(ctx context.Context, c *pgx.Conn) (horizon.Dead, error) {
	d := horizon.Dead{ByXID: map[int64]int64{}}
	rows, err := c.Query(ctx, deadSQL)
	if err != nil {
		return d, err
	}
	var xid, n int64
	_, err = pgx.ForEachRow(rows, []any{&xid, &n}, func() error {
		if xid == 0 {
			d.Aborted = n
		} else {
			d.ByXID[xid] = n
		}
		return nil
	})
	return d, err
}

// settled waits for the replica's next report, sent once a second, so that a prediction does not
// rest on a cutoff the replica has already let go.
func (l *Lab) settled(ctx context.Context, c *pgx.Conn, goal horizon.Goal) (horizon.Report, error) {
	ctx, cancel := context.WithTimeout(ctx, 8*time.Second)
	defer cancel()
	var rep horizon.Report
	err := poll(ctx, func() (bool, error) {
		var err error
		if rep, err = l.diagnose(ctx, c, goal); err != nil {
			return false, err
		}
		for _, f := range rep.Cleared {
			if f.Kind == "replica" && f.XID < rep.Cutoff {
				return false, nil
			}
		}
		return true, nil
	})
	if errors.Is(err, errTimeout) {
		err = Refusal{"The replica has not reported its new position yet. Try again in a moment."}
	}
	return rep, err
}

// Vacuum runs the real command and puts the prediction beside its output.
func (l *Lab) Vacuum(ctx context.Context, goal horizon.Goal) error {
	if err := l.take(ctx); err != nil {
		return err
	}
	defer l.give()
	if err := l.ready(); err != nil {
		return err
	}
	return l.vacuum(ctx, goal)
}

var (
	cutoffLine = regexp.MustCompile(`removable cutoff: (\d+)`)
	tuplesLine = regexp.MustCompile(`tuples: (\d+) removed, \d+ remain, (\d+) are dead but not yet removable`)
)

func (l *Lab) vacuum(ctx context.Context, goal horizon.Goal) error {
	c, notices, err := l.noisy(ctx)
	if err != nil {
		return err
	}
	defer closeConn(c)
	rep, err := l.settled(ctx, c, goal)
	if err != nil {
		return err
	}
	run := &Run{Goal: goal, PredictedCutoff: rep.Cutoff, PredictedRows: rep.Removable, AgeBefore: rep.FrozenAge,
		PredictedOldest: max(rep.Top-rep.FrozenAge, rep.Cutoff)}
	sql, about := "VACUUM (VERBOSE) orders", `"shop.public.orders"`
	if goal == horizon.Freeze {
		// The whole database, because one unfrozen table is enough to keep the age up.
		sql, about = "VACUUM (FREEZE, VERBOSE)", `"shop.pg_catalog.pg_database"`
	}
	if _, err = c.Exec(ctx, sql); err != nil {
		return err
	}
	for _, text := range *notices {
		cut, rows := cutoffLine.FindStringSubmatch(text), tuplesLine.FindStringSubmatch(text)
		if cut == nil || rows == nil {
			continue
		}
		if strings.Contains(text, about) {
			run.ActualCutoff, _ = strconv.ParseInt(cut[1], 10, 64)
			run.Output = text
		}
		if strings.Contains(text, `"shop.public.orders"`) {
			run.ActualRows, _ = strconv.ParseInt(rows[1], 10, 64)
			run.StuckRows, _ = strconv.ParseInt(rows[2], 10, 64)
		}
	}
	if run.Output == "" {
		return errors.New("VACUUM printed no cutoff: this lab needs PostgreSQL 15 or newer")
	}
	if err = c.QueryRow(ctx, "SELECT datfrozenxid::text::bigint, age(datfrozenxid) FROM pg_database WHERE datname = 'shop'").Scan(&run.ActualOldest, &run.AgeAfter); err != nil {
		return err
	}
	l.note("vacuum", sql, run)
	return nil
}

func (l *Lab) noisy(ctx context.Context) (*pgx.Conn, *[]string, error) {
	cfg, err := pgx.ParseConfig(fmt.Sprintf("host=%s port=%s user=app dbname=shop application_name=lab", l.srv.dir, primaryPort))
	if err != nil {
		return nil, nil, err
	}
	var notices []string
	cfg.OnNotice = func(_ *pgconn.PgConn, n *pgconn.Notice) { notices = append(notices, n.Message+"\n"+n.Detail) }
	c, err := pgx.ConnectConfig(ctx, cfg)
	return c, &notices, err
}

// Release acts on one finding. It looks the finding up again first, so a page that is out of date,
// or a process ID that now belongs to somebody else, cannot end the wrong thing.
func (l *Lab) Release(ctx context.Context, id, choice string, goal horizon.Goal) (string, error) {
	if err := l.take(ctx); err != nil {
		return "", err
	}
	defer l.give()
	if err := l.ready(); err != nil {
		return "", err
	}
	c, err := l.srv.connect(ctx, primaryPort, "shop", "lab")
	if err != nil {
		return "", err
	}
	defer closeConn(c)
	rep, err := l.diagnose(ctx, c, goal)
	if err != nil {
		return "", err
	}
	f, ok := lookup(rep, id)
	if !ok {
		return "", Refusal{"Already gone: another visitor or the session itself ended it. The list is up to date now."}
	}
	var done string
	switch f.Action {
	case "end", "cancel":
		done, err = l.signal(ctx, c, f)
	case "settle":
		done, err = l.settle(ctx, c, f, choice)
	case "drop":
		_, err = c.Exec(ctx, "SELECT pg_drop_replication_slot($1)", f.Name)
		done = "Dropped slot " + f.Name + "."
	default:
		return "", Refusal{"Nothing can be released here from the primary."}
	}
	if err != nil {
		var no Refusal
		if errors.As(err, &no) {
			l.note("refused", no.Text, nil)
		}
		return "", err
	}
	after, err := l.settled(ctx, c, goal)
	if err != nil {
		return "", err
	}
	if after.Cutoff > rep.Cutoff && len(rep.Holders) > 0 {
		done += fmt.Sprintf(" The cutoff moved from %d to %d.", rep.Cutoff, after.Cutoff)
	} else {
		done += " The cutoff did not move."
	}
	l.note("release", done, nil)
	return done, nil
}

func lookup(rep horizon.Report, id string) (horizon.Finding, bool) {
	for _, f := range append(append([]horizon.Finding{}, rep.Holders...), rep.Cleared...) {
		if f.ID == id {
			return f, true
		}
	}
	return horizon.Finding{}, false
}

func (l *Lab) signal(ctx context.Context, c *pgx.Conn, f horizon.Finding) (string, error) {
	where := ""
	if f.OnReplica {
		rc, err := l.srv.connect(ctx, replicaPort, "shop", "lab")
		if err != nil {
			return "", err
		}
		defer closeConn(rc)
		c, where = rc, " on the replica"
	}
	fn, word := "pg_terminate_backend", "Ended session "
	if f.Action == "cancel" {
		fn, word = "pg_cancel_backend", "Cancelled the query of session "
	}
	if _, err := c.Exec(ctx, "SELECT "+fn+"($1)", f.PID); err != nil {
		return "", err
	}
	wait, cancel := context.WithTimeout(ctx, 5*time.Second)
	defer cancel()
	err := poll(wait, func() (bool, error) {
		var gone bool
		err := c.QueryRow(ctx, `SELECT NOT EXISTS (SELECT FROM pg_stat_activity WHERE pid = $1
			AND (backend_xid IS NOT NULL OR backend_xmin IS NOT NULL OR state LIKE 'idle in transaction%'))`, f.PID).Scan(&gone)
		return gone, err
	})
	if errors.Is(err, errTimeout) {
		return "", Refusal{fmt.Sprintf("Session %d was told to stop and has not stopped yet.", f.PID)}
	}
	return fmt.Sprintf("%s%d (%s)%s.", word, f.PID, f.Name, where), err
}

// settle asks the coordinator in the billing database before it touches a prepared transaction.
func (l *Lab) settle(ctx context.Context, c *pgx.Conn, f horizon.Finding, choice string) (string, error) {
	b, err := l.srv.connect(ctx, primaryPort, "billing", "lab")
	if err != nil {
		return "", err
	}
	defer closeConn(b)
	var outcome string
	if err = b.QueryRow(ctx, "SELECT outcome FROM decisions WHERE gid = $1", f.Name).Scan(&outcome); err != nil && !errors.Is(err, pgx.ErrNoRows) {
		return "", err
	}
	if err = horizon.SettlePrepared(f.Name, outcome, choice); err != nil {
		return "", Refusal{strings.ToUpper(err.Error()[:1]) + err.Error()[1:] + "."}
	}
	verb, past := "COMMIT", "Committed "
	if choice == "rollback" {
		verb, past = "ROLLBACK", "Rolled back "
	}
	_, err = c.Exec(ctx, verb+" PREPARED '"+strings.ReplaceAll(f.Name, "'", "''")+"'")
	return past + f.Name + ", as the coordinator recorded.", err
}

// Traffic lets customers change more orders, which leaves that many more dead rows.
func (l *Lab) Traffic(ctx context.Context) error {
	if err := l.take(ctx); err != nil {
		return err
	}
	defer l.give()
	if err := l.ready(); err != nil {
		return err
	}
	if l.traffic >= trafficLimit {
		return Refusal{fmt.Sprintf("That is %d rounds of new orders, the limit of this lab. Press Reset sample data to go on.", trafficLimit)}
	}
	c, err := l.srv.connect(ctx, primaryPort, "shop", "lab")
	if err != nil {
		return err
	}
	defer closeConn(c)
	from := 1 + batchA + batchB + batchC + (l.traffic%6)*trafficRows
	if _, err = c.Exec(ctx, "UPDATE orders SET status = 'refunded' WHERE id BETWEEN $1 AND $2", from, from+trafficRows-1); err != nil {
		return err
	}
	l.traffic++
	l.note("traffic", fmt.Sprintf("Customers changed %d more orders, so %d more row versions are dead.", trafficRows, trafficRows), nil)
	return nil
}
