// Package code reads and edits the network's Terraform files.
package code

import (
	"bytes"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"strings"

	"github.com/hashicorp/hcl/v2"
	"github.com/hashicorp/hcl/v2/hclparse"
	"github.com/hashicorp/hcl/v2/hclsyntax"
	"github.com/hashicorp/hcl/v2/hclwrite"
	"github.com/zclconf/go-cty/cty"

	"cutoffcheck/internal/netmodel"
)

// Resource is one netlab resource block in the files.
type Resource struct {
	Kind    string
	Label   string
	File    string
	Device  string
	Name    string
	Values  map[string]cty.Value
	Address string
}

// Load returns the resources of every .tf file in dir, in file order.
func Load(dir string) ([]Resource, error) {
	files, err := filepath.Glob(filepath.Join(dir, "*.tf"))
	if err != nil {
		return nil, err
	}
	sort.Strings(files)
	parser := hclparse.NewParser()
	var out []Resource
	for _, path := range files {
		f, diags := parser.ParseHCLFile(path)
		if diags.HasErrors() {
			return nil, diags
		}
		for _, b := range f.Body.(*hclsyntax.Body).Blocks {
			if b.Type != "resource" || len(b.Labels) != 2 {
				continue
			}
			r := Resource{
				Kind:    strings.TrimPrefix(b.Labels[0], "netlab_"),
				Label:   b.Labels[1],
				File:    filepath.Base(path),
				Values:  map[string]cty.Value{},
				Address: b.Labels[0] + "." + b.Labels[1],
			}
			for name, a := range b.Body.Attributes {
				v, diags := a.Expr.Value((*hcl.EvalContext)(nil))
				if diags.HasErrors() {
					return nil, diags
				}
				r.Values[name] = v
			}
			r.Device = r.Text("device")
			r.Name = r.Text("name")
			out = append(out, r)
		}
	}
	return out, nil
}

// Text is an attribute as plain text.
func (r Resource) Text(name string) string {
	v, ok := r.Values[name]
	if !ok {
		return ""
	}
	switch v.Type() {
	case cty.String:
		return v.AsString()
	case cty.Number:
		return v.AsBigFloat().Text('f', -1)
	case cty.Bool:
		return fmt.Sprint(v.True())
	}
	return ""
}

// Config turns the resources into the model the check works on.
func Config(resources []Resource) (netmodel.Config, error) {
	var c netmodel.Config
	for _, r := range resources {
		m := map[string]any{}
		for name, v := range r.Values {
			switch v.Type() {
			case cty.String:
				m[name] = v.AsString()
			case cty.Number:
				n, _ := v.AsBigFloat().Int64()
				m[name] = n
			case cty.Bool:
				m[name] = v.True()
			}
		}
		body, err := json.Marshal(m)
		if err != nil {
			return c, err
		}
		if err := c.Add(r.Kind, body); err != nil {
			return c, err
		}
	}
	return c, nil
}

// Line is one line of a change to a file.
type Line struct {
	File string `json:"file"`
	Line int    `json:"line"`
	Op   string `json:"op"`
	Text string `json:"text"`
}

// Edit sets one attribute of one resource, or removes the resource when attribute is empty.
func Edit(dir string, r Resource, attribute, value string) ([]Line, error) {
	path := filepath.Join(dir, r.File)
	old, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	f, diags := hclwrite.ParseConfig(old, r.File, hcl.InitialPos)
	if diags.HasErrors() {
		return nil, diags
	}
	block := f.Body().FirstMatchingBlock("resource", []string{"netlab_" + r.Kind, r.Label})
	if block == nil {
		return nil, fmt.Errorf("no resource %s", r.Address)
	}
	if attribute == "" {
		f.Body().RemoveBlock(block)
	} else {
		current, ok := r.Values[attribute]
		if !ok {
			return nil, fmt.Errorf("%s has no %s", r.Address, attribute)
		}
		next := cty.StringVal(value)
		if current.Type() == cty.Number {
			n, err := cty.ParseNumberVal(value)
			if err != nil {
				return nil, err
			}
			next = n
		}
		block.Body().SetAttributeValue(attribute, next)
	}
	updated := f.Bytes()
	if err := os.WriteFile(path, updated, 0o644); err != nil {
		return nil, err
	}
	return diff(r.File, old, updated), nil
}

// diff is enough for one edit: the lines between the common head and tail.
func diff(file string, old, updated []byte) []Line {
	a := strings.Split(string(bytes.TrimRight(old, "\n")), "\n")
	b := strings.Split(string(bytes.TrimRight(updated, "\n")), "\n")
	head := 0
	for head < len(a) && head < len(b) && a[head] == b[head] {
		head++
	}
	tail := 0
	for tail < len(a)-head && tail < len(b)-head && a[len(a)-1-tail] == b[len(b)-1-tail] {
		tail++
	}
	var out []Line
	for i := head; i < len(a)-tail; i++ {
		out = append(out, Line{file, i + 1, "-", a[i]})
	}
	for i := head; i < len(b)-tail; i++ {
		out = append(out, Line{file, i + 1, "+", b[i]})
	}
	return out
}
