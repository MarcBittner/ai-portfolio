// Command cpa attacks a test copy of a service with valid calls in every order it can reach.
package main

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"os"
	"os/signal"
	"path/filepath"
	"strings"
	"syscall"
	"time"

	"consentpath/internal/engine"
	"consentpath/internal/guard"
	"consentpath/internal/openapi"
	"consentpath/internal/plan"
	"consentpath/internal/rules"
	"consentpath/internal/suggest"
)

const (
	exitClean   = 0
	exitBroken  = 1
	exitInput   = 2
	exitRefused = 3
	exitNoTest  = 4
)

const usage = `cpa looks for an order of valid calls after which a rule is broken.

  cpa plan     --openapi api.yaml [--rules rules.yaml]
  cpa run      --openapi api.yaml --rules rules.yaml --actors actors.yaml --target http://localhost:9000 [--budget 60s]
  cpa replay   --openapi api.yaml --rules rules.yaml --actors actors.yaml --target http://localhost:9000 --proof proof.json
  cpa suggest  --openapi api.yaml --rules rules.yaml --actors actors.yaml      (needs LLM_GATEWAY_URL)

Exit codes: 0 nothing found in this budget, 1 a rule or an everyday path is broken, 2 a mistake in a file,
3 the target was refused, 4 the target could not be tested.
`

type options struct {
	api, rules, actors, target, evidence, proofs, proof, hints, build string
	budget, pause                                                     time.Duration
	stream, compare                                                   bool
	workers, tries                                                    int
	seed                                                              uint64
	maxCalls                                                          int64
}

func main() {
	if len(os.Args) < 2 {
		fmt.Fprint(os.Stderr, usage)
		os.Exit(exitInput)
	}
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	var o options
	fs := flag.NewFlagSet("cpa "+os.Args[1], flag.ExitOnError)
	fs.StringVar(&o.api, "openapi", "", "OpenAPI 3 file")
	fs.StringVar(&o.rules, "rules", "", "file with the rules that must never break")
	fs.StringVar(&o.actors, "actors", "", "file with the people who make the calls")
	fs.StringVar(&o.target, "target", "", "address of a test copy of the service")
	fs.DurationVar(&o.budget, "budget", 60*time.Second, "how long to search")
	fs.StringVar(&o.evidence, "evidence", "", "write the evidence file (JSON) here")
	fs.StringVar(&o.proofs, "proofs", "", "write each finding as a Go test, a curl script and a proof file into this folder")
	fs.StringVar(&o.proof, "proof", "", "a proof file to send again before the search")
	fs.StringVar(&o.hints, "hints", "", "file written by \"cpa suggest\"")
	fs.StringVar(&o.build, "build", "", "name of the build under test, for the evidence file")
	fs.DurationVar(&o.pause, "pause", 0, "wait between two steps of a replay, for a reader")
	fs.BoolVar(&o.stream, "stream", false, "write events as JSON lines instead of text")
	fs.BoolVar(&o.compare, "compare", false, "also run a plain random order with the same number of calls")
	fs.IntVar(&o.workers, "workers", 4, "sequences sent side by side")
	fs.IntVar(&o.tries, "pairs", 200, "how often a pair of calls is sent at the same moment")
	fs.Int64Var(&o.maxCalls, "max-calls", 0, "end the search after this many calls (0: only the budget counts)")
	fs.Uint64Var(&o.seed, "seed", 1, "seed of the random order")
	_ = fs.Parse(os.Args[2:])

	run := map[string]func(context.Context, options) (int, error){
		"plan": planCmd, "run": runCmd, "replay": replayCmd, "suggest": suggestCmd,
	}[os.Args[1]]
	if run == nil {
		fmt.Fprint(os.Stderr, usage)
		os.Exit(exitInput)
	}
	code, err := run(ctx, o)
	if err != nil {
		var no *guard.Refused
		if errors.As(err, &no) {
			code = exitRefused
			fmt.Fprintln(os.Stderr, "Refused:", no.Reason)
			if no.Token != "" {
				fmt.Fprintf(os.Stderr, "If this is your own test copy, let it serve this line at %s:\n%s\n", guard.AllowPath, no.Token)
			}
		} else {
			fmt.Fprintln(os.Stderr, "cpa:", err)
		}
	}
	os.Exit(code)
}

type files struct {
	doc                      *openapi.Doc
	rules                    *rules.File
	actors                   []*rules.Actor
	secrets                  rules.Secrets
	apiHash, ruleHash        string
	apiText, ruleText, names string
}

