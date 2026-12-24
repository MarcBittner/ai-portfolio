// Package openapi reads the part of an OpenAPI 3 file that the attacker needs, and refuses files made to hurt it.
package openapi

import (
	"errors"
	"fmt"
	"sort"
	"strings"

	"gopkg.in/yaml.v3"
)

const (
	MaxBytes   = 2 << 20
	maxAliases = 100
	maxDepth   = 64
	maxOps     = 500
	maxFields  = 400
)

type Doc struct {
	Title   string   `json:"title"`
	Version string   `json:"version"`
	Ops     []*Op    `json:"ops"`
	Notes   []string `json:"notes,omitempty"`
}

type Op struct {
	ID      string   `json:"id"`
	Method  string   `json:"method"`
	Path    string   `json:"path"`
	Summary string   `json:"summary"`
	Inputs  []Input  `json:"inputs"`
	Outputs []Output `json:"outputs"`
}

type Schema struct {
	Ref      string `json:"ref,omitempty"`
	Type     string `json:"type,omitempty"`
	Format   string `json:"format,omitempty"`
	Enum     []any  `json:"enum,omitempty"`
	Examples []any  `json:"examples,omitempty"`
}

// Input is one value a call takes. Path is dotted for a field inside the body.
type Input struct {
	In       string `json:"in"` // path, query, header, body
	Path     string `json:"path"`
	Required bool   `json:"required"`
	List     bool   `json:"list,omitempty"`
	Schema
}

func (i Input) Key() string { return i.In + ":" + i.Path }

func (i Input) Name() string { return leaf(i.Path) }

// Output is one value a successful answer gives.
type Output struct {
	In   string `json:"in"` // header, body
	Path string `json:"path"`
	Schema
}

func (o Output) Name() string { return leaf(o.Path) }

func leaf(p string) string { return p[strings.LastIndex(p, ".")+1:] }

func (d *Doc) Op(id string) *Op {
	for _, o := range d.Ops {
		if o.ID == id {
			return o
		}
	}
	return nil
}

// Parse checks size and shape before anything is expanded.
func Parse(data []byte) (*Doc, error) {
	root, err := SafeYAML(data)
	if err != nil {
		return nil, err
	}
	r := &reader{root: root, doc: &Doc{}, noted: map[string]bool{}}
	if err := r.pureLoops(); err != nil {
		return nil, err
	}
	if v := str(get(root, "openapi")); !strings.HasPrefix(v, "3.") {
		return nil, errors.New("this is not an OpenAPI 3 file: there is no line like \"openapi: 3.0.3\"")
	}
	info := get(root, "info")
	r.doc.Title, r.doc.Version = str(get(info, "title")), str(get(info, "version"))
	if err := r.paths(); err != nil {
		return nil, err
	}
	if len(r.doc.Ops) == 0 {
		return nil, errors.New("the file describes no calls")
	}
	return r.doc, nil
}

// SafeYAML parses YAML or JSON with limits on size, aliases and depth.
func SafeYAML(data []byte) (*yaml.Node, error) {
	if len(data) > MaxBytes {
		return nil, fmt.Errorf("the file is %.1f MB; the limit is %d MB", float64(len(data))/(1<<20), MaxBytes>>20)
	}
	var doc yaml.Node
	if err := yaml.Unmarshal(data, &doc); err != nil {
		// The line stays first, as in every other message about a file.
		where, what, found := strings.Cut(strings.TrimPrefix(err.Error(), "yaml: "), ": ")
		if !found || !strings.HasPrefix(where, "line ") {
			return nil, fmt.Errorf("this is not valid YAML or JSON: %s", strings.TrimPrefix(err.Error(), "yaml: "))
		}
		return nil, fmt.Errorf("%s: this is not valid YAML or JSON: %s", where, what)
	}
	if len(doc.Content) == 0 {
		return nil, errors.New("the file is empty")
	}
	aliases := 0
	var walk func(n *yaml.Node, depth int) error
	walk = func(n *yaml.Node, depth int) error {
		if depth > maxDepth {
			return fmt.Errorf("line %d: nested more than %d levels deep", n.Line, maxDepth)
		}
		if n.Kind == yaml.AliasNode {
			if aliases++; aliases > maxAliases {
				return fmt.Errorf("the file uses more than %d YAML aliases", maxAliases)
			}
			return nil
		}
		for _, c := range n.Content {
			if err := walk(c, depth+1); err != nil {
				return err
			}
		}
		return nil
	}
	if err := walk(doc.Content[0], 0); err != nil {
		return nil, err
	}
	return doc.Content[0], nil
}

