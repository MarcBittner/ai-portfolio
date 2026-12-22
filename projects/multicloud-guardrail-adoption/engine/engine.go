// Package engine turns Terraform and Kubernetes text into JSON and evaluates the Rego standard over it.
package engine

import (
	"bytes"
	"context"
	"crypto/ed25519"
	"crypto/rand"
	"crypto/sha256"
	_ "embed"
	"encoding/hex"
	"errors"
	"fmt"
	"io"
	"math/big"
	"sort"
	"strings"

	"github.com/hashicorp/hcl/v2"
	"github.com/hashicorp/hcl/v2/hclsyntax"
	"github.com/open-policy-agent/opa/rego"
	"github.com/zclconf/go-cty/cty"
	"gopkg.in/yaml.v3"
)

//go:embed policy/standard.rego
var Policy string

func PolicyHash() string {
	h := sha256.Sum256([]byte(Policy))
	return hex.EncodeToString(h[:6])
}

type Violation struct {
	Control  string `json:"control"`
	Resource string `json:"resource"`
	Message  string `json:"message"`
}

type Resource struct {
	Type  string         `json:"type"`
	Name  string         `json:"name"`
	Attrs map[string]any `json:"attrs"`
}

type Input struct {
	TF  []Resource       `json:"tf"`
	K8s []map[string]any `json:"k8s"`
}

type Engine struct {
	query rego.PreparedEvalQuery
	pub   ed25519.PublicKey
	sigs  map[string][]byte
}

// New prepares the policy and signs the images the stand-in build pipeline released.
func New(released []string) (*Engine, error) {
	q, err := rego.New(rego.Query("data.standard.violation"), rego.Module("standard.rego", Policy)).PrepareForEval(context.Background())
	if err != nil {
		return nil, err
	}
	pub, priv, err := ed25519.GenerateKey(rand.Reader)
	if err != nil {
		return nil, err
	}
	e := &Engine{query: q, pub: pub, sigs: map[string][]byte{}}
	for _, img := range released {
		e.sigs[img] = ed25519.Sign(priv, []byte(img))
	}
	return e, nil
}

func (e *Engine) Signed(image string) bool {
	return strings.Contains(image, "@sha256:") && e.sigs[image] != nil && ed25519.Verify(e.pub, []byte(image), e.sigs[image])
}

func (e *Engine) Evaluate(ctx context.Context, in Input) ([]Violation, error) {
	signed := map[string]bool{}
	for _, o := range in.K8s {
		for _, img := range images(o) {
			if e.Signed(img) {
				signed[img] = true
			}
		}
	}
	rs, err := e.query.Eval(ctx, rego.EvalInput(map[string]any{"tf": in.TF, "k8s": in.K8s, "signed": signed}))
	if err != nil {
		return nil, err
	}
	out := []Violation{}
	if len(rs) == 0 {
		return out, nil
	}
	items, _ := rs[0].Expressions[0].Value.([]any)
	for _, it := range items {
		m, _ := it.(map[string]any)
		out = append(out, Violation{fmt.Sprint(m["control"]), fmt.Sprint(m["resource"]), fmt.Sprint(m["message"])})
	}
	sort.Slice(out, func(i, j int) bool {
		return out[i].Control+out[i].Resource+out[i].Message < out[j].Control+out[j].Resource+out[j].Message
	})
	return out, nil
}

func images(o map[string]any) []string {
	spec, _ := o["spec"].(map[string]any)
	tpl, _ := spec["template"].(map[string]any)
	ps, _ := tpl["spec"].(map[string]any)
	cs, _ := ps["containers"].([]any)
	var out []string
	for _, c := range cs {
		m, _ := c.(map[string]any)
		if s, ok := m["image"].(string); ok {
			out = append(out, s)
		}
	}
	return out
}

func ParseTerraform(name string, src []byte) ([]Resource, error) {
	f, diags := hclsyntax.ParseConfig(src, name, hcl.InitialPos)
	if diags.HasErrors() {
		return nil, errors.New(diags.Error())
	}
	var out []Resource
	for _, b := range f.Body.(*hclsyntax.Body).Blocks {
		if b.Type == "resource" && len(b.Labels) == 2 {
			out = append(out, Resource{b.Labels[0], b.Labels[1], body(b.Body, src)})
		}
	}
	return out, nil
}

func body(b *hclsyntax.Body, src []byte) map[string]any {
	m := map[string]any{}
	for name, a := range b.Attributes {
		v, diags := a.Expr.Value(nil)
		if diags.HasErrors() {
			// A reference to another resource: keep its source text.
			m[name] = string(a.Expr.Range().SliceBytes(src))
			continue
		}
		m[name] = plain(v)
	}
	for _, blk := range b.Blocks {
		list, _ := m[blk.Type].([]any)
		m[blk.Type] = append(list, body(blk.Body, src))
	}
	return m
}

func plain(v cty.Value) any {
	switch t := v.Type(); {
	case v.IsNull():
		return nil
	case t == cty.String:
		return v.AsString()
	case t == cty.Bool:
		return v.True()
	case t == cty.Number:
		f := v.AsBigFloat()
		if i, acc := f.Int64(); acc == big.Exact {
			return i
		}
		x, _ := f.Float64()
		return x
	case t.IsObjectType() || t.IsMapType():
		m := map[string]any{}
		for k, x := range v.AsValueMap() {
			m[k] = plain(x)
		}
		return m
	default:
		out := []any{}
		for _, x := range v.AsValueSlice() {
			out = append(out, plain(x))
		}
		return out
	}
}

func ParseKubernetes(src []byte) ([]map[string]any, error) {
	dec := yaml.NewDecoder(bytes.NewReader(src))
	var out []map[string]any
	for {
		var o map[string]any
		err := dec.Decode(&o)
		if errors.Is(err, io.EOF) {
			return out, nil
		}
		if err != nil {
			return nil, err
		}
		if o == nil {
			continue
		}
		if _, ok := o["kind"].(string); !ok {
			return nil, errors.New("every Kubernetes document needs a kind")
		}
		meta, ok := o["metadata"].(map[string]any)
		if !ok {
			meta = map[string]any{}
			o["metadata"] = meta
		}
		if _, ok := meta["namespace"]; !ok {
			meta["namespace"] = "default"
		}
		out = append(out, o)
	}
}
