package gate

import (
	"bytes"
	"encoding/json"
)

// planLines finds, for each entry of resource_changes, the line of its replace_paths, or of its actions.
func planLines(plan []byte) []int {
	d := json.NewDecoder(bytes.NewReader(plan))
	line, at := 1, int64(0)
	here := func() int {
		to := d.InputOffset()
		line += bytes.Count(plan[at:to], []byte{'\n'})
		at = to
		return line
	}
	var out []int
	var walk func(path []string) bool
	walk = func(path []string) bool {
		t, err := d.Token()
		if err != nil {
			return false
		}
		delim, ok := t.(json.Delim)
		if !ok {
			return true
		}
		inChange := len(path) >= 1 && path[0] == "resource_changes"
		for i := 0; d.More(); i++ {
			key := "#"
			if delim == '{' {
				k, err := d.Token()
				if err != nil {
					return false
				}
				key, _ = k.(string)
			} else if inChange && len(path) == 1 {
				out = append(out, 0)
			}
			if inChange && len(path) == 3 && path[2] == "change" && (key == "replace_paths" || key == "actions" && out[len(out)-1] == 0) {
				out[len(out)-1] = here()
			}
			if inChange && len(path) <= 3 || len(path) == 0 && key == "resource_changes" {
				if !walk(append(path[:len(path):len(path)], key)) {
					return false
				}
				continue
			}
			var skip json.RawMessage
			if d.Decode(&skip) != nil {
				return false
			}
		}
		_, err = d.Token()
		return err == nil
	}
	walk(nil)
	return out
}
