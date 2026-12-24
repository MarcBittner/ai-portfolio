package engine

import (
	_ "embed"
	"fmt"
	"go/format"
	"net/url"
	"regexp"
	"slices"
	"strconv"
	"strings"

	"consentpath/internal/openapi"
	"consentpath/internal/rules"
)

//go:embed helpers.txt
var testHelpers string

var envRef = regexp.MustCompile(`\$\{([A-Z][A-Z0-9_]*)\}`)

// expr writes a string as Go code. A value that came from the environment is read from there again.
func (w *world) expr(s string) string {
	s = w.e.Secrets.Hide(s)
	var parts []string
	for s != "" {
		loc := envRef.FindStringSubmatchIndex(s)
		if loc == nil {
			parts = append(parts, strconv.Quote(s))
			break
		}
		if loc[0] > 0 {
			parts = append(parts, strconv.Quote(s[:loc[0]]))
		}
		parts = append(parts, "os.Getenv("+strconv.Quote(s[loc[2]:loc[3]])+")")
		s = s[loc[1]:]
	}
	if len(parts) == 0 {
		return `""`
	}
	return strings.Join(parts, " + ")
}

func goSource(s Source) string {
	in, path, _ := strings.Cut(s.Output, ":")
	if in == "header" {
		return fmt.Sprintf("a%d.etag", s.Step+1)
	}
	return fmt.Sprintf("a%d.get(%q)", s.Step+1, path)
}

func goValue(v Value, step int, gives string) string {
	switch {
	case v.From != nil:
		return goSource(*v.From)
	case v.Mail != nil:
		return fmt.Sprintf("mail%d.get(%q)", step+1, gives)
	}
	return fmt.Sprintf("%#v", v.Lit)
}

func goWant(m map[string]any) string {
	keys := make([]string, 0, len(m))
	for k := range m {
		keys = append(keys, k)
	}
	slices.Sort(keys)
	out := "want{"
	for _, k := range keys {
		out += fmt.Sprintf("%q: %#v, ", k, m[k])
	}
	return strings.TrimSuffix(out, ", ") + "}"
}

// goPath turns "/a/{x}/b" into Go code that joins the parts.
func goPath(path string, fill map[string]string) string {
	var parts []string
	for {
		open := strings.Index(path, "{")
		if open < 0 {
			break
		}
		end := open + strings.Index(path[open:], "}")
		parts = append(parts, strconv.Quote(path[:open]))
		if v, ok := fill[path[open+1:end]]; ok {
			parts = append(parts, v)
		}
		path = path[end+1:]
	}
	if path != "" {
		parts = append(parts, strconv.Quote(path))
	}
	return strings.Join(parts, " + ")
}

type tree map[string]any

func (t tree) put(path, code string) {
	parts := strings.Split(path, ".")
	for _, p := range parts[:len(parts)-1] {
		if _, ok := t[p].(tree); !ok {
			t[p] = tree{}
		}
		t = t[p].(tree)
	}
	t[parts[len(parts)-1]] = code
}

func (t tree) code() string {
	keys := make([]string, 0, len(t))
	for k := range t {
		keys = append(keys, k)
	}
	slices.Sort(keys)
	out := "want{"
	for _, k := range keys {
		v, ok := t[k].(string)
		if !ok {
			v = t[k].(tree).code()
		}
		out += fmt.Sprintf("%q: %s, ", k, v)
	}
	return strings.TrimSuffix(out, ", ") + "}"
}

func (w *world) goHeaders(pairs []string) string {
	if len(pairs) == 0 {
		return "nil"
	}
	return "map[string]string{" + strings.Join(pairs, ", ") + "}"
}

func (w *world) goStatic(h map[string]string) []string {
	var out []string
	for _, k := range sortedKeys(h) {
		if rules.Credential(h[k]) == nil {
			out = append(out, fmt.Sprintf("%q: %s", k, w.expr(h[k])))
		}
	}
	return out
}

func sortedKeys(h map[string]string) []string {
	keys := make([]string, 0, len(h))
	for k := range h {
		keys = append(keys, k)
	}
	slices.Sort(keys)
	return keys
}

