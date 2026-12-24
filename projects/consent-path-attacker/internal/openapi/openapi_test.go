package openapi

import (
	"fmt"
	"strings"
	"testing"
	"time"
)

const head = "openapi: 3.0.3\ninfo: {title: T, version: '1'}\n"

func TestHostileFilesAreRefusedFast(t *testing.T) {
	aliases := head + "x-a: &a [1, 2]\nx-list:\n" + strings.Repeat("  - *a\n", 5000)
	bomb := "a: &a [x,x,x,x,x,x,x,x,x]\n"
	for i := 'b'; i <= 'k'; i++ {
		bomb += fmt.Sprintf("%c: &%c [%s]\n", i, i, strings.TrimSuffix(strings.Repeat(fmt.Sprintf("*%c,", i-1), 11), ","))
	}
	for name, c := range map[string]struct{ text, want string }{
		"5 MB":        {head + "paths: {}\nx: \"" + strings.Repeat("a", 5<<20) + "\"\n", "5.0 MB"},
		"ref loop":    {head + "paths: {}\ncomponents:\n  schemas:\n    A: {$ref: '#/components/schemas/B'}\n    B: {$ref: '#/components/schemas/A'}\n", "leads back to itself"},
		"aliases":     {aliases, "aliases"},
		"alias bomb":  {head + bomb, "aliases"},
		"deep":        {head + "x: " + strings.Repeat("[", 2000) + strings.Repeat("]", 2000), "deep"},
		"outside ref": {head + "paths:\n  /a:\n    get:\n      parameters:\n        - $ref: 'http://example.test/p.yaml'\n", "outside the file"},
		"not openapi": {"a: 1\n", "not an OpenAPI 3 file"},
		"empty":       {"", "empty"},
		"not yaml":    {"a: [", "not valid YAML"},
	} {
		start := time.Now()
		_, err := Parse([]byte(c.text))
		if err == nil || !strings.Contains(err.Error(), c.want) {
			t.Errorf("%s: %v", name, err)
		}
		if took := time.Since(start); took > 2*time.Second {
			t.Errorf("%s took %s", name, took)
		}
	}
}

func TestASchemaThatContainsItselfIsReadOnce(t *testing.T) {
	d, err := Parse([]byte(head + `
paths:
  /c:
    post:
      operationId: comment
      requestBody:
        content:
          application/json:
            schema: {$ref: '#/components/schemas/Comment'}
      responses: {"200": {description: ok}}
components:
  schemas:
    Comment:
      type: object
      properties:
        text: {type: string}
        answer: {$ref: '#/components/schemas/Comment'}
`))
	if err != nil {
		t.Fatal(err)
	}
	if n := len(d.Ops[0].Inputs); n != 1 || len(d.Notes) != 1 {
		t.Errorf("%d inputs, notes %v", n, d.Notes)
	}
}

func TestMarkdownStarsAreNotAliases(t *testing.T) {
	text := head + "paths:\n  /a:\n    get:\n      operationId: a\n      description: \"" + strings.Repeat("a *bold* word, ", 500) + "\"\n      responses: {}\n"
	if _, err := Parse([]byte(text)); err != nil {
		t.Error(err)
	}
}
