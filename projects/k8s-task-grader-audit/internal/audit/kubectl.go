package audit

import (
	"bytes"
	"fmt"
	"slices"
	"strconv"
	"strings"
	"time"

	appsv1 "k8s.io/api/apps/v1"
	corev1 "k8s.io/api/core/v1"
	"k8s.io/apimachinery/pkg/labels"
	"k8s.io/client-go/util/jsonpath"
	"sigs.k8s.io/yaml"
)

// Check is one line of a grader: a kubectl command and what it must give.
type Check struct {
	Name     string  `json:"name"`
	Run      string  `json:"run"`
	Expect   *string `json:"expect,omitempty"`
	Contains string  `json:"contains,omitempty"`
	Exit     *int    `json:"exit,omitempty"`
}

// CheckResult is what one check said about one solution.
type CheckResult struct {
	Name   string `json:"name"`
	Pass   bool   `json:"pass"`
	Got    string `json:"got"`
	Wanted string `json:"wanted"`
}

type unsupported struct{ what string }

func (u unsupported) Error() string { return u.what }

func parseGrader(text string) ([]Check, error) {
	var checks []Check
	if err := yaml.UnmarshalStrict([]byte(text), &checks); err != nil {
		return nil, fmt.Errorf("the grader must be a list of checks with name, run and one of expect, contains, exit: %s", tidy(err))
	}
	if len(checks) == 0 {
		return nil, fmt.Errorf("the grader has no check")
	}
	if len(checks) > 40 {
		return nil, fmt.Errorf("the grader has %d checks, this page takes 40", len(checks))
	}
	for i, c := range checks {
		if strings.TrimSpace(c.Name) == "" {
			return nil, fmt.Errorf("check %d has no name", i+1)
		}
		if _, err := words(c.Run); err != nil {
			return nil, fmt.Errorf("check %q: %w", c.Name, err)
		}
	}
	return checks, nil
}

func tidy(err error) string {
	s := strings.NewReplacer("error unmarshaling JSON: ", "", "error converting YAML to JSON: ", "", "while decoding JSON: ", "", "json: ", "", "yaml: ", "",
		"[]audit.Check", "list", "audit.Check", "check", "audit.goalFile", "goals", "Go value of type ", "").Replace(err.Error())
	if len(s) > 240 {
		s = s[:240] + "..."
	}
	return s
}

// words splits a command line with the quoting rules of a shell and refuses what only a shell could do.
func words(line string) ([]string, error) {
	var out []string
	var cur strings.Builder
	in, quote := false, rune(0)
	runes := []rune(line)
	for i := 0; i < len(runes); i++ {
		r := runes[i]
		switch {
		case quote == '\'' && r != '\'', quote == '"' && r != '"' && r != '\\':
			if quote == '"' && (r == '$' || r == '`') {
				return nil, unsupported{"variables are not supported: " + line}
			}
			cur.WriteRune(r)
		case quote == '"' && r == '\\':
			if i+1 < len(runes) && strings.ContainsRune(`"\$`, runes[i+1]) {
				i++
				r = runes[i]
			}
			cur.WriteRune(r)
		case quote != 0:
			quote = 0
		case r == '\'' || r == '"':
			quote, in = r, true
		case r == '\\' && i+1 < len(runes):
			i++
			cur.WriteRune(runes[i])
			in = true
		case r == ' ' || r == '\t' || r == '\n':
			if in {
				out = append(out, cur.String())
				cur.Reset()
				in = false
			}
		case strings.ContainsRune("|&;<>$`", r):
			return nil, unsupported{fmt.Sprintf("a pipe or other shell feature (%c) is not supported, use one kubectl command", r)}
		default:
			cur.WriteRune(r)
			in = true
		}
	}
	if quote != 0 {
		return nil, fmt.Errorf("a quote is not closed: %s", line)
	}
	if in {
		out = append(out, cur.String())
	}
	if len(out) < 2 || out[0] != "kubectl" {
		return nil, unsupported{"only kubectl commands can run here: " + line}
	}
	return out, nil
}

type command struct {
	args  []string
	flags map[string]string
	tail  []string
}

