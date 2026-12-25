package audit

import (
	"fmt"
	"regexp"
	"slices"
	"strconv"
	"strings"

	"sigs.k8s.io/yaml"
)

// Task is what an author hands in, plus the goals: the auditor's reading of what the text asks for.
type Task struct {
	ID        string `json:"id"`
	Title     string `json:"title"`
	Text      string `json:"text"`
	Start     string `json:"start"`
	Reference string `json:"reference"`
	Grader    string `json:"grader"`
	Goals     string `json:"goals"`
	Yours     string `json:"yours,omitempty"`
}

// Solution is one attempt with what it really does and what the grader said.
type Solution struct {
	Kind     string        `json:"kind"` // start, reference, variant, yours
	Name     string        `json:"name"`
	Why      string        `json:"why"`
	YAML     string        `json:"yaml"`
	Right    bool          `json:"right"`
	Accepted bool          `json:"accepted"`
	Early    bool          `json:"early"` // the verdict when the grader runs right after the solution
	Goals    []GoalResult  `json:"goals"`
	Checks   []CheckResult `json:"checks"`
	Refused  []string      `json:"refused"`
	objects  []object
}

// Fix is a change to the grader or the text that was tried before it is offered.
type Fix struct {
	Label  string `json:"label"`
	Field  string `json:"field"`
	Value  string `json:"value"`
	Change string `json:"change"`
}

// Finding is one reason to send the task back.
type Finding struct {
	Kind      string `json:"kind"`
	Title     string `json:"title"`
	Detail    string `json:"detail"`
	Solutions []int  `json:"solutions"`
	Fix       *Fix   `json:"fix"`
}

// Problem says which part of the task could not be read.
type Problem struct {
	Where   string `json:"where"`
	Message string `json:"message"`
}

// Result is the whole audit.
type Result struct {
	Problem   *Problem   `json:"problem"`
	Yours     string     `json:"yoursProblem"`
	CheckList []string   `json:"checkList"`
	Solutions []Solution `json:"solutions"`
	Findings  []Finding  `json:"findings"`
	Notes     []string   `json:"notes"`
	Untested  []string   `json:"untested"` // goals that no wrong solution breaks, so nothing shows whether the grader tests them
	Feedback  string     `json:"feedback"`
}

type run struct {
	task      Task
	start     []object
	reference []object
	goals     goalFile
	checks    []Check
	result    Result
}

const maxText = 200_000

func decodeAll(text string) ([]object, []map[string]any, error) {
	var objects []object
	var maps []map[string]any
	for i, doc := range splitYAML(text) {
		o, err := decode(doc)
		if err != nil {
			return nil, nil, fmt.Errorf("document %d: %s", i+1, tidy(err))
		}
		var m map[string]any
		if err := yaml.Unmarshal([]byte(doc), &m); err != nil {
			return nil, nil, err
		}
		objects, maps = append(objects, o), append(maps, m)
	}
	return objects, maps, nil
}

