// Command keygate stops an apply that would cut off devices in the field.
//
//	keygate [-json] [-confirm ADDRESS]... plan.json fleet.csv
//
// Exit codes: 0 nothing is cut off, 1 the input could not be read, 2 sensors would be cut off,
// 3 nobody is known to use a login that ends; a person has to confirm.
package main

import (
	"flag"
	"fmt"
	"io"
	"os"
	"strings"
	"time"

	"fleetgate/internal/gate"
)

type addresses []string

func (a *addresses) String() string     { return strings.Join(*a, ",") }
func (a *addresses) Set(s string) error { *a = append(*a, s); return nil }

func main() { os.Exit(run(os.Args[1:], os.Stdout, os.Stderr)) }

func run(args []string, out, errs io.Writer) int {
	fs := flag.NewFlagSet("keygate", flag.ContinueOnError)
	fs.SetOutput(errs)
	asJSON := fs.Bool("json", false, "print the whole report as JSON")
	nowText := fs.String("now", "", "time to judge against, RFC 3339 (default: the clock)")
	var confirmed addresses
	fs.Var(&confirmed, "confirm", "address a person has confirmed to be unused (repeatable)")
	fs.Usage = func() {
		fmt.Fprintln(errs, "usage: keygate [-json] [-confirm ADDRESS]... plan.json fleet.csv")
		fs.PrintDefaults()
	}
	if fs.Parse(args) != nil {
		return 1
	}
	if fs.NArg() != 2 {
		fs.Usage()
		return 1
	}
	now := time.Now()
	if *nowText != "" {
		t, err := time.Parse(time.RFC3339, *nowText)
		if err != nil {
			fmt.Fprintln(errs, "keygate: -now is not RFC 3339")
			return 1
		}
		now = t
	}
	plan, err := os.ReadFile(fs.Arg(0))
	if err != nil {
		fmt.Fprintln(errs, "keygate:", err)
		return 1
	}
	fleet, err := os.ReadFile(fs.Arg(1))
	if err != nil {
		fmt.Fprintln(errs, "keygate:", err)
		return 1
	}
	rep, raw, err := gate.Run(plan, string(fleet), gate.Options{Now: now, Confirmed: confirmed})
	if err != nil {
		fmt.Fprintln(errs, "keygate:", err)
		return 1
	}
	if *asJSON {
		out.Write(raw)
	} else {
		print(out, rep)
	}
	return map[string]int{gate.Pass: 0, gate.Refuse: 2, gate.Confirm: 3}[rep.Verdict]
}

func print(w io.Writer, rep gate.Report) {
	fmt.Fprintf(w, "%s\n\n", rep.Sentence)
	for _, r := range rep.Changes {
		fmt.Fprintf(w, "  [%s] %s (%d): %s. %s. Used by: %s. New one by themselves: %s.\n", r.Verdict, r.Block, r.Count, r.Action, strings.TrimSuffix(r.Why, "."), r.UsedBy, r.CanRenew)
	}
	seen := map[string]bool{}
	for _, f := range rep.Findings {
		if f.Verdict != gate.Refuse {
			continue
		}
		if len(seen) == 0 {
			fmt.Fprintln(w, "\nSensors:")
		}
		for _, s := range f.Sensors {
			if !seen[s.Sensor] {
				seen[s.Sensor] = true
				fmt.Fprintf(w, "  %s\t%s\t%s\t%s\n", s.Sensor, s.Customer, f.Address, s.Reason)
			}
		}
	}
	for _, f := range rep.Findings {
		if f.Verdict != gate.Pass {
			fmt.Fprintf(w, "\nWhy, for %s:\n", f.Address)
			for _, l := range f.Chain {
				fmt.Fprintf(w, "  %s: %s\n", l.Address, l.Text)
				if l.Attribute != "" {
					fmt.Fprintf(w, "    %s: %s -> %s\n", l.Attribute, l.From, l.To)
				}
				fmt.Fprintf(w, "    plan line %d, %s\n", l.PlanLine, l.PlanPath)
			}
			break
		}
	}
	for _, n := range rep.Notes {
		fmt.Fprintf(w, "\nNote: %s\n", n)
	}
	for i, s := range rep.Steps {
		fmt.Fprintf(w, "\n%d. %s\n   %s\n", i+1, s.Title, s.Text)
	}
}
