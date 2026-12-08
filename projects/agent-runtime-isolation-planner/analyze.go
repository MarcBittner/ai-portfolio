package main

import (
	"regexp"
	"sort"
	"strings"
)

// Tiers are ordered: a higher number is stronger isolation (or refusal).
const (
	TierGVisor      = 1
	TierFirecracker = 2
	TierReject      = 3
)

var tierName = map[int]string{TierGVisor: "gvisor", TierFirecracker: "firecracker", TierReject: "reject"}

type Flag struct {
	ID       string `json:"id"`
	Tier     int    `json:"tier"`
	TierName string `json:"tier_name"`
	Why      string `json:"why"`
	Evidence string `json:"evidence"`
	Line     int    `json:"line"`
	File     string `json:"file"`
}

type rule struct {
	id   string
	tier int
	why  string
	re   *regexp.Regexp
}

// Rules run on the Dockerfile and the agent source. Customer code is never
// run on plain runc, so the floor is gVisor even with no match.
var rules = []rule{
	{"docker-socket", TierReject, "mounts the container runtime socket: whoever holds it owns the host", regexp.MustCompile(`(?i)docker\.sock|containerd\.sock|/run/podman`)},
	{"privileged", TierReject, "asks for a privileged container or host namespaces", regexp.MustCompile(`(?i)--privileged|privileged:\s*true|--net(work)?[= ]host|--pid[= ]host|network_mode:\s*host`)},
	{"cloud-metadata", TierReject, "reads the cloud metadata endpoint, which hands out node credentials", regexp.MustCompile(`169\.254\.169\.254|metadata\.google\.internal|fd00:ec2::254`)},
	{"host-mount", TierReject, "bind-mounts a host path such as /etc, /proc or /root", regexp.MustCompile(`(?i)-v\s+/(etc|root|proc|sys|var/lib)\b|hostPath`)},
	{"kernel-modules", TierFirecracker, "loads or lists kernel modules, which needs its own kernel", regexp.MustCompile(`\b(insmod|modprobe|lsmod)\b`)},
	{"ptrace-debug", TierFirecracker, "uses ptrace-style debugging of other processes", regexp.MustCompile(`\b(ptrace|strace|gdb|ltrace)\b`)},
	{"raw-sockets", TierFirecracker, "opens raw or packet sockets, which a user-space kernel cannot give safely", regexp.MustCompile(`SOCK_RAW|AF_PACKET|socket\.SOCK_RAW|\bscapy\b|\btcpdump\b|\bnmap\b`)},
	{"mount-or-netadmin", TierFirecracker, "needs mount, iptables or CAP_SYS_ADMIN inside the sandbox", regexp.MustCompile(`CAP_SYS_ADMIN|CAP_NET_ADMIN|--cap-add|\biptables\b|\bmount\s+-t\b|unshare\s+-`)},
	{"runs-generated-code", TierFirecracker, "executes code the model generates at run time", regexp.MustCompile(`\bexec\(|\beval\(|exec\.Command\(\s*"(sh|bash)"|child_process\.exec|os\.system\(|shell\s*=\s*True|code_interpreter|run_generated`)},
	{"pipe-to-shell", TierFirecracker, "downloads a script and pipes it to a shell at build time", regexp.MustCompile(`(curl|wget)[^\n|]*\|\s*(sudo\s+)?(ba)?sh`)},
	{"headless-browser", TierFirecracker, "runs a headless browser, whose own sandbox needs user namespaces", regexp.MustCompile(`(?i)playwright|puppeteer|chromium|--no-sandbox`)},
	{"spawns-processes", TierGVisor, "starts child processes", regexp.MustCompile(`subprocess\.|exec\.Command\(|child_process|os/exec`)},
	{"dynamic-egress", TierGVisor, "fetches URLs chosen at run time, so egress cannot be pinned to a list", regexp.MustCompile(`requests\.(get|post)\(\s*(url|[a-z_]+\[)|fetch\(\s*(url|req)|http\.Get\(\s*(url|u)\b`)},
	{"gpu", TierGVisor, "needs a GPU, which gVisor serves through nvproxy on a dedicated pool", regexp.MustCompile(`(?i)nvidia/cuda|\bcuda\b|torch\.cuda|--gpus`)},
}

var urlRe = regexp.MustCompile(`https?://([a-zA-Z0-9.-]+)`)

type Analysis struct {
	Flags   []Flag   `json:"flags"`
	Floor   int      `json:"floor"`
	Egress  []string `json:"egress"`
	Reject  bool     `json:"reject"`
	Floorn  string   `json:"floor_name"`
	Reasons []string `json:"reasons"`
}

func Analyze(dockerfile, source string) Analysis {
	a := Analysis{Floor: TierGVisor, Flags: []Flag{}, Egress: []string{}}
	seen := map[string]bool{}
	hosts := map[string]bool{}
	for _, f := range []struct{ name, text string }{{"Dockerfile", dockerfile}, {"agent source", source}} {
		for i, line := range strings.Split(f.text, "\n") {
			t := strings.TrimSpace(line)
			if t == "" {
				continue
			}
			comment := strings.HasPrefix(t, "#") || strings.HasPrefix(t, "//")
			for _, r := range rules {
				if comment || seen[r.id] || !r.re.MatchString(line) {
					continue
				}
				seen[r.id] = true
				a.Flags = append(a.Flags, Flag{ID: r.id, Tier: r.tier, TierName: tierName[r.tier], Why: r.why, Evidence: clip(t, 110), Line: i + 1, File: f.name})
				if r.tier > a.Floor {
					a.Floor = r.tier
				}
			}
			if f.name == "agent source" {
				for _, m := range urlRe.FindAllStringSubmatch(line, -1) {
					hosts[strings.ToLower(m[1])] = true
				}
			}
		}
	}
	for h := range hosts {
		a.Egress = append(a.Egress, h)
	}
	sort.Strings(a.Egress)
	sort.SliceStable(a.Flags, func(i, j int) bool { return a.Flags[i].Tier > a.Flags[j].Tier })
	a.Reject = a.Floor == TierReject
	a.Floorn = tierName[a.Floor]
	for _, f := range a.Flags {
		if f.Tier == a.Floor {
			a.Reasons = append(a.Reasons, f.ID)
		}
	}
	return a
}

func clip(s string, n int) string {
	if len(s) <= n {
		return s
	}
	return s[:n-1] + "…"
}

func flagIDs(a Analysis) []string {
	ids := []string{}
	for _, f := range a.Flags {
		ids = append(ids, f.ID)
	}
	sort.Strings(ids)
	return ids
}

func vocabulary() []string {
	v := []string{}
	for _, r := range rules {
		v = append(v, r.id)
	}
	return v
}