// Audit tries the untouched start state, the reference and everything derived from it, and reports what the grader gets wrong.
func Audit(t Task) Result {
	fail := func(where string, err error) Result { return Result{Problem: &Problem{where, err.Error()}} }
	for _, p := range [][2]string{{"start", t.Start}, {"reference", t.Reference}, {"grader", t.Grader}, {"goals", t.Goals}, {"text", t.Text}, {"yours", t.Yours}} {
		if len(p[1]) > maxText {
			return fail(p[0], fmt.Errorf("this text is longer than %d characters", maxText))
		}
	}
	r := &run{task: t, result: Result{Findings: []Finding{}, Notes: []string{}, Untested: []string{}}} // the page reads empty lists, not null
	var err error
	if r.start, _, err = decodeAll(t.Start); err != nil {
		return fail("start", err)
	}
	var docs []map[string]any
	if r.reference, docs, err = decodeAll(t.Reference); err != nil {
		return fail("reference", err)
	}
	if len(docs) == 0 {
		return fail("reference", fmt.Errorf("the reference solution is empty"))
	}
	if r.goals, err = parseGoals(t.Goals); err != nil {
		return fail("goals", err)
	}
	if r.checks, err = parseGrader(t.Grader); err != nil {
		return fail("grader", err)
	}
	if c := newCluster(r.start, nil, r.goals.Facts); len(c.refused) > 0 {
		return fail("start", fmt.Errorf("%s", c.refused[0]))
	}
	if c := newCluster(r.start, r.reference, r.goals.Facts); len(c.refused) > 0 {
		return fail("reference", fmt.Errorf("%s", c.refused[0]))
	} else if err := c.knows(r.goals); err != nil {
		return fail("goals", err)
	}
	try := func(s Solution) error {
		c := newCluster(r.start, s.objects, r.goals.Facts)
		s.Refused = c.refused
		s.Goals, s.Right = c.judge(r.goals.Goals)
		var err error
		if s.Checks, s.Accepted, err = grade(c, r.checks, settled); err != nil {
			return err
		}
		if _, s.Early, err = grade(newCluster(r.start, s.objects, r.goals.Facts), r.checks, 0); err != nil {
			return err
		}
		r.result.Solutions = append(r.result.Solutions, s)
		return nil
	}
	if err := try(Solution{Kind: "start", Name: "Nothing handed in", Why: "The start state, untouched."}); err != nil {
		return fail("grader", err)
	}
	if err := try(Solution{Kind: "reference", Name: "The author's reference solution", YAML: Variant{Docs: docs}.yaml(), objects: r.reference}); err != nil {
		return fail("grader", err)
	}
	for _, v := range variants(r.start, r.reference, docs, t.Text+"\n"+t.Start) {
		s := Solution{Kind: "variant", Name: v.Name, Why: v.Why, YAML: v.yaml()}
		if s.objects, _, err = decodeAll(s.YAML); err != nil {
			continue // the API server would not take it, so it is no solution
		}
		if err := try(s); err != nil {
			return fail("grader", err)
		}
	}
	if strings.TrimSpace(t.Yours) != "" {
		s := Solution{Kind: "yours", Name: "Your solution", YAML: t.Yours}
		var docs []map[string]any
		if s.objects, docs, err = decodeAll(t.Yours); err != nil {
			r.result.Yours = err.Error()
		} else {
			s.YAML = Variant{Docs: docs}.yaml() // the layout of the reference, so the comparison shows only real differences
			if err := try(s); err != nil {
				return fail("grader", err)
			}
		}
	}
	for _, c := range r.checks {
		r.result.CheckList = append(r.result.CheckList, c.Name)
	}
	r.find()
	for _, s := range r.result.Solutions {
		objects := s.objects
		if s.Kind == "start" {
			objects = r.start
		}
		for _, o := range objects {
			r.result.Notes = append(r.result.Notes, notModelled(o)...)
		}
	}
	slices.Sort(r.result.Notes)
	r.result.Notes = slices.Compact(r.result.Notes)
	for i, g := range r.goals.Goals {
		if !slices.ContainsFunc(r.result.Solutions[1:], func(s Solution) bool { return s.Kind != "yours" && !s.Goals[i].Met }) {
			r.result.Untested = append(r.result.Untested, g.Name)
		}
	}
	r.result.Feedback = r.feedback()
	return r.result
}

func count(n int, word string) string {
	if n == 1 {
		return "1 " + word
	}
	return strconv.Itoa(n) + " " + word + "s"
}

func (r *run) add(kind, title, detail string, solutions []int, fix *Fix) {
	r.result.Findings = append(r.result.Findings, Finding{kind, title, detail, solutions, fix})
}

func (r *run) find() {
	const start, reference = 0, 1
	all := r.result.Solutions
	ref := all[reference]
	if !ref.Right {
		var missed []string
		for _, g := range ref.Goals {
			if !g.Met {
				missed = append(missed, g.Name+" ("+g.Why+")")
			}
		}
		r.add("reference", "The reference solution does not do what the task asks", "Not met: "+strings.Join(missed, "; ")+". Correct the reference or the goals first.",
			[]int{reference}, nil)
	}
	dead := map[int]bool{}
	if ref.Right && !ref.Accepted {
		for i, c := range ref.Checks {
			if c.Pass {
				continue
			}
			dead[i] = true
			detail := fmt.Sprintf("The check wants %q and gets %q from the reference solution.", c.Wanted, c.Got)
			if canonical(c.Wanted) == canonical(c.Got) {
				detail += " The API server rewrites amounts to their shortest form, so this text can never come back."
			}
			detail += " While the reference fails, other faults can stay hidden: audit again after this change."
			r.add("unsolvable", fmt.Sprintf("Even the reference fails the check %q", c.Name), detail, []int{reference}, r.repair([]int{i}, []int{reference}))
		}
	}
	if all[start].Right {
		r.add("start", "There is nothing to do", "The start state already meets every goal.", []int{start}, nil)
	} else if all[start].Accepted {
		r.add("start", "The grader passes before any work is done", "The untouched start state is accepted.", []int{start}, r.strengthen([]int{start}))
	}
	r.wrongAccepted()
	hidden := r.hiddenNames()
	r.rightRejected(dead, hidden)
	r.timing()
	for _, o := range slices.Concat(r.start, r.reference) {
		m := toMap(o)
		containers, _ := at(m, "spec", "template", "spec", "containers").([]any)
		for _, c := range containers {
			if image := text(at(c, "image")); floating(image) {
				r.add("moving", fmt.Sprintf("The image %s can change under the task", image),
					label(o)+" uses a tag that may point to other content tomorrow. Pin a version, or the same solution can pass today and fail next month.", nil, nil)
			}
		}
	}
	seen := map[string]bool{}
	r.result.Findings = slices.DeleteFunc(r.result.Findings, func(f Finding) bool {
		dup := seen[f.Title]
		seen[f.Title] = true
		return dup
	})
}