// readFile never reads more than the limit, so a huge file is refused before it is in memory.
func readFile(path string) ([]byte, error) {
	f, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	defer f.Close()
	return io.ReadAll(io.LimitReader(f, openapi.MaxBytes+1))
}

func hash(b []byte) string {
	sum := sha256.Sum256(b)
	return "sha256:" + hex.EncodeToString(sum[:])
}

func load(o options, needActors bool) (*files, error) {
	f := &files{}
	raw, err := readFile(o.api)
	if err != nil {
		return nil, fmt.Errorf("--openapi: %w", err)
	}
	if f.doc, err = openapi.Parse(raw); err != nil {
		return nil, fmt.Errorf("%s: %w", o.api, err)
	}
	f.apiHash, f.apiText = hash(raw), string(raw)
	if o.rules != "" || needActors {
		if raw, err = readFile(o.rules); err != nil {
			return nil, fmt.Errorf("--rules: %w", err)
		}
		if f.rules, err = rules.Parse(raw, f.doc); err != nil {
			return nil, fmt.Errorf("%s: %w", o.rules, err)
		}
		f.ruleHash, f.ruleText = hash(raw), string(raw)
	}
	if needActors {
		if raw, err = readFile(o.actors); err != nil {
			return nil, fmt.Errorf("--actors: %w", err)
		}
		if f.actors, f.secrets, err = rules.ParseActors(raw, f.doc); err != nil {
			return nil, fmt.Errorf("%s: %w", o.actors, err)
		}
		for _, a := range f.actors {
			f.names += a.ID + " "
		}
	}
	return f, nil
}

func planCmd(_ context.Context, o options) (int, error) {
	f, err := load(o, false)
	if err != nil {
		return exitInput, err
	}
	g := plan.Build(f.doc)
	fmt.Printf("%s: %d calls\n\nWhich call feeds which\n", f.doc.Title, len(f.doc.Ops))
	for _, e := range g.Edges {
		note := ""
		if e.How == plan.ByGuess {
			note = "   (a guess)"
		}
		fmt.Printf("  %-22s %-20s -> %-22s %s%s\n", e.From, e.Output, e.To, e.Input, note)
	}
	for _, m := range g.Open {
		fmt.Printf("  nothing gives %s for %s; add an example to the OpenAPI file\n", m.Input, m.Call)
	}
	for _, n := range f.doc.Notes {
		fmt.Println("  note:", n)
	}
	if f.rules != nil {
		fmt.Println("\nCalls without a rule:", strings.Join(rules.Uncovered(f.doc, f.rules.Rules), ", "))
		return exitClean, nil
	}
	fmt.Printf("\nA rules file to start from\n\n%s", plan.StarterRules(f.doc, g))
	return exitClean, nil
}

func newEngine(ctx context.Context, o options, f *files) (*engine.Engine, error) {
	target, err := guard.Check(ctx, o.target, nil)
	if err != nil {
		return nil, err
	}
	return engine.New(engine.Config{
		Doc: f.doc, Rules: f.rules, Actors: f.actors, Secrets: f.secrets,
		Base: target.Base, Client: target.Client, Workers: o.workers, Tries: o.tries, Seed: o.seed, MaxCalls: o.maxCalls,
	})
}

// Evidence is the file a release pipeline keeps.
type Evidence struct {
	Note        string                  `json:"note"`
	Verdict     string                  `json:"verdict"`
	Build       string                  `json:"build,omitempty"`
	Service     string                  `json:"service"`
	Target      string                  `json:"target"`
	OpenAPIHash string                  `json:"openapi_hash"`
	RulesHash   string                  `json:"rules_hash"`
	Started     time.Time               `json:"started"`
	BudgetMS    int64                   `json:"budget_ms"`
	Search      engine.Summary          `json:"search"`
	Random      *engine.Random          `json:"random_order,omitempty"`
	Everyday    []engine.EverydayResult `json:"everyday"`
	Proof       *engine.Recheck         `json:"earlier_proof,omitempty"`
}

func streamer() func(string, any) {
	enc := json.NewEncoder(os.Stdout)
	lines := make(chan struct{}, 1)
	return func(kind string, data any) {
		lines <- struct{}{}
		_ = enc.Encode(map[string]any{"type": kind, "data": data})
		<-lines
	}
}

func readProof(path string) (p engine.Proof, err error) {
	raw, err := readFile(path)
	if err != nil {
		return p, err
	}
	if err := json.Unmarshal(raw, &p); err != nil {
		return p, fmt.Errorf("%s: %w", path, err)
	}
	return p, nil
}