func get(n *yaml.Node, key string) *yaml.Node {
	n = deref(n)
	if n == nil || n.Kind != yaml.MappingNode {
		return nil
	}
	for i := 0; i+1 < len(n.Content); i += 2 {
		if n.Content[i].Value == key {
			return deref(n.Content[i+1])
		}
	}
	return nil
}

func deref(n *yaml.Node) *yaml.Node {
	for hops := 0; n != nil && n.Kind == yaml.AliasNode && hops < 10; hops++ {
		n = n.Alias
	}
	return n
}

func str(n *yaml.Node) string {
	if n == nil || n.Kind != yaml.ScalarNode {
		return ""
	}
	return n.Value
}

func scalar(n *yaml.Node) any {
	var v any
	if n == nil || n.Kind != yaml.ScalarNode {
		return nil
	}
	if n.Tag == "!!timestamp" {
		return n.Value
	}
	if n.Decode(&v) != nil {
		return n.Value
	}
	return v
}

func each(n *yaml.Node, f func(key string, v *yaml.Node) error) error {
	n = deref(n)
	if n == nil || n.Kind != yaml.MappingNode {
		return nil
	}
	for i := 0; i+1 < len(n.Content); i += 2 {
		if err := f(n.Content[i].Value, deref(n.Content[i+1])); err != nil {
			return err
		}
	}
	return nil
}

type reader struct {
	root  *yaml.Node
	doc   *Doc
	noted map[string]bool
}

func (r *reader) note(s string) {
	if !r.noted[s] && len(r.doc.Notes) < 50 {
		r.noted[s] = true
		r.doc.Notes = append(r.doc.Notes, s)
	}
}

func (r *reader) lookup(ref string) (*yaml.Node, error) {
	if !strings.HasPrefix(ref, "#/") {
		return nil, fmt.Errorf("the reference %q points outside the file; only references inside the file are read", ref)
	}
	n := r.root
	for _, part := range strings.Split(ref[2:], "/") {
		part = strings.ReplaceAll(strings.ReplaceAll(part, "~1", "/"), "~0", "~")
		if n = get(n, part); n == nil {
			return nil, fmt.Errorf("the reference %q points to nothing", ref)
		}
	}
	return n, nil
}

// pureLoops finds references that only lead to each other. A schema that contains itself, such as a tree, is fine.
func (r *reader) pureLoops() error {
	return each(get(r.root, "components"), func(kind string, group *yaml.Node) error {
		return each(group, func(name string, n *yaml.Node) error {
			start := "#/components/" + kind + "/" + name
			for hops := 0; ; hops++ {
				ref := str(get(n, "$ref"))
				if ref == "" {
					return nil
				}
				if ref == start || hops > maxDepth {
					return fmt.Errorf("line %d: the reference %q leads back to itself", n.Line, ref)
				}
				next, err := r.lookup(ref)
				if err != nil {
					return err
				}
				n = next
			}
		})
	})
}