var flagNames = map[string]string{"-n": "namespace", "--namespace": "namespace", "-o": "output", "--output": "output",
	"-l": "selector", "--selector": "selector", "--for": "for", "--timeout": "timeout", "-c": "container", "--container": "container"}

func parseCommand(ws []string) (command, error) {
	c := command{flags: map[string]string{}}
	for i := 1; i < len(ws); i++ {
		w := ws[i]
		if w == "--" {
			c.tail = ws[i+1:]
			break
		}
		if !strings.HasPrefix(w, "-") {
			c.args = append(c.args, w)
			continue
		}
		name, value, has := strings.Cut(w, "=")
		if len(w) > 2 && !strings.HasPrefix(w, "--") && !has {
			name, value, has = w[:2], w[2:], true
		} else if strings.HasPrefix(w, "-o=") || strings.HasPrefix(w, "-n=") || strings.HasPrefix(w, "-l=") {
			name, value, has = w[:2], w[3:], true
		}
		if name == "--ignore-not-found" {
			c.flags["ignore"] = "true"
			continue
		}
		long, ok := flagNames[name]
		if !ok {
			return c, unsupported{"the option " + name + " is not supported"}
		}
		if !has {
			i++
			if i >= len(ws) {
				return c, fmt.Errorf("the option %s needs a value", name)
			}
			value = ws[i]
		}
		c.flags[long] = value
	}
	if len(c.args) == 0 {
		return c, unsupported{"kubectl needs a command such as get"}
	}
	if c.flags["namespace"] == "" {
		c.flags["namespace"] = "default"
	}
	return c, nil
}

type session struct {
	c   *cluster
	now int
}

// run executes one kubectl command and returns what it prints and its exit code.
func (s *session) run(line string) (string, int, error) {
	ws, err := words(line)
	if err != nil {
		return "", 0, err
	}
	cmd, err := parseCommand(ws)
	if err != nil {
		return "", 0, err
	}
	switch cmd.args[0] {
	case "get":
		return s.get(cmd)
	case "wait":
		return s.wait(cmd)
	case "rollout":
		if len(cmd.args) < 3 || cmd.args[1] != "status" {
			return "", 0, unsupported{"of kubectl rollout only status is supported"}
		}
		d, msg, err := s.deployment(cmd, cmd.args[2:])
		if err != nil || msg != "" {
			return msg, 1, err
		}
		return s.until(cmd, "timed out waiting for the rollout", d.Name+" successfully rolled out", func(t int) bool { return s.c.rolledOut(d, t) })
	case "exec":
		return s.exec(cmd)
	}
	return "", 0, unsupported{"kubectl " + cmd.args[0] + " is not supported. Supported: get, wait, rollout status, exec"}
}

func (s *session) find(cmd command, args []string) ([]object, kindInfo, string, error) {
	if len(args) == 0 {
		return nil, kindInfo{}, "", fmt.Errorf("the command names no resource")
	}
	kindName, name, slash := strings.Cut(args[0], "/")
	if !slash && len(args) > 1 {
		name = args[1]
	}
	if len(args) > 2 || slash && len(args) > 1 {
		return nil, kindInfo{}, "", unsupported{"more than one object name in a command is not supported"}
	}
	info, ok := kindOf(kindName)
	if !ok {
		return nil, info, "", unsupported{"this page does not model " + kindName}
	}
	ns := cmd.flags["namespace"]
	if info.clusterScoped {
		ns = ""
	}
	var all []object
	switch info.kind {
	case "Pod":
		for _, p := range s.c.pods(s.now) {
			all = append(all, p.object(s.now))
		}
	case "Endpoints":
		for _, o := range s.c.sorted() {
			if svc, ok := o.(*corev1.Service); ok {
				all = append(all, s.c.endpoints(svc, s.now))
			}
		}
	default:
		for _, o := range s.c.sorted() {
			if o.GetObjectKind().GroupVersionKind().Kind == info.kind {
				all = append(all, s.c.view(o, s.now))
			}
		}
	}
	sel, err := labels.Parse(cmd.flags["selector"])
	if err != nil {
		return nil, info, "", fmt.Errorf("the label selector is not valid: %w", err)
	}
	var found []object
	for _, o := range all {
		if o.GetNamespace() == ns && (name == "" || o.GetName() == name) && sel.Matches(labels.Set(o.GetLabels())) {
			found = append(found, o)
		}
	}
	if name != "" && len(found) == 0 {
		return nil, info, fmt.Sprintf("Error from server (NotFound): %s %q not found", info.qualified, name), nil
	}
	if name == "" {
		return found, info, "", nil
	}
	return found[:1], info, "", nil
}