func loadHints(ctx context.Context, o options, f *files) (*suggest.Hints, error) {
	if o.hints != "" {
		raw, err := readFile(o.hints)
		if err != nil {
			return nil, err
		}
		return suggest.Load(raw)
	}
	if gw := os.Getenv("LLM_GATEWAY_URL"); gw != "" {
		h, err := suggest.Ask(ctx, gw, f.apiText, f.ruleText, f.names, f.doc)
		if err != nil {
			fmt.Fprintln(os.Stderr, "cpa: going on without a model:", err)
			return nil, nil
		}
		return h, nil
	}
	return nil, nil
}

func runCmd(ctx context.Context, o options) (int, error) {
	f, err := load(o, true)
	if err != nil {
		return exitInput, err
	}
	hints, err := loadHints(ctx, o, f)
	if err != nil {
		return exitInput, err
	}
	var first [][]rules.EverydayStep
	if hints != nil {
		extra, seqs, err := hints.Parse(f.doc)
		if err != nil {
			return exitInput, err
		}
		first = seqs
		for _, r := range extra {
			r.ID = "suggested-" + r.ID
			f.rules.Rules = append(f.rules.Rules, r)
		}
	}
	e, err := newEngine(ctx, o, f)
	if err != nil {
		return exitInput, err
	}
	say := human()
	if o.stream {
		say = streamer()
	}
	ev := Evidence{
		Note:  "A record of what was tried and what was found. It does not say that the release is secure.",
		Build: o.build, Service: f.doc.Title, Target: o.target, OpenAPIHash: f.apiHash, RulesHash: f.ruleHash,
		Started: time.Now().UTC(), BudgetMS: o.budget.Milliseconds(),
	}
	if o.proof != "" {
		p, err := readProof(o.proof)
		if err != nil {
			return exitInput, err
		}
		say("phase", "proof")
		r, err := e.Recheck(ctx, p)
		if err != nil {
			return exitNoTest, err
		}
		ev.Proof = &r
		say("proof", r)
	}
	say("phase", "search")
	ev.Search = e.Search(ctx, o.budget, first, say)
	if hints != nil {
		ev.Search.CountModel(hints.Model, len(hints.Rules)+len(hints.Sequences), hints.Refused)
	}
	say("search", ev.Search)
	if o.compare {
		say("phase", "random")
		r := e.Random(ctx, ev.Search.Calls, time.Duration(ev.Search.Millis)*time.Millisecond)
		ev.Random = &r
		say("random", r)
	}
	say("phase", "everyday")
	ev.Everyday = e.Everyday(ctx)
	say("everyday", ev.Everyday)

	code := exitClean
	ev.Verdict = "nothing found in this budget"
	for _, r := range ev.Everyday {
		if !r.Works {
			code, ev.Verdict = exitBroken, "an everyday path no longer works"
		}
	}
	if len(ev.Search.Findings) > 0 || (ev.Proof != nil && ev.Proof.Broke > 0) {
		code, ev.Verdict = exitBroken, "a rule was broken"
	}
	if code == exitClean && ev.Proof != nil && !ev.Proof.Valid {
		code, ev.Verdict = exitBroken, "the earlier proof no longer reaches its rule"
	}
	if ev.Search.Coverage.States == 0 || ctx.Err() != nil {
		code, ev.Verdict = exitNoTest, "the target could not be tested"
	}
	say("done", ev)
	if o.evidence != "" {
		raw, err := json.MarshalIndent(ev, "", "  ")
		if err != nil {
			return exitInput, err
		}
		if err := os.WriteFile(o.evidence, append(raw, '\n'), 0o644); err != nil {
			return exitInput, err
		}
	}
	if o.proofs != "" {
		if err := writeProofs(o.proofs, ev.Search.Findings); err != nil {
			return exitInput, err
		}
	}
	return code, nil
}

func writeProofs(dir string, fs []*engine.Finding) error {
	for _, f := range fs {
		// One folder for each rule, because every generated test has its own helpers.
		d := filepath.Join(dir, f.Rule.ID)
		if err := os.MkdirAll(d, 0o755); err != nil {
			return err
		}
		raw, err := json.MarshalIndent(f.Proof, "", "  ")
		if err != nil {
			return err
		}
		for name, text := range map[string]string{"proof_test.go": f.GoTest, "proof.sh": f.Curl, "proof.json": string(raw) + "\n"} {
			if err := os.WriteFile(filepath.Join(d, name), []byte(text), 0o644); err != nil {
				return err
			}
		}
	}
	return nil
}

