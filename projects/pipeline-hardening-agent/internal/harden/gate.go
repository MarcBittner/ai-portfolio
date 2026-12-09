package harden

import (
	"fmt"
	"path"
	"reflect"
	"regexp"
	"slices"
	"sort"
	"strings"

	"gopkg.in/yaml.v3"
)

// Gate returns why `after` may not replace `before`. Empty means it may land.
func Gate(before, after string) []string {
	old, err := Scan(before)
	if err != nil {
		return []string{err.Error()}
	}
	now, err := Scan(after)
	if err != nil {
		return []string{err.Error()}
	}
	var why []string
	if Kind(before) != Kind(after) {
		return []string{"changed the kind of file"}
	}
	count := map[string]int{}
	for _, f := range old {
		count[f.Rule]++
	}
	for _, f := range now {
		if count[f.Rule]--; count[f.Rule] < 0 {
			why = append(why, "introduces a new "+f.Rule+" finding")
		}
	}
	if Kind(before) == Workflow {
		return append(why, gateWorkflow(before, after)...)
	}
	return append(why, gateDocker(before, after)...)
}

// shape reduces a script to what it runs, so moving an expression into a quoted variable compares equal.
func shape(script string, vars map[string]bool) string {
	s := exprs.ReplaceAllString(script, "§")
	s = regexp.MustCompile(`\$\{?([A-Za-z_][A-Za-z0-9_]*)\}?`).ReplaceAllStringFunc(s, func(m string) string {
		if vars[strings.Trim(m, "${}")] {
			return "§"
		}
		return m
	})
	s = strings.NewReplacer(`"`, "", `'`, "").Replace(s)
	return strings.Join(strings.Fields(s), " ")
}

// quoteState reports which shell quote is open after s.
func quoteState(s string) (single, double bool) {
	for i := 0; i < len(s); i++ {
		switch {
		case s[i] == '\\' && !single:
			i++
		case s[i] == '\'' && !double:
			single = !single
		case s[i] == '"' && !single:
			double = !double
		}
	}
	return
}

// quoted reports that every reference to a moved variable sits inside double quotes and no quote is left open.
func quoted(script string, vars map[string]bool) bool {
	if single, double := quoteState(script); single || double {
		return false
	}
	for name := range vars {
		for _, loc := range regexp.MustCompile(`\$\{?`+name+`\b`).FindAllStringIndex(script, -1) {
			if _, double := quoteState(script[:loc[0]]); !double {
				return false
			}
		}
	}
	return true
}

func decode(n *yaml.Node) any {
	var v any
	if n != nil {
		_ = n.Decode(&v)
	}
	return v
}

func gateWorkflow(before, after string) []string {
	a, _ := parse(before)
	b, _ := parse(after)
	var why []string
	if !reflect.DeepEqual(decode(field(a.root, "on")), decode(field(b.root, "on"))) {
		why = append(why, "changes the triggers")
	}
	if !slices.Equal(a.jobs, b.jobs) || len(a.steps) != len(b.steps) {
		return append(why, "adds, removes or renames a job or step")
	}
	why = append(why, gatePermissions(a, b)...)
	for i, x := range a.steps {
		y := b.steps[i]
		at := fmt.Sprintf("step %d of %s", x.index+1, x.job)
		for _, c := range y.node.Content {
			if c.Kind == yaml.ScalarNode && field(x.node, c.Value) == nil && slices.Contains([]string{"run", "uses", "shell", "if", "continue-on-error", "working-directory"}, c.Value) {
				why = append(why, at+" gains a "+c.Value+" key")
			}
		}
		oldName, oldRef, _ := strings.Cut(scalar(x.node, "uses"), "@")
		newName, newRef, _ := strings.Cut(scalar(y.node, "uses"), "@")
		if oldName != newName {
			why = append(why, at+" uses a different action")
		} else if oldRef != newRef && newRef != Pins[newName].SHA {
			why = append(why, at+" pins "+newName+" to a commit that is not in the reviewed pin list")
		}
		oldEnv, newEnv := field(x.node, "env"), field(y.node, "env")
		vars := map[string]bool{}
		source := scalar(x.node, "run") + scalar(field(x.node, "with"), "prompt")
		if newEnv != nil {
			for j := 0; j+1 < len(newEnv.Content); j += 2 {
				k, v := newEnv.Content[j].Value, newEnv.Content[j+1].Value
				if scalar(oldEnv, k) == v {
					continue
				}
				m := exprs.FindStringSubmatch(v)
				if m == nil || m[0] != v || !slices.ContainsFunc(exprs.FindAllStringSubmatch(source, -1), func(e []string) bool { return e[1] == m[1] }) || field(oldEnv, k) != nil {
					why = append(why, at+" sets env "+k+" to something the step did not already use")
				}
				vars[k] = true
			}
		}
		if oldEnv != nil {
			for j := 0; j+1 < len(oldEnv.Content); j += 2 {
				if field(newEnv, oldEnv.Content[j].Value) == nil {
					why = append(why, at+" drops env "+oldEnv.Content[j].Value)
				}
			}
		}
		if shape(scalar(x.node, "run"), vars) != shape(scalar(y.node, "run"), vars) {
			why = append(why, at+" changes what the script runs")
		}
		if len(vars) > 0 && !quoted(scalar(y.node, "run"), vars) {
			why = append(why, at+" uses a moved value outside double quotes, or leaves a quote open")
		}
		for name := range vars {
			if regexp.MustCompile(`\beval\b`).MatchString(scalar(y.node, "run")) || strings.Contains(scalar(y.node, "run"), "'$"+name) {
				why = append(why, at+" re-expands or single-quotes "+name)
			}
		}
		why = append(why, gateWith(at, x.node, y.node, vars)...)
		why = append(why, gateKept(at, x.node, y.node)...)
	}
	return why
}

