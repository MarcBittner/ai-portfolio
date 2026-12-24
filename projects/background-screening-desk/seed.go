package main

import (
	"context"
	"time"

	"github.com/jackc/pgx/v5"
)

type seedRecord struct {
	check                                  int
	court, number, name, dob, offense, how string
	years                                  int
}

type seedOrder struct {
	name, dob, state, position string
	age                        int
	signed                     bool
	records                    []seedRecord
}

var kinds = []string{"County criminal", "Employment verification", "Education", "Motor vehicle"}

// All people, courts and cases are invented.
var seeds = []seedOrder{
	{"Jordan Reyes", "1993-04-12", "TX", "Delivery driver", 1, false, []seedRecord{
		{3, "Alder County Municipal Court", "TR-18-0442", "Jordan Reyes", "1993-04-12", "Driving on a suspended licence", "convicted", 3},
		{0, "Alder County District Court", "CR-13-1187", "Jordan Reyes", "1993-04-12", "Disorderly conduct", "dismissed", 11},
	}},
	{"Sam Okafor", "1988-11-02", "TX", "Warehouse lead", 4, true, []seedRecord{
		{0, "Birch County District Court", "CR-21-3308", "Sam Okafor", "1988-11-02", "Theft under 750 dollars", "convicted", 4},
		{0, "Cedar County Court", "CR-19-0071", "Sam Okafor", "1971-06-30", "Assault", "convicted", 6},
		{0, "Cedar County Court", "CR-22-5120", "Samuel Okafor", "", "Criminal mischief", "convicted", 2},
	}},
	{"Priya Natarajan", "1996-02-19", "CA", "Pharmacy technician", 2, true, []seedRecord{
		{0, "Dogwood Superior Court", "M-15-9021", "Priya Natarajan", "1996-02-19", "Petty theft", "convicted", 9},
		{0, "Dogwood Superior Court", "M-20-1145", "Priya Natarajan", "1996-02-19", "Trespass", "expunged", 5},
	}},
	{"Luis Hartmann", "1979-08-25", "NY", "Account manager", 6, true, nil},
	{"Dana Whitfield", "1990-05-07", "OH", "Home care aide", 3, false, nil},
}

func (s store) reset(ctx context.Context) error {
	return pgx.BeginFunc(ctx, s.db, func(tx pgx.Tx) error {
		// The lock keeps two visitors pressing reset at once from seeding twice.
		if _, err := tx.Exec(ctx, `SELECT pg_advisory_xact_lock(1)`); err != nil {
			return err
		}
		if _, err := tx.Exec(ctx, `TRUNCATE candidates, orders, consents, checks, records, events RESTART IDENTITY CASCADE`); err != nil {
			return err
		}
		now := time.Now()
		for _, o := range seeds {
			var cand, order int
			if err := tx.QueryRow(ctx, `INSERT INTO candidates (name, dob, state) VALUES ($1,$2::date,$3) RETURNING id`, o.name, o.dob, o.state).Scan(&cand); err != nil {
				return err
			}
			stage := "awaiting_consent"
			if o.signed {
				stage = "review"
			}
			if err := tx.QueryRow(ctx, `INSERT INTO orders (candidate_id, position, stage, opened_at) VALUES ($1,$2,$3,$4) RETURNING id`,
				cand, o.position, stage, now.AddDate(0, 0, -o.age)).Scan(&order); err != nil {
				return err
			}
			ids := make([]int, len(kinds))
			for i, k := range kinds {
				if err := tx.QueryRow(ctx, `INSERT INTO checks (order_id, kind) VALUES ($1,$2) RETURNING id`, order, k).Scan(&ids[i]); err != nil {
					return err
				}
			}
			for _, r := range o.records {
				if _, err := tx.Exec(ctx, `INSERT INTO records (check_id, court, case_number, name_on_record, dob_on_record, offense, disposition, disposed_on)
				        VALUES ($1,$2,$3,$4,NULLIF($5,'')::date,$6,$7,$8::date)`,
					ids[r.check], r.court, r.number, r.name, r.dob, r.offense, r.how, now.AddDate(-r.years, 0, 0).Format(day)); err != nil {
					return err
				}
			}
			if o.signed {
				if _, err := tx.Exec(ctx, `UPDATE checks ch SET status = CASE WHEN EXISTS (SELECT 1 FROM records r WHERE r.check_id = ch.id) THEN 'records' ELSE 'clear' END WHERE order_id = $1`, order); err != nil {
					return err
				}
				if _, err := tx.Exec(ctx, `INSERT INTO consents VALUES ($1,$2,$3,$4)`, order, o.name, disclosureVersion, now.AddDate(0, 0, -o.age)); err != nil {
					return err
				}
			}
			if _, err := tx.Exec(ctx, `INSERT INTO events (order_id, at, actor, what) VALUES ($1,$2,'recruiter','Ordered the screening package.')`, order, now.AddDate(0, 0, -o.age)); err != nil {
				return err
			}
			if o.signed {
				if _, err := tx.Exec(ctx, `INSERT INTO events (order_id, at, actor, what) VALUES ($1,$2,'candidate','Signed disclosure and authorization. Searches ran.')`, order, now.AddDate(0, 0, -o.age)); err != nil {
					return err
				}
			}
		}
		return nil
	})
}
