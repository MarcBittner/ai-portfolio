package main

import (
	"strings"
	"time"
)

type Record struct {
	ID               int    `json:"id"`
	Court            string `json:"court"`
	CaseNumber       string `json:"case_number"`
	NameOnRecord     string `json:"name_on_record"`
	DOBOnRecord      string `json:"dob_on_record"`
	Offense          string `json:"offense"`
	Disposition      string `json:"disposition"`
	DisposedOn       string `json:"disposed_on"`
	ReviewerDecision string `json:"reviewer_decision"`
	ReviewerReason   string `json:"reviewer_reason"`
	Verdict          string `json:"verdict"`
	Why              string `json:"why"`
}

type Candidate struct {
	Name  string `json:"name"`
	DOB   string `json:"dob"`
	State string `json:"state"`
}

const (
	Report  = "report"
	Exclude = "exclude"
	Review  = "review"
)

const day = "2006-01-02"

// Decide applies the demo's reporting rules to one returned record. It is not legal advice.
func Decide(c Candidate, r Record, asOf time.Time) (string, string) {
	if r.DOBOnRecord != "" && r.DOBOnRecord != c.DOB {
		return Exclude, "Different person: the date of birth on the court record does not match the candidate."
	}
	if r.Disposition == "expunged" {
		return Exclude, "Expunged or sealed records are not reported."
	}
	disposed, err := time.Parse(day, r.DisposedOn)
	if err != nil {
		return Review, "The disposition date cannot be read."
	}
	old := disposed.AddDate(7, 0, 0).Before(asOf)
	if old && r.Disposition != "convicted" && r.Disposition != "pending" {
		return Exclude, "Not a conviction and more than seven years old (FCRA, 15 U.S.C. 1681c)."
	}
	if old && r.Disposition == "convicted" && c.State == "CA" {
		return Exclude, "Conviction more than seven years old; California limits these (Cal. Civ. Code 1786.18)."
	}
	if r.ReviewerDecision == "include" {
		return Report, "Included by a reviewer: " + r.ReviewerReason
	}
	if r.ReviewerDecision == "exclude" {
		return Exclude, "Excluded by a reviewer: " + r.ReviewerReason
	}
	if r.DOBOnRecord == "" {
		return Review, "The court record has no date of birth, so a name match alone cannot tie it to the candidate."
	}
	if !strings.EqualFold(r.NameOnRecord, c.Name) {
		return Review, "Date of birth matches but the name differs. Confirm it is the same person."
	}
	if r.Disposition == "pending" {
		return Review, "The case is still pending. A person decides whether to report it."
	}
	if r.Disposition == "dismissed" {
		return Review, "Dismissed within seven years. A person decides whether to report it."
	}
	return Report, "Name and date of birth match, and the conviction is within the reporting window."
}

// AddBusinessDays skips Saturdays and Sundays. Public holidays are not considered.
func AddBusinessDays(from time.Time, n int) time.Time {
	t := from
	for n > 0 {
		t = t.AddDate(0, 0, 1)
		if w := t.Weekday(); w != time.Saturday && w != time.Sunday {
			n--
		}
	}
	return t
}