// gateKept requires every outside value taken out of a script or prompt to still reach it through env.
func gateKept(at string, x, y *yaml.Node) []string {
	text := func(n *yaml.Node) string { return scalar(n, "run") + "\n" + scalar(field(n, "with"), "prompt") }
	var why []string
	for _, e := range untrusted(text(x)) {
		if slices.Contains(untrusted(text(y)), e) {
			continue
		}
		env, kept := field(y, "env"), false
		for i := 0; env != nil && i+1 < len(env.Content); i += 2 {
			m := exprs.FindStringSubmatch(env.Content[i+1].Value)
			name := regexp.MustCompile(`\b` + regexp.QuoteMeta(env.Content[i].Value) + `\b`)
			kept = kept || m != nil && m[1] == e && name.MatchString(text(y))
		}
		if !kept {
			why = append(why, at+" loses the value of "+e+": it is not passed through env and used")
		}
	}
	return why
}

func gateWith(at string, x, y *yaml.Node, vars map[string]bool) []string {
	ow, _ := decode(field(x, "with")).(map[string]any)
	nw, _ := decode(field(y, "with")).(map[string]any)
	var why []string
	keys := map[string]bool{}
	for k := range ow {
		keys[k] = true
	}
	for k := range nw {
		keys[k] = true
	}
	for k := range keys {
		if reflect.DeepEqual(ow[k], nw[k]) {
			continue
		}
		o, _ := ow[k].(string)
		n, _ := nw[k].(string)
		if k != "prompt" || !isAgent(x) {
			why = append(why, at+" changes input "+k)
		} else if keep := exprs.Split(o, -1); !containsAll(n, keep) {
			why = append(why, at+" rewrites the agent's instructions")
		} else if len(strings.Fields(n)) > len(strings.Fields(o))+40 {
			why = append(why, at+" adds new instructions to the agent")
		}
	}
	sort.Strings(why)
	return why
}

func containsAll(s string, parts []string) bool {
	flat := strings.Join(strings.Fields(s), " ")
	for _, p := range parts {
		if p = strings.Trim(strings.Join(strings.Fields(p), " "), ` .:"'`); len(p) > 3 && !strings.Contains(flat, p) {
			return false
		}
	}
	return true
}

// gatePermissions rejects any write scope the file did not already grant, except what a push step needs.
func gatePermissions(a, b workflow) []string {
	writes := func(w workflow) map[string]bool {
		out := map[string]bool{}
		add := func(job string, n *yaml.Node) {
			if n == nil {
				return
			}
			if n.Value == "write-all" {
				out[job+"/*"] = true
			}
			for i := 0; i+1 < len(n.Content); i += 2 {
				if n.Content[i+1].Value == "write" {
					out[job+"/"+n.Content[i].Value] = true
				}
			}
		}
		add("", field(w.root, "permissions"))
		for _, j := range w.jobs {
			add(j, field(field(field(w.root, "jobs"), j), "permissions"))
		}
		return out
	}
	had := writes(a)
	var why []string
	for k := range writes(b) {
		if !had[k] && !had["/*"] {
			why = append(why, "grants a new write permission ("+strings.TrimPrefix(k, "/")+")")
		}
	}
	sort.Strings(why)
	return why
}

