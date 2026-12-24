package gate

import (
	"bufio"
	"encoding/csv"
	"errors"
	"fmt"
	"io"
	"strconv"
	"strings"
	"time"
)

// Holder is one row of the fleet list: this sensor holds this login, or dials this address.
// A sensor with two keys has two rows.
type Holder struct {
	Sensor   string
	Customer string
	// Uses is a key id, an ARN, a user name, a host name or a Terraform address.
	Uses     string
	LastUsed time.Time
	CheckIn  time.Duration
	// RenewsWith is the login it fetches its next key with. Empty means: assume the same one.
	RenewsWith  string
	TakesNewKey bool
	// Replaces names the older login this one took over from. Without it a second row proves nothing.
	Replaces string
}

type Fleet struct {
	AsOf time.Time
	Rows []Holder
}

const asOfPrefix = "# as of "

var columns = []string{"sensor", "customer", "uses", "last_used", "check_in_seconds", "renews_with", "takes_new_key", "replaces"}

func ReadFleet(r io.Reader) (Fleet, error) {
	var f Fleet
	in := bufio.NewReader(r)
	if head, _ := in.Peek(len(asOfPrefix)); string(head) == asOfPrefix {
		line, err := in.ReadString('\n')
		if err != nil {
			return f, errors.New("fleet list: only one line")
		}
		if f.AsOf, err = time.Parse(time.RFC3339, strings.TrimSpace(strings.TrimPrefix(line, asOfPrefix))); err != nil {
			return f, fmt.Errorf("fleet list: the time in the first line is not RFC 3339: %w", err)
		}
	}
	c := csv.NewReader(in)
	c.Comment = '#'
	c.TrimLeadingSpace = true
	rows, err := c.ReadAll()
	if err != nil {
		return f, fmt.Errorf("fleet list: %w", err)
	}
	if len(rows) < 2 {
		return f, errors.New("fleet list: no sensors in it")
	}
	at := map[string]int{}
	for i, name := range rows[0] {
		at[strings.ToLower(strings.TrimSpace(strings.TrimPrefix(name, "\ufeff")))] = i
	}
	for _, need := range columns[:3] {
		if _, ok := at[need]; !ok {
			return f, fmt.Errorf("fleet list: column %q is missing", need)
		}
	}
	for n, row := range rows[1:] {
		get := func(name string) string {
			if i, ok := at[name]; ok {
				return strings.TrimSpace(row[i])
			}
			return ""
		}
		h := Holder{Sensor: get("sensor"), Customer: get("customer"), Uses: get("uses"), RenewsWith: get("renews_with"), Replaces: get("replaces"), TakesNewKey: true}
		if h.Sensor == "" || h.Uses == "" {
			return f, fmt.Errorf("fleet list, row %d: sensor and uses must be filled in", n+1)
		}
		if s := get("last_used"); s != "" {
			if h.LastUsed, err = time.Parse(time.RFC3339, s); err != nil {
				return f, fmt.Errorf("fleet list, row %d: last_used is not RFC 3339", n+1)
			}
		}
		if s := get("check_in_seconds"); s != "" {
			sec, err := strconv.ParseFloat(s, 64)
			if err != nil || sec < 0 || sec > 1e9 {
				return f, fmt.Errorf("fleet list, row %d: check_in_seconds is not a number of seconds", n+1)
			}
			h.CheckIn = time.Duration(sec * float64(time.Second))
		}
		if s := get("takes_new_key"); s != "" {
			if h.TakesNewKey, err = strconv.ParseBool(strings.ToLower(s)); err != nil {
				return f, fmt.Errorf("fleet list, row %d: takes_new_key is not true or false", n+1)
			}
		}
		f.Rows = append(f.Rows, h)
	}
	return f, nil
}

func (f Fleet) Write(w io.Writer) error {
	if !f.AsOf.IsZero() {
		if _, err := fmt.Fprintf(w, "%s%s\n", asOfPrefix, f.AsOf.UTC().Format(time.RFC3339Nano)); err != nil {
			return err
		}
	}
	c := csv.NewWriter(w)
	c.Write(columns)
	for _, h := range f.Rows {
		last := ""
		if !h.LastUsed.IsZero() {
			last = h.LastUsed.UTC().Format(time.RFC3339Nano)
		}
		c.Write([]string{h.Sensor, h.Customer, h.Uses, last, strconv.FormatFloat(h.CheckIn.Seconds(), 'f', -1, 64),
			h.RenewsWith, strconv.FormatBool(h.TakesNewKey), h.Replaces})
	}
	c.Flush()
	return c.Error()
}
