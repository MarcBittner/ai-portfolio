package test

import (
	"encoding/json"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
)

const checkedAt = "2026-03-02T12:00:00Z"

// harness runs the WebAssembly build as the page does, with every way out of the tab replaced by a trap.
const harness = `
const fs = require("fs");
const [wasmExec, wasm, fleet, now, ...plans] = process.argv.slice(2);
globalThis.window = undefined;
require(wasmExec);
for (const way of ["fetch", "WebSocket", "XMLHttpRequest", "EventSource"])
  globalThis[way] = function () { console.error("the check tried " + way); process.exit(9); };
(async () => {
  const go = new Go();
  const { instance } = await WebAssembly.instantiate(fs.readFileSync(wasm), go.importObject);
  go.run(instance);
  const out = {};
  for (const p of plans) out[p] = globalThis.keygateCheck(fs.readFileSync(p, "utf8"), fs.readFileSync(fleet, "utf8"), now);
  process.stdout.write(JSON.stringify(out), () => process.exit(0));
})();
`

func TestPageAndCommandGiveTheSameAnswer(t *testing.T) {
	node, err := exec.LookPath("node")
	if err != nil {
		t.Skip("node is not here")
	}
	dir := t.TempDir()
	goBuild(t, root(), filepath.Join(dir, "k.wasm"), []string{"GOOS=js", "GOARCH=wasm", "CGO_ENABLED=0"}, "./cmd/keygate-wasm")
	goroot, err := exec.Command("go", "env", "GOROOT").Output()
	if err != nil {
		t.Fatal(err)
	}
	js := filepath.Join(dir, "harness.cjs")
	os.WriteFile(js, []byte(harness), 0o600)
	keygate := filepath.Join(programs(t), "keygate")
	fleet := filepath.Join(root(), "plans", "fleet.csv")
	plans, _ := filepath.Glob(filepath.Join(root(), "plans", "*.plan.json"))
	if len(plans) != 6 {
		t.Fatalf("%d sample plans", len(plans))
	}
	args := append([]string{js, filepath.Join(strings.TrimSpace(string(goroot)), "lib/wasm/wasm_exec.js"), filepath.Join(dir, "k.wasm"), fleet, checkedAt}, plans...)
	raw, err := exec.Command(node, args...).Output()
	if err != nil {
		t.Fatalf("%v %s", err, raw)
	}
	var page map[string]struct{ Report, Error string }
	if err := json.Unmarshal(raw, &page); err != nil {
		t.Fatal(err)
	}
	exits := map[string]int{"rename-ingest-users": 2, "rename-create-before-destroy": 2, "safe-step-2-remove": 2,
		"tag-ingest-users": 0, "rotate-report-password": 0, "safe-step-1-add": 0}
	for _, p := range plans {
		name := strings.TrimSuffix(filepath.Base(p), ".plan.json")
		out, code := run(t, keygate, "-json", "-now", checkedAt, p, fleet)
		if page[p].Error != "" || page[p].Report != out {
			t.Errorf("%s: the page and the command differ (%s)", name, page[p].Error)
		}
		if want, ok := exits[name]; !ok || code != want {
			t.Errorf("%s: exit code %d, want %d", name, code, want)
		}
	}
	if _, code := run(t, keygate, "no-such-file", fleet); code != 1 {
		t.Errorf("a missing file gave exit code %d, want 1", code)
	}
}
