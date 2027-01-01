package main

import (
	"bytes"
	"strings"
	"testing"
)

func TestCheckCommand(t *testing.T) {
	const example = "internal/site/web/examples/primary.json"
	for _, c := range []struct {
		args  []string
		stdin string
		code  int
		out   string
	}{
		{[]string{example}, "", 1, "1. replica_b holds 905000000"},
		{[]string{"--freeze", example}, "", 1, "1. old_change_feed holds 1929990000"},
		{nil, `{"v":1,"top_xid":"100","sees_all":true}`, 0, "Nothing holds cleanup back."},
		{nil, `{"v":1,"top_xid":"100","sees_all":false}`, 2, "Warning: "},
		{nil, `{"v":1,"top_xid":"100","sees_all":true,"sessions":[{"pid":1,"app":"web","state":"active","xmin_age":2,"open_seconds":1}]}`, 0, "Only transactions younger than 60 s"},
		{nil, "psql: error", 2, "not JSON"},
		{[]string{"no-such-file"}, "", 2, "no such file"},
	} {
		var out bytes.Buffer
		if code := check(c.args, strings.NewReader(c.stdin), &out, &out); code != c.code || !strings.Contains(out.String(), c.out) {
			t.Errorf("%v %q: exit %d, %s", c.args, c.stdin, code, out.String())
		}
	}
}
