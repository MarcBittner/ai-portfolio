package store

import (
	"context"

	"github.com/jackc/pgx/v5"

	"signoffdesk/plan"
)

type step struct {
	set, value string
	sign       string
}

type sample struct {
	name, about string
	steps       []step
}

func sets(kv ...string) []step {
	var out []step
	for i := 0; i < len(kv); i += 2 {
		out = append(out, step{set: kv[i], value: kv[i+1]})
	}
	return out
}

func signs(ids ...string) []step {
	var out []step
	for _, id := range ids {
		out = append(out, step{sign: id})
	}
	return out
}

func join(parts ...[]step) []step {
	var out []step
	for _, p := range parts {
		out = append(out, p...)
	}
	return out
}

var samples = []sample{
	{"Home Dialysis Support Model", "Voluntary. Pays kidney practices a monthly amount to help people start dialysis at home.", join(
		sets(
			"participation", "voluntary", "agreement", "participation", "expected", "180", "risk", "two_sided",
			"announce", "2027-02-15", "apps_open", "2027-03-01", "apps_close", "2027-05-14", "perf_start", "2028-01-01", "perf_end", "2031-12-31",
			"agreements_due", "2027-09-15",
			"alignment", "prospective", "alignment_list", "2027-11-15", "aligned", "42000", "cost_sharing", "no",
			"payment_route", "outside", "first_payment", "2028-02-15", "pbpm", "95.00", "ceiling", "260.00", "guarantee", "yes",
			"help_desk", "2027-03-01", "first_data", "2027-12-10",
			"comparison", "matched", "baseline", "2027-06-30"),
		signs("participants", "beneficiaries", "operations", "evaluation"),
		// The period grew by a year after Evaluation had signed.
		sets("perf_end", "2032-12-31"),
		signs("timeline", "payment"),
	)},
	{"Joint Replacement Episode Model", "Mandatory. Hospitals in chosen areas answer for the cost and quality of a hip or knee replacement.", join(
		sets(
			"participation", "mandatory", "agreement", "regulation", "expected", "740", "risk", "two_sided",
			"announce", "2027-04-01", "perf_start", "2028-01-01", "perf_end", "2032-12-31",
			"alignment", "retrospective", "aligned", "310000", "cost_sharing", "yes", "notice", "2027-10-15",
			"payment_route", "claims", "first_payment", "2028-01-15", "pbpm", "12.50", "ceiling", "240.00", "guarantee", "yes",
			"change_request", "2027-06-15", "help_desk", "2027-09-01", "first_data", "2028-02-01",
			"comparison", "matched"),
		signs("timeline", "participants", "beneficiaries", "payment"),
	)},
}

func seed(ctx context.Context, tx pgx.Tx, room string) error {
	for _, sm := range samples {
		var id int64
		if err := tx.QueryRow(ctx, `insert into plans (room, name, about) values ($1, $2, $3) returning id`, room, sm.name, sm.about).Scan(&id); err != nil {
			return err
		}
		for _, st := range sm.steps {
			p, err := load(ctx, tx, room, id, "")
			if err != nil {
				return err
			}
			if st.sign != "" {
				sec, _ := plan.FindSection(st.sign)
				if err := sign(ctx, tx, p, sec, p.Revision, sec.Lead); err != nil {
					return err
				}
				continue
			}
			q, _ := plan.FindQuestion(st.set)
			sec, _ := plan.FindSection(q.Section)
			if _, err := save(ctx, tx, p, st.set, st.value, sec.Lead); err != nil {
				return err
			}
		}
	}
	return nil
}
