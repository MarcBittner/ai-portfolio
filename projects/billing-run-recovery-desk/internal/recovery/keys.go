package recovery

import (
	"slices"
	"strings"
)

// VersionKeys says how one worker version builds its idempotency keys, read from the log alone.
type VersionKeys struct {
	Version  string   `json:"version"`
	Since    string   `json:"since"`
	Calls    int      `json:"calls"`
	Shapes   []string `json:"shapes"`
	Kind     string   `json:"kind"` // same, changes, varies or unproven
	Repeats  int      `json:"repeats"`
	Doubled  int      `json:"doubled"`
	template string
	lastKey  map[string]string // the last key sent for each invoice
}

// ReadKeys judges a version by its retries: did the same invoice get the same key again? It also
// replaces the invoice id inside each key to see the format. A key that does not show the invoice id,
// such as a hash, can only be judged by its retries.
func ReadKeys(calls []Call) []VersionKeys {
	out := []VersionKeys{}
	index := map[string]int{}
	perInvoice := map[[2]string]map[string]int{}
	ordered := slices.Clone(calls)
	slices.SortStableFunc(ordered, func(a, b Call) int { return a.At.Compare(b.At) })
	for _, c := range ordered {
		i, ok := index[c.Version]
		if !ok {
			i = len(out)
			index[c.Version] = i
			out = append(out, VersionKeys{Version: c.Version, Since: clock(c.At), lastKey: map[string]string{}})
		}
		v := &out[i]
		v.Calls++
		v.lastKey[c.Invoice] = c.Key
		if shape := strings.ReplaceAll(c.Key, c.Invoice, "{invoice}"); !slices.Contains(v.Shapes, shape) && len(v.Shapes) < 4 {
			v.Shapes = append(v.Shapes, shape)
		}
		at := [2]string{c.Version, c.Invoice}
		if perInvoice[at] == nil {
			perInvoice[at] = map[string]int{}
		}
		perInvoice[at][c.Key]++
	}
	for at, keys := range perInvoice {
		v := &out[index[at[0]]]
		if len(keys) > 1 {
			v.Doubled++
		}
		for _, n := range keys {
			if n > 1 {
				v.Repeats++
				break
			}
		}
	}
	for i := range out {
		v := &out[i]
		switch {
		case v.Doubled > 0:
			v.Kind = "changes"
		case !slices.ContainsFunc(v.Shapes, showsInvoice):
			v.Kind = "unproven"
			if v.Repeats > 0 {
				v.Kind = "same"
			}
		case len(v.Shapes) > 1:
			v.Kind = "varies"
		case v.Repeats > 0:
			v.Kind, v.template = "same", v.Shapes[0]
		default:
			v.Kind = "unproven"
		}
	}
	return out
}

// next is the key this version would send for an invoice today, or "" when it would be a fresh one
// or nobody has proven that it would not be.
func (v VersionKeys) next(invoice string) string {
	if v.Kind != "same" {
		return ""
	}
	if v.template == "" {
		return v.lastKey[invoice]
	}
	return strings.ReplaceAll(v.template, "{invoice}", invoice)
}

func showsInvoice(shape string) bool { return strings.Contains(shape, "{invoice}") }
