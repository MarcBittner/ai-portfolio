package checks

import (
	"fmt"
	"io"
	"strings"
)

func (r Report) notes() []string {
	var out []string
	if r.SnapshotAge != "" {
		out = append(out, "snapshot age: "+r.SnapshotAge)
	}
	if r.Basis != "" {
		out = append(out, "load figures are "+r.Basis)
	}
	return out
}

// WriteText writes the report for a terminal. Not-checked items come first.
func (r Report) WriteText(w io.Writer) {
	fmt.Fprintf(w, "%s  (peak x%.1f; %d fail, %d warn, %d pass)\n", strings.ToUpper(r.Overall), r.Peak, r.Fails, r.Warns, r.Passes)
	fmt.Fprintf(w, "inputs: %s\n", strings.Join(r.Inputs, "; "))
	for _, n := range r.notes() {
		fmt.Fprintln(w, n)
	}
	if len(r.NotChecked) > 0 {
		fmt.Fprintln(w, "\nNOT CHECKED (this is not a pass):")
		for _, n := range r.NotChecked {
			fmt.Fprintln(w, "  - "+n)
		}
	}
	for _, v := range []Verdict{Fail, Warn, Pass} {
		for _, f := range r.Findings {
			if f.Verdict != v {
				continue
			}
			fmt.Fprintf(w, "\n[%s] %s %s\n  %s\n", strings.ToUpper(string(v)), f.ID, f.Title, f.Summary)
			if f.Measured != "" {
				fmt.Fprintf(w, "  measured:  %s\n", f.Measured)
			}
			fmt.Fprintf(w, "  rule:      %s\n", f.Threshold)
			if v == Pass {
				continue
			}
			for _, e := range f.Evidence {
				fmt.Fprintf(w, "  evidence:  %s\n", e)
			}
			if f.Fix != "" {
				fmt.Fprintf(w, "  fix:       %s\n", strings.ReplaceAll(f.Fix, "\n", "\n             "))
			}
		}
	}
}

// WriteMarkdown writes the report as a review note.
func (r Report) WriteMarkdown(w io.Writer) {
	fmt.Fprintf(w, "# Cache readiness review: %s\n\n", r.Overall)
	fmt.Fprintf(w, "Reviewed %s at %.1fx observed traffic. %d fail, %d warn, %d pass.\n\nInputs: %s.\n",
		r.At.Format("2006-01-02 15:04 UTC"), r.Peak, r.Fails, r.Warns, r.Passes, strings.Join(r.Inputs, "; "))
	for _, n := range r.notes() {
		fmt.Fprintf(w, "\n%s.\n", n)
	}
	if len(r.NotChecked) > 0 {
		fmt.Fprint(w, "\n## Not checked\n\n")
		for _, n := range r.NotChecked {
			fmt.Fprintln(w, "- "+n)
		}
	}
	for _, v := range []Verdict{Fail, Warn, Pass} {
		for _, f := range r.Findings {
			if f.Verdict != v {
				continue
			}
			fmt.Fprintf(w, "\n## %s %s: %s\n\n%s\n\n", f.ID, f.Title, v, f.Summary)
			if f.Measured != "" {
				fmt.Fprintf(w, "- Measured: %s\n", f.Measured)
			}
			fmt.Fprintf(w, "- Rule: %s\n", f.Threshold)
			for _, s := range f.Sources {
				if s.URL != "" {
					fmt.Fprintf(w, "- Source: [%s](%s)\n", s.Text, s.URL)
				} else {
					fmt.Fprintf(w, "- Source: %s\n", s.Text)
				}
			}
			for _, e := range f.Evidence {
				fmt.Fprintf(w, "- Evidence: %s\n", e)
			}
			if v != Pass && f.Fix != "" {
				fmt.Fprintf(w, "\n```\n%s\n```\n", f.Fix)
			}
			fmt.Fprintf(w, "\nDoes not prove: %s\n", f.NotProven)
		}
	}
}
