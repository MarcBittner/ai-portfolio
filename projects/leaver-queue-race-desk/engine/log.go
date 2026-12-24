// Package engine replays a log of identity work through one shared pool of workers.
package engine

import (
	"encoding/csv"
	"errors"
	"fmt"
	"io"
	"sort"
	"strconv"
	"strings"
)

// PageSize is how many accounts one worker writes in one go, PageSeconds how long that takes.
const (
	PageSize      = 500
	PageSeconds   = 90
	PersonSeconds = 4
	RetrySeconds  = 30

	MaxEvents  = 2000
	MaxTenants = 40
	MaxPages   = 12000
)

// Event is one line of the log.
type Event struct {
	At       int    // seconds after midnight
	Tenant   string // who asked
	Kind     string // aggregate, leaver or joiner
	Accounts int    // aggregate: accounts 1 to N are read from the source at this moment
	Account  int    // leaver, joiner: the account to switch off or on
	Fails    int    // leaver, joiner: attempts the target system refuses before one works
}

// ParseLog reads the CSV form. Errors name the line, because people paste these by hand.
func ParseLog(text string) ([]Event, error) {
	r := csv.NewReader(strings.NewReader(text))
	r.FieldsPerRecord = -1
	r.TrimLeadingSpace = true
	var events []Event
	tenants, pages, first := map[string]bool{}, 0, true
	for {
		rec, err := r.Read()
		if err == io.EOF {
			break
		}
		if err != nil {
			var pe *csv.ParseError
			if errors.As(err, &pe) {
				return nil, fmt.Errorf("line %d: the quotes on this line do not match", pe.Line)
			}
			return nil, err
		}
		line, _ := r.FieldPos(0)
		if first {
			first = false
			if strings.EqualFold(strings.TrimSpace(rec[0]), "at") {
				continue
			}
		}
		e, err := parseEvent(rec)
		if err != nil {
			return nil, fmt.Errorf("line %d: %w", line, err)
		}
		tenants[e.Tenant] = true
		pages += pagesOf(e)
		switch {
		case len(events) >= MaxEvents:
			return nil, fmt.Errorf("line %d: the log may hold at most %d lines", line, MaxEvents)
		case len(tenants) > MaxTenants:
			return nil, fmt.Errorf("line %d: the log may hold at most %d tenants", line, MaxTenants)
		case pages > MaxPages:
			return nil, fmt.Errorf("line %d: all aggregations together may hold at most %d accounts", line, MaxPages*PageSize)
		}
		events = append(events, e)
	}
	if len(events) == 0 {
		return nil, errors.New("the log is empty. Paste lines such as 09:00:00,Halden Bank,aggregate,1200000")
	}
	sort.SliceStable(events, func(i, j int) bool { return events[i].At < events[j].At })
	return events, nil
}

func pagesOf(e Event) int { return (e.Accounts + PageSize - 1) / PageSize }

func parseEvent(rec []string) (Event, error) {
	for i := range rec {
		rec[i] = strings.TrimSpace(rec[i])
	}
	if len(rec) < 4 {
		return Event{}, errors.New("needs four values: time, tenant, kind, number")
	}
	e := Event{Tenant: rec[1], Kind: strings.ToLower(rec[2])}
	var err error
	if e.At, err = parseClock(rec[0]); err != nil {
		return e, err
	}
	if e.Tenant == "" || len(e.Tenant) > 60 {
		return e, errors.New("the tenant name is empty or too long")
	}
	n, err := strconv.Atoi(rec[3])
	if err != nil || n < 1 || n > MaxPages*PageSize {
		return e, fmt.Errorf("%q is not a number of accounts or an account number", clip(rec[3]))
	}
	switch e.Kind {
	case "aggregate":
		e.Accounts = n
	case "leaver", "joiner":
		e.Account = n
	default:
		return e, fmt.Errorf("kind %q is not aggregate, leaver or joiner", clip(rec[2]))
	}
	if len(rec) > 4 && rec[4] != "" {
		if e.Fails, err = strconv.Atoi(rec[4]); err != nil || e.Fails < 0 || e.Fails > 5 || e.Kind == "aggregate" {
			return e, errors.New("the fifth value is the number of failed attempts, 0 to 5, for a leaver or joiner")
		}
	}
	return e, nil
}

func clip(s string) string {
	if r := []rune(s); len(r) > 30 {
		return string(r[:30])
	}
	return s
}

func parseClock(s string) (int, error) {
	parts := strings.Split(s, ":")
	if len(parts) == 2 {
		parts = append(parts, "0")
	}
	total := 0
	for i, limit := range []int{23, 59, 59} {
		if len(parts) != 3 {
			return 0, fmt.Errorf("%q is not a time such as 09:15:00", clip(s))
		}
		n, err := strconv.Atoi(parts[i])
		if err != nil || n < 0 || n > limit {
			return 0, fmt.Errorf("%q is not a time such as 09:15:00", clip(s))
		}
		total = total*60 + n
	}
	return total, nil
}