func (s *session) get(cmd command) (string, int, error) {
	args := cmd.args[1:]
	found, info, missing, err := s.find(cmd, args)
	if err != nil {
		return "", 0, err
	}
	if missing != "" {
		if cmd.flags["ignore"] != "" {
			return "", 0, nil
		}
		return missing, 1, nil
	}
	output := cmd.flags["output"]
	if output == "name" {
		var lines []string
		for _, o := range found {
			lines = append(lines, info.qualified+"/"+o.GetName())
		}
		return strings.Join(lines, "\n"), 0, nil
	}
	template, ok := strings.CutPrefix(output, "jsonpath=")
	if !ok {
		return "", 0, unsupported{"kubectl get needs -o name or -o jsonpath=... here, so that the output is exact"}
	}
	single := strings.Contains(args[0], "/") || len(args) > 1
	var data any
	if single {
		data = toMap(found[0])
	} else {
		items := []any{}
		for _, o := range found {
			items = append(items, toMap(o))
		}
		data = map[string]any{"kind": "List", "apiVersion": "v1", "items": items}
	}
	// The same library that kubectl uses, so quoting, filters and missing keys behave the same.
	path := jsonpath.New("check").AllowMissingKeys(true)
	if err := path.Parse(template); err != nil {
		return "", 0, fmt.Errorf("the jsonpath is not valid: %w", err)
	}
	var out bytes.Buffer
	if err := path.Execute(&out, data); err != nil {
		return "error: " + err.Error(), 1, nil
	}
	return out.String(), 0, nil
}

func (s *session) deployment(cmd command, args []string) (*appsv1.Deployment, string, error) {
	found, info, missing, err := s.find(cmd, args)
	if err != nil || missing != "" {
		return nil, missing, err
	}
	if info.kind != "Deployment" || len(found) != 1 {
		return nil, "", unsupported{"name one deployment here"}
	}
	return s.c.objects[keyOf(found[0])].(*appsv1.Deployment), "", nil
}

// until moves the clock forward to the second the condition holds, or to the timeout.
func (s *session) until(cmd command, late, done string, holds func(int) bool) (string, int, error) {
	limit := 30
	if cmd.args[0] == "rollout" {
		limit = 600
	}
	if v := cmd.flags["timeout"]; v != "" {
		d, err := time.ParseDuration(v)
		if err != nil {
			return "", 0, fmt.Errorf("the timeout %q is not valid", v)
		}
		limit = int(d.Seconds())
	}
	for t := s.now; t <= s.now+min(limit, 600); t++ {
		if holds(t) {
			s.now = t
			return done, 0, nil
		}
	}
	s.now += limit
	return "error: " + late, 1, nil
}

func (s *session) wait(cmd command) (string, int, error) {
	want, ok := strings.CutPrefix(cmd.flags["for"], "condition=")
	if !ok {
		return "", 0, unsupported{"kubectl wait needs --for=condition=Available or --for=condition=Ready here"}
	}
	want = strings.ToLower(want)
	found, info, missing, err := s.find(cmd, cmd.args[1:])
	if err != nil {
		return "", 0, err
	}
	if missing != "" || len(found) == 0 {
		return missing + "error: no matching resources found", 1, nil
	}
	switch {
	case info.kind == "Deployment" && want == "available":
		return s.until(cmd, "timed out waiting for the condition", "condition met", func(t int) bool {
			return !slices.ContainsFunc(found, func(o object) bool { return !s.c.available(s.c.objects[keyOf(o)].(*appsv1.Deployment), t) })
		})
	case info.kind == "Pod" && want == "ready":
		return s.until(cmd, "timed out waiting for the condition", "condition met", func(t int) bool {
			ready := map[string]bool{}
			for _, p := range s.c.pods(t) {
				ready[p.ns+"/"+p.name] = p.ready(t)
			}
			return !slices.ContainsFunc(found, func(o object) bool { return !ready[o.GetNamespace()+"/"+o.GetName()] })
		})
	}
	return "", 0, unsupported{"kubectl wait works here for Available deployments and Ready pods"}
}

