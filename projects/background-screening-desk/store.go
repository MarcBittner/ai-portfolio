package main

import (
	"context"
	_ "embed"
	"errors"
	"fmt"
	"strings"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

//go:embed schema.sql
var schema string

const disclosureVersion = "2026-01"

// waitDays is a common practice, not a number set by the statute.
const waitDays = 5

// refused is a business rule saying no; its text is shown to the user.
type refused string

func (e refused) Error() string { return string(e) }

var errNotFound = errors.New("no such order")

type store struct{ db *pgxpool.Pool }

const queueSQL = `
SELECT o.id, c.name, c.state, o.position, o.stage, o.disputed,
       GREATEST(0, EXTRACT(day FROM $1::timestamptz - o.opened_at))::int AS age_days,
       COALESCE(to_char(o.wait_until, 'YYYY-MM-DD'), '') AS wait_until,
       COALESCE(k.checks, '{}') AS checks,
       COALESCE(k.records, 0) AS records
FROM orders o
JOIN candidates c ON c.id = o.candidate_id
LEFT JOIN LATERAL (
  SELECT array_agg(ch.kind || ':' || ch.status ORDER BY ch.id) AS checks,
         sum((SELECT count(*) FROM records r WHERE r.check_id = ch.id))::int AS records
  FROM checks ch WHERE ch.order_id = o.id
) k ON true
ORDER BY (o.stage IN ('cleared','final_adverse')), o.opened_at, o.id`

type Row struct {
	ID        int      `json:"id"`
	Name      string   `json:"name"`
	State     string   `json:"state"`
	Position  string   `json:"position"`
	Stage     string   `json:"stage"`
	Disputed  bool     `json:"disputed"`
	AgeDays   int      `json:"age_days"`
	WaitUntil string   `json:"wait_until"`
	Checks    []string `json:"checks"`
	Records   int      `json:"records"`
}

func (s store) queue(ctx context.Context) ([]Row, error) {
	rows, err := s.db.Query(ctx, queueSQL, time.Now())
	if err != nil {
		return nil, err
	}
	return pgx.CollectRows(rows, pgx.RowToStructByPos[Row])
}

type Check struct {
	Kind    string   `json:"kind"`
	Status  string   `json:"status"`
	Records []Record `json:"records"`
}

type Event struct {
	At    string `json:"at"`
	Actor string `json:"actor"`
	What  string `json:"what"`
}

type Order struct {
	ID        int       `json:"id"`
	Candidate Candidate `json:"candidate"`
	Position  string    `json:"position"`
	Stage     string    `json:"stage"`
	Disputed  bool      `json:"disputed"`
	WaitUntil string    `json:"wait_until"`
	Notice    string    `json:"notice"`
	SignedBy  string    `json:"signed_by"`
	Checks    []Check   `json:"checks"`
	Events    []Event   `json:"events"`
}

type querier interface {
	Query(context.Context, string, ...any) (pgx.Rows, error)
	QueryRow(context.Context, string, ...any) pgx.Row
}

func load(ctx context.Context, q querier, id int, lock bool) (*Order, error) {
	sql := `SELECT o.id, c.name, to_char(c.dob,'YYYY-MM-DD'), c.state, o.position, o.stage, o.disputed,
	        COALESCE(to_char(o.wait_until,'YYYY-MM-DD'),''), o.notice,
	        COALESCE((SELECT typed_name FROM consents WHERE order_id = o.id),'')
	        FROM orders o JOIN candidates c ON c.id = o.candidate_id WHERE o.id = $1`
	if lock {
		sql += " FOR UPDATE OF o"
	}
	o := &Order{Checks: []Check{}, Events: []Event{}}
	err := q.QueryRow(ctx, sql, id).Scan(&o.ID, &o.Candidate.Name, &o.Candidate.DOB, &o.Candidate.State,
		&o.Position, &o.Stage, &o.Disputed, &o.WaitUntil, &o.Notice, &o.SignedBy)
	if errors.Is(err, pgx.ErrNoRows) {
		return nil, errNotFound
	}
	if err != nil {
		return nil, err
	}
	rows, err := q.Query(ctx, `SELECT ch.id, ch.kind, ch.status, r.id, r.court, r.case_number, r.name_on_record,
	        COALESCE(to_char(r.dob_on_record,'YYYY-MM-DD'),''), r.offense, r.disposition, to_char(r.disposed_on,'YYYY-MM-DD'),
	        COALESCE(r.reviewer_decision,''), r.reviewer_reason
	        FROM checks ch LEFT JOIN records r ON r.check_id = ch.id WHERE ch.order_id = $1 ORDER BY ch.id, r.id`, id)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	last := 0
	for rows.Next() {
		var cid int
		var kind, status string
		var rid *int
		var f [9]*string
		if err := rows.Scan(&cid, &kind, &status, &rid, &f[0], &f[1], &f[2], &f[3], &f[4], &f[5], &f[6], &f[7], &f[8]); err != nil {
			return nil, err
		}
		if cid != last {
			o.Checks = append(o.Checks, Check{Kind: kind, Status: status, Records: []Record{}})
			last = cid
		}
		if rid != nil {
			r := Record{ID: *rid, Court: *f[0], CaseNumber: *f[1], NameOnRecord: *f[2], DOBOnRecord: *f[3],
				Offense: *f[4], Disposition: *f[5], DisposedOn: *f[6], ReviewerDecision: *f[7], ReviewerReason: *f[8]}
			r.Verdict, r.Why = Decide(o.Candidate, r, time.Now())
			c := &o.Checks[len(o.Checks)-1]
			c.Records = append(c.Records, r)
		}
	}
	if err := rows.Err(); err != nil {
		return nil, err
	}
	ev, err := q.Query(ctx, `SELECT to_char(at AT TIME ZONE 'UTC','YYYY-MM-DD HH24:MI "UTC"'), actor, what FROM events WHERE order_id = $1 ORDER BY id`, id)
	if err != nil {
		return nil, err
	}
	o.Events, err = pgx.CollectRows(ev, pgx.RowToStructByPos[Event])
	return o, err
}

func (o *Order) records() (report, open []Record) {
	for _, c := range o.Checks {
		for _, r := range c.Records {
			switch r.Verdict {
			case Report:
				report = append(report, r)
			case Review:
				open = append(open, r)
			}
		}
	}
	return report, open
}

// change locks the order row so two people cannot move the same order at once.
func (s store) change(ctx context.Context, id int, fn func(pgx.Tx, *Order) (actor, what string, err error)) error {
	return pgx.BeginFunc(ctx, s.db, func(tx pgx.Tx) error {
		o, err := load(ctx, tx, id, true)
		if err != nil {
			return err
		}
		actor, what, err := fn(tx, o)
		if err != nil {
			return err
		}
		_, err = tx.Exec(ctx, `INSERT INTO events (order_id, actor, what) VALUES ($1,$2,$3)`, id, actor, what)
		return err
	})
}

func (s store) sign(ctx context.Context, id int, typed string, agreed bool) error {
	return s.change(ctx, id, func(tx pgx.Tx, o *Order) (string, string, error) {
		if o.Stage != "awaiting_consent" {
			return "", "", refused("This authorization is already signed.")
		}
		if !agreed {
			return "", "", refused("Tick the box to authorize the report.")
		}
		if !strings.EqualFold(strings.Join(strings.Fields(typed), " "), o.Candidate.Name) {
			return "", "", refused("Type your full name exactly as " + o.Candidate.Name + ".")
		}
		if _, err := tx.Exec(ctx, `INSERT INTO consents VALUES ($1,$2,$3,now())`, id, typed, disclosureVersion); err != nil {
			return "", "", err
		}
		// Simulated searches: results for this order are already seeded and appear only after consent.
		if _, err := tx.Exec(ctx, `UPDATE checks ch SET status = CASE WHEN EXISTS (SELECT 1 FROM records r WHERE r.check_id = ch.id) THEN 'records' ELSE 'clear' END WHERE order_id = $1`, id); err != nil {
			return "", "", err
		}
		_, err := tx.Exec(ctx, `UPDATE orders SET stage = 'review' WHERE id = $1`, id)
		return "candidate", "Signed disclosure and authorization (version " + disclosureVersion + "). Searches ran.", err
	})
}

func (s store) decide(ctx context.Context, id, record int, decision, reason string) error {
	return s.change(ctx, id, func(tx pgx.Tx, o *Order) (string, string, error) {
		if o.Stage != "review" {
			return "", "", refused("Records can only be decided while the order is in review.")
		}
		reason = strings.TrimSpace(reason)
		if (decision != "include" && decision != "exclude") || len(reason) < 5 || len(reason) > 200 {
			return "", "", refused("Choose include or exclude and give a reason of 5 to 200 characters.")
		}
		var number string
		err := tx.QueryRow(ctx, `UPDATE records SET reviewer_decision = $3, reviewer_reason = $4
		        WHERE id = $2 AND check_id IN (SELECT id FROM checks WHERE order_id = $1) RETURNING case_number`, id, record, decision, reason).Scan(&number)
		if errors.Is(err, pgx.ErrNoRows) {
			err = errors.New("no such record on this order")
		}
		return "reviewer", fmt.Sprintf("Marked case %s %s: %s", number, decision, reason), err
	})
}

func (s store) clear(ctx context.Context, id int) error {
	return s.change(ctx, id, func(tx pgx.Tx, o *Order) (string, string, error) {
		report, open := o.records()
		if o.Stage != "review" || len(open) > 0 || len(report) > 0 {
			return "", "", refused("Only an order in review with nothing left to report or decide can be cleared.")
		}
		_, err := tx.Exec(ctx, `UPDATE orders SET stage = 'cleared' WHERE id = $1`, id)
		return "reviewer", "Cleared. Report sent to the employer.", err
	})
}

func (s store) preAdverse(ctx context.Context, id int, notice string) error {
	return s.change(ctx, id, func(tx pgx.Tx, o *Order) (string, string, error) {
		report, open := o.records()
		switch {
		case o.Stage != "review":
			return "", "", refused("A pre-adverse notice can only be sent from review.")
		case len(open) > 0:
			return "", "", refused("Decide the records marked for review first.")
		case len(report) == 0:
			return "", "", refused("There is nothing reportable, so no adverse action applies.")
		}
		if err := grounded(notice, report, template(o.Candidate, report)); err != nil {
			return "", "", refused("The notice does not match the report: " + err.Error() + ".")
		}
		until := AddBusinessDays(time.Now(), waitDays).Format(day)
		_, err := tx.Exec(ctx, `UPDATE orders SET stage = 'pre_adverse', notice = $2, notice_sent_at = now(), wait_until = $3::date WHERE id = $1`, id, notice, until)
		return "reviewer", "Sent pre-adverse notice. Waiting period ends " + until + ".", err
	})
}

func (s store) dispute(ctx context.Context, id int, open bool) error {
	return s.change(ctx, id, func(tx pgx.Tx, o *Order) (string, string, error) {
		if o.Stage != "pre_adverse" || o.Disputed == open {
			return "", "", refused("There is no dispute to change on this order.")
		}
		_, err := tx.Exec(ctx, `UPDATE orders SET disputed = $2 WHERE id = $1`, id, open)
		if open {
			return "candidate", "Opened a dispute. The final notice is paused.", err
		}
		return "reviewer", "Reinvestigated and closed the dispute.", err
	})
}

// skipWait stands in for the passing of time so a visitor can finish the flow.
func (s store) skipWait(ctx context.Context, id int) error {
	return s.change(ctx, id, func(tx pgx.Tx, o *Order) (string, string, error) {
		if o.Stage != "pre_adverse" {
			return "", "", refused("There is no waiting period on this order.")
		}
		_, err := tx.Exec(ctx, `UPDATE orders SET wait_until = current_date - 1 WHERE id = $1`, id)
		return "demo clock", "Skipped ahead past the waiting period.", err
	})
}

func (s store) finalAdverse(ctx context.Context, id int) error {
	return s.change(ctx, id, func(tx pgx.Tx, o *Order) (string, string, error) {
		switch {
		case o.Stage != "pre_adverse":
			return "", "", refused("Send the pre-adverse notice first.")
		case o.Disputed:
			return "", "", refused("The candidate has an open dispute.")
		case o.WaitUntil >= time.Now().UTC().Format(day):
			return "", "", refused("The waiting period runs until " + o.WaitUntil + ".")
		}
		_, err := tx.Exec(ctx, `UPDATE orders SET stage = 'final_adverse' WHERE id = $1`, id)
		return "reviewer", "Sent final adverse action notice.", err
	})
}
