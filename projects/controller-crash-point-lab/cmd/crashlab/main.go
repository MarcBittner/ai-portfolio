// crashlab runs the lab without the page. It exits with 1 when a customer is harmed, so it can stand
// in a pipeline as a release gate.
package main

import (
	"context"
	"flag"
	"fmt"
	"os"
	"strings"
	"text/tabwriter"

	"controller-crash-point-lab/internal/controller"
	"controller-crash-point-lab/internal/lab"
	"controller-crash-point-lab/internal/scenario"
)

func main() {
	sample := flag.String("scenario", "handover", "sample change: handover, shrink or repair")
	file := flag.String("f", "", "manifests of your own instead of a sample")
	off := flag.String("off", "", "guards to switch off, comma separated: claimFirst,versionCheck,fence,liveCheck")
	write := flag.Int("write", 0, "tell the story of a fault at this write instead of trying them all")
	fault := flag.String("fault", "", "with -write: crash, replyLost, refused, freeze or oldCache")
	wake := flag.Int("wake", lab.Settled, "with -fault freeze: wake after this many writes of the new leader, -1 when it has settled")
	sameOrder := flag.Bool("same-order", false, "with -fault crash or freeze: keep the queue order after the restart")
	flag.Parse()

	harmed, err := run(*sample, *file, *off, lab.Schedule{Write: *write, Fault: lab.Fault(*fault), Wake: *wake, SameOrder: *sameOrder})
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(2)
	}
	if harmed {
		os.Exit(1)
	}
}

func run(sample, file, off string, plan lab.Schedule) (harmed bool, err error) {
	text, ok := scenario.Sample(sample)
	if file != "" {
		b, err := os.ReadFile(file)
		if err != nil {
			return false, err
		}
		text = string(b)
	} else if !ok {
		return false, fmt.Errorf("no sample %q", sample)
	}
	s, err := scenario.Parse(text)
	if err != nil {
		return false, err
	}
	g := controller.AllGuards()
	for name := range strings.SplitSeq(off, ",") {
		switch name {
		case "":
		case "claimFirst":
			g.ClaimFirst = false
		case "versionCheck":
			g.VersionCheck = false
		case "fence":
			g.Fence = false
		case "liveCheck":
			g.LiveCheck = false
		default:
			return false, fmt.Errorf("no guard %q", name)
		}
	}
	ctx := context.Background()
	if plan.Write > 0 {
		r, err := lab.Replay(ctx, lab.InMemory, s, g, plan)
		if err != nil {
			return false, err
		}
		for _, st := range r.Steps {
			who := "      lab"
			if st.Leader > 0 {
				who = fmt.Sprintf(" leader %d", st.Leader)
			}
			fmt.Println(who, "|", strings.TrimSpace(st.Text+"  "+st.Error))
			for _, h := range st.Harms {
				fmt.Printf("           >> %s: %s\n", h.Kind, h.Text)
			}
		}
		return len(r.Harms) > 0, nil
	}
	r, err := lab.Explore(ctx, lab.InMemory, s, g, nil)
	if err != nil {
		return false, err
	}
	w := tabwriter.NewWriter(os.Stdout, 0, 0, 2, ' ', 0)
	fmt.Fprint(w, "\twrite")
	for _, f := range lab.Faults {
		fmt.Fprint(w, "\t", f)
	}
	fmt.Fprintln(w)
	for i, c := range r.Cells {
		if i%len(lab.Faults) == 0 {
			fmt.Fprintf(w, "%d\t%s", c.Write, r.Writes[c.Write-1].Text)
		}
		mark := "ok"
		if c.Harm != nil {
			mark = string(c.Harm.Kind)
		}
		fmt.Fprint(w, "\t", mark)
		if (i+1)%len(lab.Faults) == 0 {
			fmt.Fprintln(w)
		}
	}
	w.Flush()
	fmt.Printf("%d of %d runs harm a customer. Undisturbed cost: %+v\n", r.BadRuns, r.Runs, r.Cost)
	return r.BadRuns > 0, nil
}