func replayCmd(ctx context.Context, o options) (int, error) {
	f, err := load(o, true)
	if err != nil {
		return exitInput, err
	}
	p, err := readProof(o.proof)
	if err != nil {
		return exitInput, err
	}
	e, err := newEngine(ctx, o, f)
	if err != nil {
		return exitInput, err
	}
	code := exitClean
	say := human()
	if o.stream {
		say = streamer()
	}
	err = e.StepThrough(ctx, p, o.pause, func(kind string, data any) {
		if m, ok := data.(map[string]any); ok && kind == "verdict" && m["broke"] == true {
			code = exitBroken
		}
		say(kind, data)
	})
	if err != nil {
		return exitNoTest, err
	}
	return code, nil
}

func suggestCmd(ctx context.Context, o options) (int, error) {
	f, err := load(o, true)
	if err != nil {
		return exitInput, err
	}
	gw := os.Getenv("LLM_GATEWAY_URL")
	if gw == "" {
		return exitInput, errors.New("LLM_GATEWAY_URL is not set")
	}
	h, err := suggest.Ask(ctx, gw, f.apiText, f.ruleText, f.names, f.doc)
	if err != nil {
		return exitNoTest, err
	}
	raw, err := h.Dump()
	if err != nil {
		return exitInput, err
	}
	_, err = os.Stdout.Write(raw)
	return exitClean, err
}

func human() func(string, any) {
	return func(kind string, data any) {
		switch d := data.(type) {
		case engine.StepView:
			printStep(d)
		case *engine.Finding:
			fmt.Printf("\nBROKEN after %.1f s: %s\n  Rule: %s\n", float64(d.FoundMS)/1000, d.Text, d.Rule.Text)
			for _, s := range d.Steps {
				printStep(s)
			}
			if d.Race != nil {
				fmt.Printf("  Sent at the same moment, it broke %d of %d times.\n", d.Race.Broke, d.Race.Tries)
			}
		case engine.Unproved:
			fmt.Printf("\nSeen, not proved: %s %s\n", d.Text, d.Why)
		case engine.Recheck:
			switch {
			case !d.Valid:
				fmt.Println("The earlier proof does not reach its rule any more:", d.Why)
			case d.Broke > 0:
				fmt.Printf("The earlier proof still breaks the rule: %s\n", d.Record)
			default:
				fmt.Printf("The earlier proof no longer breaks the rule: %s\n", d.Record)
			}
		case engine.Random:
			fmt.Printf("\nA plain random order with %d calls broke %d rules.\n", d.Calls, len(d.Broken))
		case []engine.EverydayResult:
			fmt.Println("\nEveryday paths")
			for _, r := range d {
				state := "works"
				if !r.Works {
					state = "BROKEN"
				}
				fmt.Printf("  %-7s %s %s\n", state, r.Name, r.Why)
			}
		case Evidence:
			c := d.Search.Coverage
			fmt.Println("\nNot covered")
			if !c.Complete {
				fmt.Printf("  The time ran out before every sequence of up to %d calls was tried.\n", c.MaxLength)
			}
			fmt.Printf("  Sequences longer than %d calls, and anything no rule describes.\n", c.MaxLength)
			fmt.Printf("  Calls without a rule: %s\n", strings.Join(c.NoRule, ", "))
			fmt.Printf("  Calls that never succeeded: %s\n", orNone(c.NeverWorked))
			fmt.Printf("  Pairs of person and call not tried: %s\n", orNone(c.NotTried))
			fmt.Printf("  Pairs of calls never sent at the same moment: %d\n", c.RacesWaiting)
			fmt.Printf("Covered\n  %d calls, %d sequences, %d of %d pairs of person and call, %.1f s\n", d.Search.Calls, d.Search.Sequences, c.PairsTried, c.Pairs, float64(d.Search.Millis)/1000)
			fmt.Printf("\nResult: %s\n", d.Verdict)
		case map[string]any:
			if kind == "verdict" {
				if d["broke"] == true {
					fmt.Println("BROKEN:", d["text"])
				} else {
					fmt.Println("The rule holds.")
				}
			}
		}
	}
}

func orNone(s []string) string {
	if len(s) == 0 {
		return "none"
	}
	return strings.Join(s, ", ")
}

func printStep(s engine.StepView) {
	with := strings.Join(s.With, ", ")
	if with != "" {
		with = " (" + with + ")"
	}
	fmt.Printf("  %d. %s: %s%s -> %d\n", s.N, s.Who, s.Summary, with, s.Exchange.Status)
}