// goRequest writes the lines that build request i.
func (w *world) goRequest(b *strings.Builder, i int) {
	r := w.steps[i]
	st, op, who := r.step, w.e.Doc.Op(r.step.Call), w.e.actors[r.step.Who]
	if st.Again != nil {
		fmt.Fprintf(b, "r%d := r%d // the exact message once more\n", i+1, *st.Again+1)
		return
	}
	gives := ""
	if who.Mailbox != nil {
		gives = who.Mailbox.Gives
	}
	fill, body, headers := map[string]string{}, tree{}, w.goStatic(who.Headers)
	var query []string
	hasBody := false
	for _, in := range op.Inputs {
		hasBody = hasBody || in.In == "body"
		v, ok := st.Args[in.Key()]
		if !ok {
			continue
		}
		if v.Mail != nil {
			fmt.Fprintf(b, "mail%d := request{\"GET\", %s, %s, nil}.send(t)\n", i+1,
				goPath(who.Mailbox.Get, map[string]string{who.Mailbox.Input: goSource(*v.Mail)}), w.goHeaders(w.goStatic(who.Mailbox.Headers)))
		}
		code := goValue(v, i, gives)
		if in.List {
			code = "[]any{" + code + "}"
		}
		switch in.In {
		case "path":
			fill[in.Path] = code
		case "query":
			query = append(query, fmt.Sprintf("%q + fmt.Sprint(%s)", in.Path+"=", code))
		case "header":
			headers = append(headers, fmt.Sprintf("%q: fmt.Sprint(%s)", in.Path, code))
		case "body":
			body.put(in.Path, code)
		}
	}
	for _, k := range sortedKeys(who.Headers) {
		if c := rules.Credential(who.Headers[k]); c != nil && st.Cred != nil {
			headers = append(headers, fmt.Sprintf("%q: %q + %s", k, c.Before, goSource(*st.Cred)))
		}
	}
	bodyCode := "nil"
	if hasBody {
		headers = append(headers, `"Content-Type": "application/json"`)
		bodyCode = fmt.Sprintf("js(%s)", body.code())
	}
	if sg := who.Signs; sg != nil {
		fmt.Fprintf(b, "body%d, stamp%d := []byte(%s), now()\n", i+1, i+1, bodyCode)
		bodyCode = fmt.Sprintf("body%d", i+1)
		headers = append(headers, fmt.Sprintf("%q: stamp%d", sg.TimeHeader, i+1),
			fmt.Sprintf("%q: sign(%s, stamp%d, body%d)", sg.SignatureHeader, w.expr(sg.Secret), i+1, i+1))
	}
	path := goPath(op.Path, fill)
	for n, q := range query {
		path += ` + "` + map[bool]string{true: "?", false: "&"}[n == 0] + `" + ` + q
	}
	fmt.Fprintf(b, "r%d := request{%q, %s, %s, %s}\n", i+1, op.Method, path, w.goHeaders(headers), bodyCode)
}

func (w *world) goTest(q Sequence, v Violation) string {
	var b strings.Builder
	rounds, last := 1, len(w.steps)-1
	if q.Together {
		rounds, last = w.e.Tries, len(w.steps)-2
	}
	name := ""
	for _, p := range strings.Split(v.Rule.ID, "-") {
		name += strings.ToUpper(p[:1]) + p[1:]
	}
	fmt.Fprintf(&b, "// Written by cpa from a sequence that broke this rule:\n// %s\n", oneLine(v.Rule.Text))
	fmt.Fprintf(&b, "//\n//\tCPA_TARGET=http://localhost:9000 go test ./...\npackage consentproof\n\n")
	b.WriteString("import (\n\"bytes\"\n\"crypto/hmac\"\n\"crypto/sha256\"\n\"encoding/hex\"\n\"encoding/json\"\n\"fmt\"\n\"net/http\"\n\"os\"\n\"strconv\"\n\"strings\"\n\"sync\"\n\"testing\"\n\"time\"\n)\n\n")
	fmt.Fprintf(&b, "func Test%s(t *testing.T) {\nif os.Getenv(\"CPA_TARGET\") == \"\" {\nt.Fatal(\"set CPA_TARGET to the address of a test copy of the service\")\n}\n", name)
	fmt.Fprintf(&b, "for round := 1; round <= %d; round++ {\nif broken := attempt(t); broken != \"\" {\nt.Fatalf(\"round %%d: %%s\", round, broken)\n}\nif t.Failed() {\nreturn\n}\n}\n}\n\n", rounds)
	b.WriteString("// attempt runs the sequence once on fresh sessions and says how the rule broke, or nothing.\nfunc attempt(t *testing.T) string {\n")
	for i := range w.steps {
		view := w.view(i, w.steps[i])
		fmt.Fprintf(&b, "// %d. %s: %s\n", i+1, oneLine(view.Who), oneLine(view.Summary))
		w.goRequest(&b, i)
		if q.Together && i >= last {
			continue
		}
		fmt.Fprintf(&b, "a%d := r%d.send(t)\n", i+1, i+1)
		if i < last {
			fmt.Fprintf(&b, "a%d.must(t, %d, %d)\n", i+1, i+1, w.steps[i].ex.Status)
		} else {
			fmt.Fprintf(&b, "_ = a%d\n", i+1)
		}
		b.WriteString("\n")
	}
	if q.Together {
		fmt.Fprintf(&b, "// Both at the same moment.\ntogether(func() { r%d.send(t) }, func() { r%d.send(t) })\n\n", last+1, last+2)
	}
	w.goRule(&b, v)
	b.WriteString("return \"\"\n}\n")
	b.WriteString(testHelpers)
	src, err := format.Source([]byte(b.String()))
	if err != nil {
		return b.String()
	}
	return string(src)
}