func gateDocker(before, after string) []string {
	type facts struct {
		start    []string
		copies   map[string]bool
		runs     []string
		settings map[string]bool
		final    string
	}
	read := func(src string) facts {
		f := facts{copies: map[string]bool{}, settings: map[string]bool{}}
		for _, in := range instructions(src) {
			p := strings.Fields(in.text)
			switch op := strings.ToUpper(p[0]); op {
			case "FROM":
				f.final = p[1]
			case "CMD", "ENTRYPOINT":
				for _, w := range regexp.MustCompile(`[^\s\[\]",]+`).FindAllString(strings.TrimPrefix(in.text, p[0]), -1) {
					f.start = append(f.start, path.Base(w))
				}
			case "COPY", "ADD":
				if len(p) > 2 && !strings.HasPrefix(p[1], "--from") {
					for _, s := range p[1 : len(p)-1] {
						f.copies[s] = true
					}
				}
			case "RUN":
				for _, c := range strings.Split(strings.TrimPrefix(in.text, p[0]), "&&") {
					f.runs = append(f.runs, strings.Join(strings.Fields(c), " "))
				}
			case "ENV", "EXPOSE", "WORKDIR":
				f.settings[in.text] = true
			}
		}
		return f
	}
	a, b := read(before), read(after)
	var why []string
	if !minimalBase(b.final) {
		why = append(why, "final stage is not an approved minimal image")
	}
	// The binary may be renamed or moved by the multi-stage build, but not gain or lose arguments.
	if len(a.start) != len(b.start) || len(a.start) > 1 && !slices.Equal(a.start[1:], b.start[1:]) {
		why = append(why, "changes the start command")
	}
	for s := range a.copies {
		if !b.copies[s] {
			why = append(why, "no longer copies "+s)
		}
	}
	for s := range b.copies {
		if !a.copies[s] {
			why = append(why, "copies a new path "+s)
		}
	}
	for s := range a.settings {
		if strings.HasPrefix(s, "EXPOSE") && !b.settings[s] {
			why = append(why, "drops "+s)
		}
	}
	for _, c := range b.runs {
		known := slices.Contains(a.runs, c) || slices.ContainsFunc(a.runs, func(o string) bool {
			return strings.HasPrefix(c, "CGO_ENABLED=0 ") && sameBuild(o, strings.TrimPrefix(c, "CGO_ENABLED=0 ")) || sameBuild(o, c)
		})
		if !known {
			why = append(why, "runs a new command: "+c)
		}
	}
	why = append(why, gatePaths(after)...)
	sort.Strings(why)
	return why
}

// gatePaths follows the binary through a multi-stage Go build: built, copied, then started.
func gatePaths(src string) []string {
	workdir, static := "/", false
	built, shipped := map[string]bool{}, map[string]bool{}
	var why []string
	multi := false
	abs := func(p string) string {
		if path.IsAbs(p) {
			return path.Clean(p)
		}
		return path.Join(workdir, p)
	}
	out := regexp.MustCompile(`go build\b.*? -o (\S+)`)
	for _, in := range instructions(src) {
		p := strings.Fields(in.text)
		switch strings.ToUpper(p[0]) {
		case "FROM":
			workdir = "/"
		case "WORKDIR":
			if len(p) > 1 {
				workdir = abs(p[1])
			}
		case "RUN":
			if m := out.FindStringSubmatch(in.text); m != nil {
				built[abs(m[1])] = true
				static = strings.Contains(in.text, "CGO_ENABLED=0")
			}
		case "COPY":
			if len(p) == 4 && strings.HasPrefix(p[1], "--from=") {
				multi = true
				from := path.Clean("/" + p[2])
				if !built[from] {
					why = append(why, "copies "+from+" from the build stage, but nothing builds that path")
				}
				dst := p[3]
				if dst == "." || strings.HasSuffix(dst, "/") {
					dst = path.Join(dst, path.Base(from))
				}
				shipped[abs(dst)] = true
			}
		case "ENTRYPOINT", "CMD":
			w := regexp.MustCompile(`[^\s\[\]",]+`).FindString(strings.TrimPrefix(in.text, p[0]))
			if multi && strings.Contains(w, "/") && !shipped[abs(w)] {
				why = append(why, "starts "+w+", which is not in the shipped image")
			}
		}
	}
	if multi && len(built) > 0 && !static {
		why = append(why, "the Go build needs CGO_ENABLED=0 to run on a static image")
	}
	return why
}

// sameBuild allows a `go build` to choose a different -o path and nothing else.
func sameBuild(a, b string) bool {
	strip := func(s string) string {
		return regexp.MustCompile(` -o \S+`).ReplaceAllString(strings.TrimPrefix(s, "CGO_ENABLED=0 "), "")
	}
	return strings.HasPrefix(strip(a), "go build") && strip(a) == strip(b)
}
