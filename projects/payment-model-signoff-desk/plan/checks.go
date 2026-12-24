package plan

import (
	"fmt"
	"time"
)

// Check is one house rule. Rule is the sentence the screen shows.
type Check struct {
	ID, Section, Title, Rule string
	run                      func(*reader) (Outcome, string)
}

func daysBetween(a, b time.Time) int { return int(b.Sub(a).Hours() / 24) }

// monthsTouched counts calendar months from the first to the last, both included.
func monthsTouched(a, b time.Time) int64 {
	return int64((b.Year()-a.Year())*12 + int(b.Month()) - int(a.Month()) + 1)
}

// lead passes when early falls at least days before late.
func lead(r *reader, early, late string, days int) (Outcome, string) {
	e, l := r.date(early), r.date(late)
	name, other := byID[early].Label, byID[late].Label
	got := daysBetween(e, l)
	if got >= days {
		return Pass, fmt.Sprintf("“%s” (%s) is %s “%s” (%s).", name, showDate(e), ahead(got), other, showDate(l))
	}
	limit := l.AddDate(0, 0, -days)
	return Fail, fmt.Sprintf("“%s” is %s. The latest that works is %s, %s “%s” (%s).", name, showDate(e), showDate(limit), ahead(days), other, showDate(l))
}

func ahead(days int) string {
	switch days {
	case 0:
		return "the same day as"
	case 1:
		return "1 day before"
	}
	return group(int64(days)) + " days before"
}

