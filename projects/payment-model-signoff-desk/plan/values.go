package plan

import (
	"fmt"
	"regexp"
	"strconv"
	"strings"
	"time"
)

const (
	iso     = "2006-01-02"
	minYear = 2020
	maxYear = 2060
)

var (
	whole = regexp.MustCompile(`^\d{1,12}$`)
	money = regexp.MustCompile(`^\d{1,9}(\.\d{1,2})?$`)
)

// Normalize turns typed text into the stored form, or says in plain words what is wrong with it.
// An empty text clears the answer.
func Normalize(q Question, raw string) (string, error) {
	v := strings.TrimSpace(raw)
	if v == "" {
		return "", nil
	}
	switch q.Kind {
	case Date:
		t, err := time.Parse(iso, v)
		if err != nil {
			return "", fmt.Errorf("%s needs a real calendar date, for example 2027-10-01", q.Label)
		}
		if t.Year() < minYear || t.Year() > maxYear {
			return "", fmt.Errorf("%s needs a date between %d and %d", q.Label, minYear, maxYear)
		}
		return v, nil
	case Choice:
		for _, o := range q.Options {
			if o.Value == v {
				return v, nil
			}
		}
		return "", fmt.Errorf("%s needs one of the listed choices", q.Label)
	case Whole:
		v = strings.ReplaceAll(v, ",", "")
		n, err := strconv.ParseInt(v, 10, 64)
		if !whole.MatchString(v) || err != nil || n < 1 || n > q.Max {
			return "", fmt.Errorf("%s needs a whole number from 1 to %s", q.Label, group(q.Max))
		}
		return strconv.FormatInt(n, 10), nil
	default:
		v = strings.ReplaceAll(strings.TrimPrefix(v, "$"), ",", "")
		if !money.MatchString(v) || cents(v) < 1 || cents(v) > q.Max*100 {
			return "", fmt.Errorf("%s needs an amount from 0.01 to %s, with at most two decimals", q.Label, group(q.Max))
		}
		c := cents(v)
		return fmt.Sprintf("%d.%02d", c/100, c%100), nil
	}
}

func cents(v string) int64 {
	d, f, _ := strings.Cut(v, ".")
	n, _ := strconv.ParseInt(d, 10, 64)
	c, _ := strconv.ParseInt((f + "00")[:2], 10, 64)
	return n*100 + c
}

func group(n int64) string {
	s := strconv.FormatInt(n, 10)
	for i := len(s) - 3; i > 0; i -= 3 {
		s = s[:i] + "," + s[i:]
	}
	return s
}

func showDate(t time.Time) string { return t.Format("January 2, 2006") }

// Display writes a stored value the way a reader says it.
func Display(q Question, v string) string {
	if v == "" {
		return "blank"
	}
	switch q.Kind {
	case Date:
		t, _ := time.Parse(iso, v)
		return showDate(t)
	case Choice:
		for _, o := range q.Options {
			if o.Value == v {
				return o.Label
			}
		}
		return v
	case Whole:
		n, _ := strconv.ParseInt(v, 10, 64)
		return group(n)
	default:
		c := cents(v)
		return fmt.Sprintf("$%s.%02d", group(c/100), c%100)
	}
}
