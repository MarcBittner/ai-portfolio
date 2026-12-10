package detect

import "testing"

func ev(at int, source, asset, action string, kv ...string) Event {
	f := map[string]string{}
	for i := 0; i+1 < len(kv); i += 2 {
		f[kv[i]] = kv[i+1]
	}
	return Event{ID: "t", At: at, Source: source, Asset: asset, Action: action, Fields: f}
}

func beacons(gaps ...int) []Event {
	at, out := 0, []Event{ev(0, "network", "lt-1", "connect", "dest", "203.0.113.9")}
	for _, g := range gaps {
		at += g
		out = append(out, ev(at, "network", "lt-1", "connect", "dest", "203.0.113.9"))
	}
	return out
}

func TestRules(t *testing.T) {
	shell := ev(0, "container", "pod/web", "process_start", "parent", "node", "process", "sh")
	metadata := func(at int) Event { return ev(at, "container", "pod/web", "connect", "dest", "169.254.169.254") }
	role := func(ip string) Event {
		return ev(0, "cloud", "pod/web", "ListBuckets", "principalType", "workload_role", "principal", "web", "sourceIP", ip)
	}
	read := func(path, signed string) Event {
		return ev(0, "endpoint", "lt-1", "file_read", "target", "lsass.exe", "path", path, "signed", signed)
	}
	backup := Tuning{TrustedReaders: []string{`C:\Program Files\Backup\agent.exe`}}

	cases := []struct {
		name   string
		rule   Rule
		events []Event
		tuning Tuning
		want   int
	}{
		{"shell then metadata fires", shellThenMetadata, []Event{shell, metadata(40)}, Tuning{}, 1},
		{"metadata without a shell is normal", shellThenMetadata, []Event{metadata(40)}, Tuning{}, 0},
		{"an hour later is unrelated", shellThenMetadata, []Event{shell, metadata(3600)}, Tuning{}, 0},
		{"role used from outside fires", roleCredentialOffsite, []Event{role("203.0.113.9")}, Tuning{}, 1},
		{"role used inside is normal", roleCredentialOffsite, []Event{role("10.4.1.7")}, Tuning{}, 0},
		{"dump tool fires", credentialDump, []Event{read(`C:\Users\Public\up.exe`, "false")}, backup, 1},
		{"signed backup agent is trusted", credentialDump, []Event{read(`C:\Program Files\Backup\agent.exe`, "true")}, backup, 0},
		{"unsigned file at the trusted path fires", credentialDump, []Event{read(`C:\Program Files\Backup\agent.exe`, "false")}, backup, 1},
		{"regular beacon fires", regularBeacon, beacons(60, 61, 59, 60, 60), Tuning{}, 1},
		{"irregular browsing is normal", regularBeacon, beacons(5, 90, 12, 300, 44), Tuning{}, 0},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			if got := len(c.rule.Run(c.events, c.tuning)); got != c.want {
				t.Errorf("%s: %d matches, want %d", c.rule.ID, got, c.want)
			}
		})
	}
}

func TestOnlyRuleFilesCanBeRead(t *testing.T) {
	if _, ok := Source("detect.go"); ok {
		t.Error("served a file that is not a rule")
	}
	for _, r := range Rules() {
		if _, ok := Source(r.File); !ok {
			t.Errorf("no source for %s", r.ID)
		}
	}
}