var Checks = []Check{
	{"end_after_start", "timeline", "The period ends after it starts", "The performance period ends after the day it starts.", func(r *reader) (Outcome, string) {
		return lead(r, "perf_start", "perf_end", 1)
	}},
	{"announced_first", "timeline", "Announced in time", "A voluntary model is announced on or before the day applications open. A mandatory model is announced at least 180 days before the performance period starts.", func(r *reader) (Outcome, string) {
		if voluntary(r) {
			return lead(r, "announce", "apps_open", 0)
		}
		return lead(r, "announce", "perf_start", 180)
	}},
	{"application_window", "timeline", "Applicants get 60 days", "A voluntary model takes applications for at least 60 days.", func(r *reader) (Outcome, string) {
		if !voluntary(r) && len(r.gaps) == 0 {
			return NotNeeded, "The model is mandatory, so there is no application window."
		}
		open, shut := r.date("apps_open"), r.date("apps_close")
		got := daysBetween(open, shut)
		if got >= 60 {
			return Pass, fmt.Sprintf("Applications are open for %d days.", got)
		}
		return Fail, fmt.Sprintf("Applications are open for %d days. They need to stay open until %s.", max(got, 0), showDate(open.AddDate(0, 0, 60)))
	}},

	{"agreement_fits", "participants", "The agreement fits the participation", "A voluntary model has an agreement to sign. A mandatory model has none, because the regulation sets the terms.", func(r *reader) (Outcome, string) {
		vol, reg := voluntary(r), r.choice("agreement") == "regulation"
		switch {
		case vol && reg:
			return Fail, "The model is voluntary, but no agreement is chosen for participants to sign."
		case !vol && !reg:
			return Fail, "The model is mandatory, but an agreement is still chosen. The regulation sets the terms."
		}
		return Pass, "Participation and agreement match."
	}},
	{"selection_time", "participants", "120 days to select applicants", "Applications for a voluntary model close at least 120 days before the performance period starts.", func(r *reader) (Outcome, string) {
		if !voluntary(r) && len(r.gaps) == 0 {
			return NotNeeded, "The model is mandatory, so nobody is selected."
		}
		return lead(r, "apps_close", "perf_start", 120)
	}},
	{"agreements_before_start", "participants", "Agreements signed 30 days ahead", "Agreements are signed after applications close and at least 30 days before the performance period starts.", func(r *reader) (Outcome, string) {
		if !voluntary(r) && len(r.gaps) == 0 {
			return NotNeeded, "The model is mandatory, so no agreements are signed."
		}
		if out, why := lead(r, "agreements_due", "perf_start", 30); out == Fail {
			return out, why
		}
		if out, _ := lead(r, "apps_close", "agreements_due", 1); out == Fail {
			return Fail, fmt.Sprintf("Agreements are signed by %s, before applications close on %s.", showDate(r.date("agreements_due")), showDate(r.date("apps_close")))
		}
		return lead(r, "agreements_due", "perf_start", 30)
	}},

	{"list_before_start", "beneficiaries", "Alignment list 30 days ahead", "With prospective alignment, participants get the first alignment list at least 30 days before the performance period starts.", func(r *reader) (Outcome, string) {
		if !prospective(r) && len(r.gaps) == 0 {
			return NotNeeded, "Alignment is retrospective, so no list goes out ahead of the start."
		}
		return lead(r, "alignment_list", "perf_start", 30)
	}},
	{"notice_before_start", "beneficiaries", "Beneficiaries told 60 days ahead", "When cost sharing changes, beneficiaries are told by mail at least 60 days before the performance period starts.", func(r *reader) (Outcome, string) {
		if !costShare(r) && len(r.gaps) == 0 {
			return NotNeeded, "Cost sharing does not change, so no notice is mailed."
		}
		return lead(r, "notice", "perf_start", 60)
	}},

	{"first_payment_after_start", "payment", "No payment before the start", "The first payment falls on or after the day the performance period starts.", func(r *reader) (Outcome, string) {
		s, p := r.date("perf_start"), r.date("first_payment")
		if p.Before(s) {
			return Fail, fmt.Sprintf("The first payment is %s, but the performance period starts on %s.", showDate(p), showDate(s))
		}
		return Pass, fmt.Sprintf("The first payment comes %d days after the performance period starts.", daysBetween(s, p))
	}},
	{"spend_ceiling", "payment", "Spending stays under the ceiling", "Aligned beneficiaries, times the monthly payment, times the calendar months in the performance period, stays within the spending ceiling.", func(r *reader) (Outcome, string) {
		n, rate, limit := r.whole("aligned"), r.cents("pbpm"), r.cents("ceiling")*1_000_000
		s, e := r.date("perf_start"), r.date("perf_end")
		if !e.After(s) {
			return Fail, "The performance period has no length, so spending cannot be worked out."
		}
		m := monthsTouched(s, e)
		sum := fmt.Sprintf("%s people x %s x %d months = %s", group(n), dollars(rate), m, dollars(n*rate*m))
		if n*rate*m > limit {
			return Fail, fmt.Sprintf("%s, which is %s over the ceiling of %s.", sum, dollars(n*rate*m-limit), dollars(limit))
		}
		return Pass, fmt.Sprintf("%s, which leaves %s under the ceiling.", sum, dollars(limit-n*rate*m))
	}},
	{"risk_guarantee", "payment", "Two-sided risk has a guarantee", "When participants can owe money back, a repayment guarantee is required.", func(r *reader) (Outcome, string) {
		if !twoSided(r) && len(r.gaps) == 0 {
			return NotNeeded, "Participants never owe money back, so no guarantee is needed."
		}
		if r.choice("guarantee") != "yes" {
			return Fail, "Risk is two-sided, but no repayment guarantee is required."
		}
		return Pass, "Risk is two-sided and a repayment guarantee is required."
	}},

	{"claims_change_lead", "operations", "270 days for the claims system", "When payments go through claims, the claims system change request is filed at least 270 days before the first payment.", func(r *reader) (Outcome, string) {
		if !throughClaims(r) && len(r.gaps) == 0 {
			return NotNeeded, "Payments are made outside claims, so the claims system does not change."
		}
		return lead(r, "change_request", "first_payment", 270)
	}},
	{"help_desk_ready", "operations", "Help desk open for the first question", "The help desk opens on or before the day applications open, or before the performance period starts for a mandatory model.", func(r *reader) (Outcome, string) {
		if voluntary(r) {
			return lead(r, "help_desk", "apps_open", 0)
		}
		return lead(r, "help_desk", "perf_start", 1)
	}},
	{"data_after_list", "operations", "Data follows the alignment list", "With prospective alignment, the first data file goes out on or after the first alignment list, because it covers the people on that list.", func(r *reader) (Outcome, string) {
		if !prospective(r) && len(r.gaps) == 0 {
			return NotNeeded, "Alignment is retrospective, so the data file does not wait for a list."
		}
		list, file := r.date("alignment_list"), r.date("first_data")
		if file.Before(list) {
			return Fail, fmt.Sprintf("The first data file goes out on %s, before the alignment list on %s.", showDate(file), showDate(list))
		}
		return Pass, fmt.Sprintf("The first data file goes out %d days after the alignment list.", daysBetween(list, file))
	}},

	{"baseline_before_start", "evaluation", "Baseline ready before the start", "Baseline data is ready before the performance period starts, so results have something to be compared with.", func(r *reader) (Outcome, string) {
		return lead(r, "baseline", "perf_start", 1)
	}},
	{"long_enough", "evaluation", "36 months to measure", "The performance period runs for at least 36 calendar months.", func(r *reader) (Outcome, string) {
		s, e := r.date("perf_start"), r.date("perf_end")
		m := int64(0)
		if e.After(s) {
			m = monthsTouched(s, e)
		}
		if m < 36 {
			return Fail, fmt.Sprintf("The performance period runs for %d months. The evaluation needs 36.", m)
		}
		return Pass, fmt.Sprintf("The performance period runs for %d months.", m)
	}},
}

func dollars(c int64) string {
	if c%100 == 0 {
		return "$" + group(c/100)
	}
	return fmt.Sprintf("$%s.%02d", group(c/100), c%100)
}