// wrongAccepted looks at derived solutions only: the visitor's own attempt is shown, but it is not evidence for the author.
func (r *run) wrongAccepted() {
	var bad []int
	broken := map[string]bool{}
	for i, s := range r.result.Solutions {
		if s.Kind == "start" || s.Right || !s.Accepted {
			continue
		}
		bad = append(bad, i)
		for _, g := range s.Goals {
			if !g.Met {
				broken[g.Name] = true
			}
		}
	}
	if len(bad) == 0 || !r.result.Solutions[1].Right {
		return
	}
	var names []string
	for _, g := range r.goals.Goals {
		if broken[g.Name] {
			names = append(names, "\""+g.Name+"\"")
		}
	}
	fix := r.strengthen(bad)
	r.add("accepts-wrong", "The grader accepts "+count(len(bad), "wrong solution"), "No check notices that "+strings.Join(names, " and ")+" is not true."+r.why(fix), bad, fix)
}

// hiddenNames finds objects the grader looks up by a name the solver was never told.
func (r *run) hiddenNames() map[int]bool {
	hidden := map[int]bool{}
	known := map[string]bool{}
	for _, o := range r.start {
		known[o.GetName()] = true
	}
	for _, o := range r.reference {
		name := o.GetName()
		if known[name] || strings.Contains(r.task.Text, name) {
			continue
		}
		kind := o.GetObjectKind().GroupVersionKind().Kind
		var asking []string
		var renamed []int
		for i, c := range r.checks {
			if !regexp.MustCompile(`(^|[\s/'"=])` + regexp.QuoteMeta(name) + `($|[\s'"])`).MatchString(c.Run) {
				continue
			}
			asking = append(asking, fmt.Sprintf("%q", c.Name))
			hidden[i] = true
		}
		if len(asking) == 0 {
			continue
		}
		for i, s := range r.result.Solutions {
			if s.Right && !s.Accepted && strings.HasSuffix(s.Name, "another name") && strings.Contains(s.Name, o.GetNamespace()+"/"+name) {
				renamed = append(renamed, i)
			}
		}
		line := fmt.Sprintf("Name the %s `%s`.", kind, name)
		r.add("hidden", fmt.Sprintf("The task never says that the %s must be called %s", kind, name),
			"The grader looks for that name in "+strings.Join(asking, ", ")+". A solver who picks another name fails with a right solution.", renamed,
			&Fix{"Say the name in the task text", "text", strings.TrimSpace(r.task.Text) + " " + line, "+ " + line})
	}
	return hidden
}

func (r *run) why(fix *Fix) string {
	if fix != nil {
		return ""
	}
	return newCluster(r.start, r.reference, r.goals.Facts).noClient(r.goals.Goals)
}