// resolve follows references and returns the node with the name of the last component schema.
func (r *reader) resolve(n *yaml.Node) (*yaml.Node, string, error) {
	name := ""
	for hops := 0; ; hops++ {
		ref := str(get(n, "$ref"))
		if ref == "" {
			return n, name, nil
		}
		if hops > maxDepth {
			return nil, "", fmt.Errorf("line %d: the reference %q leads back to itself", n.Line, ref)
		}
		next, err := r.lookup(ref)
		if err != nil {
			return nil, "", fmt.Errorf("line %d: %w", n.Line, err)
		}
		if name == "" {
			name = ref[strings.LastIndex(ref, "/")+1:]
		}
		n = next
	}
}

var methods = []string{"get", "post", "put", "patch", "delete"}

func (r *reader) paths() error {
	seen := map[string]bool{}
	return each(get(r.root, "paths"), func(path string, item *yaml.Node) error {
		item, _, err := r.resolve(item)
		if err != nil {
			return err
		}
		for _, m := range methods {
			n := get(item, m)
			if n == nil {
				continue
			}
			op := &Op{ID: str(get(n, "operationId")), Method: strings.ToUpper(m), Path: path, Summary: str(get(n, "summary"))}
			if op.ID == "" {
				op.ID = op.Method + " " + path
			}
			if op.Summary == "" {
				op.Summary = op.ID
			}
			if seen[op.ID] {
				return fmt.Errorf("line %d: the operationId %q is used twice", n.Line, op.ID)
			}
			seen[op.ID] = true
			if len(r.doc.Ops) >= maxOps {
				return fmt.Errorf("the file describes more than %d calls", maxOps)
			}
			for _, list := range []*yaml.Node{get(item, "parameters"), get(n, "parameters")} {
				if err := r.params(op, list); err != nil {
					return err
				}
			}
			if err := r.body(op, get(n, "requestBody")); err != nil {
				return err
			}
			if err := r.responses(op, get(n, "responses")); err != nil {
				return err
			}
			r.doc.Ops = append(r.doc.Ops, op)
		}
		return nil
	})
}

func (r *reader) params(op *Op, list *yaml.Node) error {
	if list == nil {
		return nil
	}
	for _, p := range list.Content {
		p, _, err := r.resolve(deref(p))
		if err != nil {
			return err
		}
		in := Input{In: str(get(p, "in")), Path: str(get(p, "name")), Required: str(get(p, "required")) == "true"}
		if in.In != "path" && in.In != "query" && in.In != "header" {
			continue
		}
		s, name, err := r.resolve(get(p, "schema"))
		if err != nil {
			return err
		}
		in.Schema = describe(s, name)
		in.addExample(get(p, "example"))
		replaced := false
		for i := range op.Inputs {
			if op.Inputs[i].Key() == in.Key() {
				op.Inputs[i], replaced = in, true
			}
		}
		if !replaced {
			op.Inputs = append(op.Inputs, in)
		}
	}
	return nil
}

func (s *Schema) addExample(n *yaml.Node) {
	if v := scalar(n); v != nil {
		s.Examples = append(s.Examples, v)
	}
}

func describe(n *yaml.Node, name string) Schema {
	s := Schema{Ref: name, Type: str(get(n, "type")), Format: str(get(n, "format"))}
	if e := get(n, "enum"); e != nil {
		for _, v := range e.Content {
			s.Enum = append(s.Enum, scalar(deref(v)))
		}
	}
	if c := get(n, "const"); c != nil {
		s.Enum = []any{scalar(c)}
	}
	s.addExample(get(n, "example"))
	if e := get(n, "examples"); e != nil && e.Kind == yaml.SequenceNode {
		for _, v := range e.Content {
			s.addExample(deref(v))
		}
	}
	if d := get(n, "default"); d != nil && len(s.Examples) == 0 {
		s.addExample(d)
	}
	return s
}

func (r *reader) jsonSchema(holder *yaml.Node) *yaml.Node {
	var found *yaml.Node
	_ = each(get(holder, "content"), func(kind string, v *yaml.Node) error {
		if found == nil && strings.Contains(kind, "json") {
			found = get(v, "schema")
		}
		return nil
	})
	return found
}

