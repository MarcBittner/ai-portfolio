package rules

import (
	"fmt"
	"regexp"
	"slices"
	"strings"

	"gopkg.in/yaml.v3"

	"consentpath/internal/openapi"
)

// table reads one YAML mapping and refuses keys it does not know, always with the line number.
type table struct {
	node *yaml.Node
	keys map[string]*yaml.Node
}

func at(n *yaml.Node, format string, args ...any) error {
	return fmt.Errorf("line %d: "+format, append([]any{n.Line}, args...)...)
}

func readTable(n *yaml.Node, what string, known ...string) (table, error) {
	t := table{n, map[string]*yaml.Node{}}
	if n.Kind == yaml.AliasNode {
		n = n.Alias
	}
	if n.Kind != yaml.MappingNode {
		return t, at(n, "%s must be a list of \"key: value\" pairs", what)
	}
	for i := 0; i+1 < len(n.Content); i += 2 {
		k, v := n.Content[i], n.Content[i+1]
		if v.Kind == yaml.AliasNode {
			v = v.Alias
		}
		if known != nil && !slices.Contains(known, k.Value) {
			return t, at(k, "%s has no field %q; it has %s", what, k.Value, strings.Join(known, ", "))
		}
		if t.keys[k.Value] != nil {
			return t, at(k, "%q is written twice", k.Value)
		}
		t.keys[k.Value] = v
	}
	return t, nil
}

func (t table) text(key string, required bool) (string, error) {
	n := t.keys[key]
	if n == nil || n.Value == "" && n.Kind == yaml.ScalarNode {
		if required {
			return "", at(t.node, "%q is missing", key)
		}
		return "", nil
	}
	if n.Kind != yaml.ScalarNode {
		return "", at(n, "%q must be plain text", key)
	}
	return n.Value, nil
}

func (t table) list(key string) ([]*yaml.Node, error) {
	n := t.keys[key]
	if n == nil {
		return nil, nil
	}
	if n.Kind != yaml.SequenceNode {
		return nil, at(n, "%q must be a list", key)
	}
	return n.Content, nil
}

func (t table) values(key string) (map[string]any, error) {
	n := t.keys[key]
	if n == nil {
		return nil, nil
	}
	inner, err := readTable(n, key)
	if err != nil {
		return nil, err
	}
	out := map[string]any{}
	for k, v := range inner.keys {
		if v.Kind != yaml.ScalarNode {
			return nil, at(v, "%q must be one plain value", k)
		}
		var x any
		if err := v.Decode(&x); err != nil {
			return nil, at(v, "%q cannot be read", k)
		}
		out[k] = x
	}
	return out, nil
}

func (t table) texts(key string) (map[string]string, error) {
	out := map[string]string{}
	if t.keys[key] == nil {
		return out, nil
	}
	inner, err := readTable(t.keys[key], key)
	if err != nil {
		return nil, err
	}
	for k := range inner.keys {
		if out[k], err = inner.text(k, true); err != nil {
			return nil, err
		}
	}
	return out, nil
}

func (t table) version() error {
	n := t.keys["version"]
	if n == nil {
		return at(t.node, "\"version: 1\" is missing")
	}
	if n.Value != "1" {
		return at(n, "version %s is not known; this tool reads version 1", n.Value)
	}
	return nil
}

var parseLine = regexp.MustCompile(`^yaml: (line \d+): `)

func top(data []byte, what string, known ...string) (table, error) {
	root, err := openapi.SafeYAML(data)
	if err != nil {
		return table{}, fmt.Errorf("%s", parseLine.ReplaceAllString(err.Error(), "$1: "))
	}
	t, err := readTable(root, what, known...)
	if err != nil {
		return t, err
	}
	return t, t.version()
}

func knownCall(d *openapi.Doc, n *yaml.Node, id string) error {
	if d.Op(id) == nil {
		return at(n, "the OpenAPI file has no call %q", id)
	}
	return nil
}