func oneLine(s string) string { return strings.Join(strings.Fields(s), " ") }

func (w *world) started(subject int) int {
	return slices.IndexFunc(w.steps, func(r result) bool { return r.subject == subject })
}

func (w *world) goAsk(call string, subject int) string {
	op, j := w.e.Doc.Op(call), w.e.Rules.Judge
	id := goSource(Source{w.started(subject), "body:" + j.Subject})
	fill, query := map[string]string{}, ""
	for _, in := range op.Inputs {
		if in.Name() == j.Subject || (in.In == "path" && in.Required) {
			if in.In == "path" {
				fill[in.Path] = id
			} else if in.In == "query" {
				query = fmt.Sprintf(" + %q + %s", "?"+in.Path+"=", id)
			}
		}
	}
	return fmt.Sprintf("request{%q, %s%s, %s, nil}.send(t)", op.Method, goPath(op.Path, fill), query, w.goHeaders(w.goStatic(w.subjects[subject].owner.Headers)))
}

func (w *world) goRule(b *strings.Builder, v Violation) {
	r, j := v.Rule, w.e.Rules.Judge
	say := fmt.Sprintf("return %q\n", oneLine(v.Text))
	with := func(e *rules.Event) string {
		m := map[string]any{j.TypeF: e.Type}
		for k, x := range e.With {
			m[k] = x
		}
		return goWant(m)
	}
	matches := func(field string) string {
		if field == "" {
			return ""
		}
		return fmt.Sprintf(" && later[%q] == e[%q]", field, field)
	}
	b.WriteString("// The rule, checked against the service's own event list and a fresh read.\n")
	read := func() { fmt.Fprintf(b, "fresh := %s\n", w.goAsk(j.Read, v.Subject)) }
	fmt.Fprintf(b, "log := %s\nif log.status != 200 {\nt.Fatalf(\"the event list answered %%d\", log.status)\n}\nevents := log.list(%q)\n", w.goAsk(j.EventsCall, v.Subject), j.EventsList)
	switch r.Kind {
	case rules.Needs:
		if r.When != nil {
			fmt.Fprintf(b, "for i, e := range events {\nif !holds(e, %s) {\ncontinue\n}\nbefore := false\nfor _, later := range events[:i] {\nbefore = before || (holds(later, %s)%s)\n}\nif !before {\n%s}\n}\n",
				with(r.When), with(r.Needs), matches(r.Needs.Same), say)
			return
		}
		read()
		fmt.Fprintf(b, "allowed := false\nfor i, e := range events {\nif !holds(e, %s) {\ncontinue\n}\nvalid := true\n", with(r.Needs))
		if r.Unless != nil {
			fmt.Fprintf(b, "for _, later := range events[i+1:] {\nif holds(later, %s)%s {\nvalid = false\n}\n}\n", with(r.Unless), matches(r.Unless.Same))
		} else {
			b.WriteString("_ = i\n")
		}
		fmt.Fprintf(b, "allowed = allowed || valid\n}\nif holds(fresh.body, %s) && !allowed {\n%s}\n", goWant(r.WhenRead), say)
	case rules.Once:
		fmt.Fprintf(b, "seen := map[string]bool{}\nfor _, e := range events {\nif !holds(e, %s) {\ncontinue\n}\nid := fmt.Sprint(e[%q])\nif seen[id] {\n%s}\nseen[id] = true\n}\n",
			goWant(map[string]any{j.TypeF: r.Event}), r.Per, say)
	case rules.Final:
		never := r.Never
		extra := ""
		if r.ConfirmedBy != nil {
			never = &rules.Event{Type: r.ConfirmedBy.Type, With: r.ConfirmedBy.With}
			read()
			copyStep := w.copyStep(r)
			fmt.Fprintf(b, "old := a%d // the copy the customer holds\n", copyStep+1)
			extra = fmt.Sprintf(" && later[%q] == old.etag && holds(old.body, %s) && !holds(fresh.body, %s)", r.ConfirmedBy.Same, goWant(r.NeverConfirmed), goWant(r.NeverConfirmed))
		} else {
			extra = matches(r.Never.Same)
		}
		fmt.Fprintf(b, "for i, e := range events {\nif !holds(e, %s) {\ncontinue\n}\nfor _, later := range events[i+1:] {\nif holds(later, %s)%s {\n%s}\n}\n}\n",
			with(r.After), with(never), extra, say)
	case rules.OneCustomer:
		fmt.Fprintf(b, "for _, e := range events {\nif c := e[%q]; c != nil && c != %q {\n%s}\n}\n", r.Field, w.subjects[v.Subject].owner.Customer, say)
	case rules.ServerDecides:
		read()
		fmt.Fprintf(b, "recorded := false\nfor _, e := range events {\nrecorded = recorded || holds(e, %s)\n}\nif holds(fresh.body, %s) && !recorded {\n%s}\n",
			with(r.RecordedBy), goWant(r.Read), say)
	}
}