func (r *reader) body(op *Op, n *yaml.Node) error {
	n, _, err := r.resolve(n)
	if err != nil || n == nil {
		return err
	}
	return r.flatten(r.jsonSchema(n), "", true, nil, func(path string, required, list bool, s Schema) error {
		if len(op.Inputs) >= maxFields {
			return fmt.Errorf("%s takes more than %d fields", op.ID, maxFields)
		}
		op.Inputs = append(op.Inputs, Input{In: "body", Path: path, Required: required, List: list, Schema: s})
		return nil
	})
}

func (r *reader) responses(op *Op, n *yaml.Node) error {
	codes := []string{}
	_ = each(n, func(code string, _ *yaml.Node) error {
		if strings.HasPrefix(code, "2") || code == "default" {
			codes = append(codes, code)
		}
		return nil
	})
	sort.Strings(codes)
	have := map[string]bool{}
	for _, code := range codes {
		resp, _, err := r.resolve(get(n, code))
		if err != nil {
			return err
		}
		add := func(o Output) {
			if k := o.In + ":" + o.Path; !have[k] && len(op.Outputs) < maxFields {
				have[k] = true
				op.Outputs = append(op.Outputs, o)
			}
		}
		if err := each(get(resp, "headers"), func(name string, h *yaml.Node) error {
			h, _, err := r.resolve(h)
			if err != nil {
				return err
			}
			s, ref, err := r.resolve(get(h, "schema"))
			if err != nil {
				return err
			}
			add(Output{In: "header", Path: name, Schema: describe(s, ref)})
			return nil
		}); err != nil {
			return err
		}
		if err := r.flatten(r.jsonSchema(resp), "", true, nil, func(path string, _, _ bool, s Schema) error {
			add(Output{In: "body", Path: path, Schema: s})
			return nil
		}); err != nil {
			return err
		}
	}
	return nil
}

type leafFunc func(path string, required, list bool, s Schema) error

func join(a, b string) string {
	if a == "" {
		return b
	}
	return a + "." + b
}

// flatten calls f for every plain value in a schema. Inside a list it looks at the first item.
func (r *reader) flatten(n *yaml.Node, path string, required bool, open []*yaml.Node, f leafFunc) error {
	if n == nil {
		return nil
	}
	n, name, err := r.resolve(n)
	if err != nil {
		return err
	}
	for _, o := range open {
		if o == n {
			r.note(fmt.Sprintf("The schema %s contains itself. It was read one level deep.", name))
			return nil
		}
	}
	if len(open) > 12 {
		r.note("Fields nested more than 12 levels deep were left out.")
		return nil
	}
	open = append(open[:len(open):len(open)], n)
	if all := get(n, "allOf"); all != nil {
		for _, part := range all.Content {
			if err := r.flatten(deref(part), path, required, open, f); err != nil {
				return err
			}
		}
	}
	for _, key := range []string{"oneOf", "anyOf"} {
		if alt := get(n, key); alt != nil && len(alt.Content) > 0 {
			r.note("Where a schema offers alternatives (oneOf, anyOf), only the first was read.")
			return r.flatten(deref(alt.Content[0]), path, required, open, f)
		}
	}
	if props := get(n, "properties"); props != nil {
		must := map[string]bool{}
		if req := get(n, "required"); req != nil {
			for _, v := range req.Content {
				must[v.Value] = true
			}
		}
		return each(props, func(key string, v *yaml.Node) error {
			return r.flatten(v, join(path, key), required && must[key], open, f)
		})
	}
	if items := get(n, "items"); items != nil {
		inner, ref, err := r.resolve(items)
		if err != nil {
			return err
		}
		if get(inner, "properties") == nil && get(inner, "allOf") == nil && path != "" {
			return f(path, required, true, describe(inner, ref))
		}
		return r.flatten(items, join(path, "0"), false, open, f)
	}
	s := describe(n, name)
	if path == "" || s.Type == "object" || get(n, "allOf") != nil {
		return nil
	}
	return f(path, required, false, s)
}