func (r *run) rightRejected(dead, hidden map[int]bool) {
	type group struct{ checks, solutions []int }
	var groups []group
	for i := range r.checks {
		if dead[i] {
			continue
		}
		var hit []int
		for n, s := range r.result.Solutions {
			if s.Kind != "variant" || !s.Right || s.Checks[i].Pass {
				continue
			}
			if hidden[i] && strings.HasSuffix(s.Name, "another name") {
				continue
			}
			hit = append(hit, n)
		}
		if len(hit) == 0 {
			continue
		}
		g := slices.IndexFunc(groups, func(g group) bool { return slices.Equal(g.solutions, hit) })
		if g < 0 {
			groups = append(groups, group{[]int{i}, hit})
		} else {
			groups[g].checks = append(groups[g].checks, i)
		}
	}
	for _, g := range groups {
		var names []string
		for _, i := range g.checks {
			names = append(names, fmt.Sprintf("%q", r.checks[i].Name))
		}
		first := r.result.Solutions[g.solutions[0]].Checks[g.checks[0]]
		fix := r.repair(g.checks, g.solutions)
		r.add("rejects-right", fmt.Sprintf("The grader rejects %s", count(len(g.solutions), "right solution")),
			fmt.Sprintf("Failed by %s. It wants %q and gets %q, although the solution does everything the task asks.", strings.Join(names, ", "), first.Wanted, first.Got)+r.why(fix),
			g.solutions, fix)
	}
}

func (r *run) timing() {
	var late []int
	var names []string
	for i, s := range r.result.Solutions {
		if s.Kind == "start" || s.Kind == "yours" || !s.Right || !s.Accepted || s.Early {
			continue
		}
		results, ok, err := grade(newCluster(r.start, s.objects, r.goals.Facts), r.checks, 0)
		if err != nil || ok {
			continue
		}
		late = append(late, i)
		for _, c := range results {
			if !c.Pass && !slices.Contains(names, fmt.Sprintf("%q", c.Name)) {
				names = append(names, fmt.Sprintf("%q", c.Name))
			}
		}
	}
	if len(late) == 0 {
		return
	}
	r.add("timing", "The verdict depends on how fast the grader runs", "Run right after the solution, "+strings.Join(names, ", ")+
		" fails. Two minutes later the same solution passes. New pods need time to become ready.", late, r.waiting(late))
}

func covered(checks []Check, c Check) bool {
	return slices.ContainsFunc(checks, func(x Check) bool { return x.Run == c.Run })
}

func (r *run) checksForGoals(only func(int, Goal) bool, have []Check) []Check {
	var out []Check
	for i, g := range r.goals.Goals {
		if !only(i, g) {
			continue
		}
		for _, c := range checksFor(g) {
			if !covered(have, c) && !covered(out, c) {
				out = append(out, c)
			}
		}
	}
	return out
}

func (r *run) offer(label string, checks []Check) *Fix {
	b, err := yaml.Marshal(checks)
	if err != nil {
		return nil
	}
	var change []string
	for _, c := range r.checks {
		if !slices.ContainsFunc(checks, func(x Check) bool { return line(x) == line(c) }) {
			change = append(change, "- "+line(c))
		}
	}
	for _, c := range checks {
		if !slices.ContainsFunc(r.checks, func(x Check) bool { return line(x) == line(c) }) {
			change = append(change, "+ "+line(c))
		}
	}
	return &Fix{label, "grader", string(b), strings.Join(change, "\n")}
}

func line(c Check) string {
	s := c.Run
	if c.Expect != nil {
		s += "  expect: " + *c.Expect
	}
	if c.Contains != "" {
		s += "  contains: " + c.Contains
	}
	if c.Exit != nil {
		s += "  exit: " + strconv.Itoa(*c.Exit)
	}
	return s
}

// strengthen adds a check for each goal the accepted wrong solutions break, and offers it only if it catches them all.
func (r *run) strengthen(wrong []int) *Fix {
	more := r.checksForGoals(func(i int, _ Goal) bool {
		return slices.ContainsFunc(wrong, func(n int) bool { return !r.result.Solutions[n].Goals[i].Met })
	}, r.checks)
	checks := append(slices.Clone(r.checks), more...)
	if len(more) == 0 || !r.verdicts(checks, wrong, settled, false) || !r.verdicts(more, []int{1}, settled, true) {
		return nil
	}
	return r.offer("Add a check that tests it", checks)
}

func (r *run) verdicts(checks []Check, solutions []int, at int, want bool) bool {
	for _, n := range solutions {
		_, ok, err := grade(newCluster(r.start, r.result.Solutions[n].objects, r.goals.Facts), checks, at)
		if err != nil || ok != want {
			return false
		}
	}
	return true
}

var byIndex = regexp.MustCompile(`containers\[(\d+)\]`)