// copyStep is the step whose answer the service later called still right.
func (w *world) copyStep(r *rules.Rule) int {
	last := w.steps[len(w.steps)-1]
	for i, s := range w.steps {
		if s.ex.Status == 200 && s.ex.ETag != "" && s.ex.ETag == last.ex.ETag && holds(s.answer, r.NeverConfirmed) {
			return i
		}
	}
	return 0
}

// curl writes the same sequence as a shell script. It needs curl, jq and, for signed messages, openssl.
func (w *world) curl(q Sequence, v Violation) string {
	var b strings.Builder
	fmt.Fprintf(&b, "#!/usr/bin/env bash\n# %s\n# Needs curl and jq.\nset -euo pipefail\nT=${CPA_TARGET:-http://localhost:9000}\n", oneLine(v.Rule.Text))
	if q.Together {
		fmt.Fprintf(&b, "# This is a race. Run the script more than once: it broke within %d rounds here.\n", w.e.Tries)
	}
	for i, r := range w.steps {
		view := w.view(i, r)
		fmt.Fprintf(&b, "\n# %d. %s: %s\n", i+1, oneLine(view.Who), oneLine(view.Summary))
		if q.Together && i == len(w.steps)-2 {
			b.WriteString("# This call and the next one go out at the same moment.\n")
		}
		w.curlStep(&b, i, q)
	}
	if q.Together {
		b.WriteString("wait\n")
	}
	s := w.subjects[v.Subject]
	b.WriteString("\n# What the service says afterwards\n")
	for _, call := range []string{w.e.Rules.Judge.Read, w.e.Rules.Judge.EventsCall} {
		x := w.e.ask(call, "@@", s.owner)
		id := fmt.Sprintf("$(jq -r '.%s' <<<\"$A%d\")", w.e.Rules.Judge.Subject, w.started(v.Subject)+1)
		fmt.Fprintf(&b, "curl -s%s \"$T%s\" | jq .\n", w.curlHeaders(x.Headers), strings.NewReplacer("@@", id, "%40%40", id).Replace(x.Path))
	}
	return b.String()
}

func (w *world) curlHeaders(h map[string]string) string {
	out := ""
	for _, k := range sortedKeys(h) {
		out += fmt.Sprintf(" -H \"%s: %s\"", k, shellText(w.e.Secrets.Hide(h[k])))
	}
	return out
}

