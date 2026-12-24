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
	Kind     string   `json:"kind"` // same, changes or unproven
	Repeats  int      `json:"repeats"`
	Doubled  int      `json:"doubled"`
	template string
}

// ReadKeys replaces the invoice id inside each key and looks at what is left. One shape for every
// call means a retry repeats the key. More than one means something else, such as an attempt number,
// gets in, and a retry is a new charge to the processor.
func ReadKeys(calls []Call) []VersionKeys {
	var out []VersionKeys
	index := map[string]int{}
	perInvoice := map[[2]string]map[string]int{}
	ordered := slices.Clone(calls)
	slices.SortStableFunc(ordered, func(a, b Call) int { return a.At.Compare(b.At) })
	for _, c := range ordered {
		i, ok := index[c.Version]
		if !ok {
			i = len(out)
			index[c.Version] = i
			out = append(out, VersionKeys{Version: c.Version, Since: clock(c.At)})
		}
		v := &out[i]
		v.Calls++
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
		case len(v.Shapes) > 1 || !strings.Contains(v.Shapes[0], "{invoice}"):
			v.Kind = "changes"
		case v.Repeats > 0:
			v.Kind, v.template = "same", v.Shapes[0]
		default:
			v.Kind, v.template = "unproven", v.Shapes[0]
		}
	}
	return out
}

// next is the key this version would send for an invoice today, or "" when it would be a fresh one.
func (v VersionKeys) next(invoice string) string {
	return strings.ReplaceAll(v.template, "{invoice}", invoice)
}