// hasClient reports whether the container that kubectl exec picks has /agnhost. Other images fail with an error of the runtime.
func hasClient(spec corev1.PodSpec, container string) bool {
	for _, k := range spec.Containers {
		if container == "" || k.Name == container {
			return strings.Contains(k.Image, "agnhost")
		}
	}
	return false
}

func (s *session) exec(cmd command) (string, int, error) {
	if len(cmd.tail) < 3 || cmd.tail[0] != "/agnhost" || cmd.tail[1] != "connect" {
		return "", 0, unsupported{"kubectl exec can only open a connection here: -- /agnhost connect service.namespace:port --timeout=2s"}
	}
	target := ""
	for _, a := range cmd.tail[2:] {
		if !strings.HasPrefix(a, "-") && target == "" {
			target = a
		}
	}
	ref := strings.Join(cmd.args[1:], " ")
	kind, name, ok := strings.Cut(ref, "/")
	info, known := kindOf(kind)
	if !ok || !known || info.kind != "Deployment" && info.kind != "Pod" {
		return "", 0, unsupported{"kubectl exec needs deploy/NAME or pod/NAME here"}
	}
	for _, p := range s.c.pods(s.now) {
		if p.ns == cmd.flags["namespace"] && p.ready(s.now) && (info.kind == "Deployment" && p.owner == name || info.kind == "Pod" && p.name == name) {
			if !hasClient(p.spec, cmd.flags["container"]) {
				return "", 0, unsupported{fmt.Sprintf("%s has no /agnhost to open a connection with (image %s). Test from a pod with the agnhost image", ref, p.spec.Containers[0].Image)}
			}
			if ok, why := s.c.connect(p, target, s.now); !ok {
				return why, 1, nil
			}
			return "", 0, nil
		}
	}
	return "Error from server: no running pod for " + ref, 1, nil
}

func (s *session) check(c Check) (CheckResult, error) {
	out, code, err := s.run(c.Run)
	r := CheckResult{Name: c.Name}
	if err != nil {
		return r, fmt.Errorf("check %q: %w", c.Name, err)
	}
	out = strings.TrimSpace(out)
	r.Got = out
	if code != 0 {
		r.Got = strings.TrimSpace("exit " + strconv.Itoa(code) + " " + out)
	} else if out == "" {
		r.Got = "exit 0, nothing printed"
	}
	want := 0
	if c.Exit != nil {
		want = *c.Exit
	}
	r.Pass = code == want
	var wanted []string
	if c.Exit != nil || c.Expect == nil && c.Contains == "" {
		wanted = append(wanted, "exit "+strconv.Itoa(want))
	}
	if c.Expect != nil {
		wanted = append(wanted, *c.Expect)
		r.Pass = r.Pass && out == strings.TrimSpace(*c.Expect)
	}
	if c.Contains != "" {
		wanted = append(wanted, "contains "+c.Contains)
		r.Pass = r.Pass && strings.Contains(out, c.Contains)
	}
	r.Wanted = strings.Join(wanted, ", ")
	return r, nil
}

// grade runs the whole grader, starting at the given second after the solution was applied.
func grade(c *cluster, checks []Check, at int) ([]CheckResult, bool, error) {
	s := &session{c: c, now: at}
	pass := true
	var out []CheckResult
	for _, k := range checks {
		r, err := s.check(k)
		if err != nil {
			return nil, false, err
		}
		pass = pass && r.Pass
		out = append(out, r)
	}
	return out, pass, nil
}