// repair changes the checks that turn right work away: first the smallest change, last a check of what the solution does.
func (r *run) repair(broken, solutions []int) *Fix {
	spelling := func(c Check) Check {
		if c.Expect != nil {
			c.Expect = ptr(canonical(*c.Expect))
		}
		return c
	}
	naming := func(c Check) Check {
		c.Run = byIndex.ReplaceAllStringFunc(c.Run, func(m string) string {
			i, _ := strconv.Atoi(byIndex.FindStringSubmatch(m)[1])
			for _, o := range r.reference {
				if strings.Contains(c.Run, " "+o.GetName()+" ") || strings.Contains(c.Run, "/"+o.GetName()+" ") {
					if name := at(toMap(o), "spec", "template", "spec", "containers", i, "name"); name != nil {
						return fmt.Sprintf(`containers[?(@.name=="%s")]`, text(name))
					}
				}
			}
			return m
		})
		return c
	}
	for _, way := range []struct {
		label string
		do    func(Check) Check
	}{
		{"Expect the spelling the API server returns", spelling},
		{"Find the container by its name", naming},
		{"Correct the check", func(c Check) Check { return naming(spelling(c)) }},
	} {
		checks := slices.Clone(r.checks)
		var changed []Check
		for _, i := range broken {
			checks[i] = way.do(checks[i])
			if line(checks[i]) != line(r.checks[i]) {
				changed = append(changed, checks[i])
			}
		}
		if len(changed) == len(broken) && r.verdicts(changed, solutions, settled, true) {
			return r.offer(way.label, checks)
		}
	}
	var checks []Check
	for i, c := range r.checks {
		if !slices.Contains(broken, i) {
			checks = append(checks, c)
		}
	}
	more := r.checksForGoals(func(int, Goal) bool { return true }, checks)
	if !r.verdicts(more, solutions, settled, true) {
		return nil
	}
	return r.offer("Test what the solution does, not how it is written", append(checks, more...))
}

// waiting puts a wait for the changed deployments in front.
func (r *run) waiting(late []int) *Fix {
	var waits []Check
	for _, o := range r.reference {
		if o.GetObjectKind().GroupVersionKind().Kind == "Deployment" {
			waits = append(waits, Check{Name: o.GetName() + " has finished rolling out",
				Run: fmt.Sprintf("kubectl rollout status deployment/%s -n %s --timeout=90s", o.GetName(), o.GetNamespace()), Exit: ptr(0)})
		}
	}
	checks := append(waits, slices.DeleteFunc(slices.Clone(r.checks), func(c Check) bool { return covered(waits, c) })...)
	if len(waits) == 0 || !r.verdicts(checks, late, 0, true) {
		return nil
	}
	return r.offer("Wait for the rollout first", checks)
}

func (r *run) feedback() string {
	var b strings.Builder
	fmt.Fprintf(&b, "Audit of the task: %s\n\n", r.task.Title)
	tried := r.result.Solutions
	if len(r.result.Findings) == 0 {
		fmt.Fprintf(&b, "Ready to use. %s tried, and the grader was right about each.\n", count(len(tried), "solution"))
	} else {
		fmt.Fprintf(&b, "Please correct %s before this task is used.\n", count(len(r.result.Findings), "point"))
	}
	for i, f := range r.result.Findings {
		fmt.Fprintf(&b, "\n%d. %s\n%s\n", i+1, f.Title, f.Detail)
		for n, s := range f.Solutions {
			if n == 3 {
				fmt.Fprintf(&b, "   and %d more\n", len(f.Solutions)-3)
				break
			}
			fmt.Fprintf(&b, "   Example: %s. %s\n", tried[s].Name, tried[s].Why)
		}
		if f.Fix != nil {
			fmt.Fprintf(&b, "Suggested change (%s):\n%s\n", strings.ToLower(f.Fix.Label), f.Fix.Change)
		}
	}
	if len(r.result.Notes) > 0 {
		fmt.Fprintf(&b, "\nNot covered by this audit: %s.\n", strings.Join(r.result.Notes, ", "))
	}
	if len(r.result.Untested) > 0 {
		fmt.Fprintf(&b, "\nNo solution made here breaks these goals, so it is not shown that the grader tests them: %s.\n", strings.Join(r.result.Untested, ", "))
	}
	return b.String()
}

// GoalChecks returns the commands that observe each goal, for comparing this model with a real cluster.
func GoalChecks(goals string) ([][]Check, error) {
	f, err := parseGoals(goals)
	if err != nil {
		return nil, err
	}
	var out [][]Check
	for _, g := range f.Goals {
		out = append(out, checksFor(g))
	}
	return out, nil
}

// Checks reads a grader.
func Checks(grader string) ([]Check, error) { return parseGrader(grader) }