func shellText(s string) string {
	return strings.NewReplacer(`\`, `\\`, `"`, `\"`, "`", "\\`").Replace(s)
}

func shellSource(s Source) string {
	in, path, _ := strings.Cut(s.Output, ":")
	if in == "header" {
		return fmt.Sprintf("$TAG%d", s.Step+1)
	}
	return fmt.Sprintf("$(jq -r '.%s' <<<\"$A%d\")", path, s.Step+1)
}

func (w *world) curlStep(b *strings.Builder, i int, q Sequence) {
	r := w.steps[i]
	st, op, who := r.step, w.e.Doc.Op(r.step.Call), w.e.actors[r.step.Who]
	n := i + 1
	if st.Again != nil {
		fmt.Fprintf(b, "eval \"$SEND%d\"\n", *st.Again+1)
		return
	}
	value := func(in openapi.Input, v Value) string {
		switch {
		case v.From != nil:
			return shellSource(*v.From)
		case v.Mail != nil:
			path := strings.Replace(who.Mailbox.Get, "{"+who.Mailbox.Input+"}", shellSource(*v.Mail), 1)
			fmt.Fprintf(b, "MAIL%d=$(curl -s%s \"$T%s\" | jq -r '.%s')\n", n, w.curlHeaders(who.Mailbox.Headers), path, who.Mailbox.Gives)
			return fmt.Sprintf("$MAIL%d", n)
		}
		return shellText(fmt.Sprint(v.Lit))
	}
	path, headers, body := op.Path, "", tree{}
	var query []string
	hasBody := false
	for _, in := range op.Inputs {
		hasBody = hasBody || in.In == "body"
		v, ok := st.Args[in.Key()]
		if !ok {
			continue
		}
		x := value(in, v)
		switch in.In {
		case "path":
			path = strings.ReplaceAll(path, "{"+in.Path+"}", x)
		case "query":
			query = append(query, url.QueryEscape(in.Path)+"="+x)
		case "header":
			headers += fmt.Sprintf(" -H \"%s: %s\"", in.Path, x)
		case "body":
			quoted := `\"` + x + `\"`
			if _, isText := v.Lit.(string); v.Lit != nil && !isText {
				quoted = x
			}
			if in.List {
				quoted = "[" + quoted + "]"
			}
			body.put(in.Path, quoted)
		}
	}
	if len(query) > 0 {
		path += "?" + strings.Join(query, "&")
	}
	for _, k := range sortedKeys(who.Headers) {
		h := who.Headers[k]
		if c := rules.Credential(h); c != nil {
			if st.Cred == nil {
				continue
			}
			headers += fmt.Sprintf(" -H \"%s: %s%s%s\"", k, c.Before, shellSource(*st.Cred), c.After)
			continue
		}
		headers += fmt.Sprintf(" -H \"%s: %s\"", k, shellText(w.e.Secrets.Hide(h)))
	}
	if hasBody {
		headers += " -H \"Content-Type: application/json\""
		fmt.Fprintf(b, "BODY%d=\"%s\"\n", n, body.shell())
		headers += fmt.Sprintf(" -d \"$BODY%d\"", n)
	}
	if sg := who.Signs; sg != nil {
		bodyRef := ""
		if hasBody {
			bodyRef = fmt.Sprintf("$BODY%d", n)
		}
		fmt.Fprintf(b, "STAMP%d=$(($(date +%%s) * 1000))\n", n)
		fmt.Fprintf(b, "SIG%d=$(printf '%%s' \"$STAMP%d.%s\" | openssl dgst -sha256 -hmac \"%s\" | sed 's/.* //')\n", n, n, bodyRef, shellText(w.e.Secrets.Hide(sg.Secret)))
		headers += fmt.Sprintf(" -H \"%s: $STAMP%d\" -H \"%s: $SIG%d\"", sg.TimeHeader, n, sg.SignatureHeader, n)
	}
	line := fmt.Sprintf("curl -s -X %s%s \"$T%s\"", op.Method, headers, path)
	switch {
	case q.Together && i >= len(w.steps)-2:
		fmt.Fprintf(b, "%s &\n", line)
	case slices.ContainsFunc(w.steps[i+1:], func(r result) bool { return r.step.Again != nil && *r.step.Again == i }):
		fmt.Fprintf(b, "SEND%d='%s'\neval \"$SEND%d\"\n", n, strings.ReplaceAll(line, "'", `'\''`), n)
	default:
		fmt.Fprintf(b, "OUT%d=$(mktemp)\nA%d=$(%s -D \"$OUT%d\")\nTAG%d=$(tr -d '\\r' <\"$OUT%d\" | sed -n 's/^[Ee][Tt][Aa][Gg]: //p')\nhead -1 \"$OUT%d\"; echo \"$A%d\"\n", n, n, line, n, n, n, n, n)
	}
}

func (t tree) shell() string {
	keys := make([]string, 0, len(t))
	for k := range t {
		keys = append(keys, k)
	}
	slices.Sort(keys)
	var out []string
	for _, k := range keys {
		v, ok := t[k].(string)
		if !ok {
			v = t[k].(tree).shell()
		}
		out = append(out, `\"`+k+`\": `+v)
	}
	return "{" + strings.Join(out, ", ") + "}"
}
