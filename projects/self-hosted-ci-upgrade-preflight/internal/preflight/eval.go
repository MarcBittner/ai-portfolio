package preflight

import (
	"slices"
	"sort"
	"strings"
)

type Case struct {
	Name string
	// Want lists the expected root causes as component/CODE; an empty CODE means "must say it cannot explain this".
	Want   []string
	Status string
	Break  func(*Install)
}

func setValues(in *Install, old, new string) { in.Values = strings.Replace(in.Values, old, new, 1) }

// Cases are faults injected by hand into the healthy baseline, with the answer written down first.
func Cases() []Case {
	return []Case{
		{"control: nothing wrong", nil, "ready", func(*Install) {}},
		{"skipped upgrade stop", []string{"migrator/UPGRADE_PATH"}, "blocked", func(in *Install) {
			in.From = "4.5"
			Fail(in, "migrator", "Error", `relation "x" does not exist`)
			Fail(in, "api", "CrashLoopBackOff", "waiting for migration")
			Fail(in, "web", "CrashLoopBackOff", "api: connection refused")
		}},
		{"image missing from mirror", []string{"dispatcher/IMAGE_MIRROR"}, "blocked", func(in *Install) {
			in.Cluster.MirrorImages = in.Cluster.MirrorImages[:0]
			for _, i := range Target.Images {
				if i != "dispatcher:4.8" {
					in.Cluster.MirrorImages = append(in.Cluster.MirrorImages, i)
				}
			}
			Fail(in, "dispatcher", "ImagePullBackOff", "failed to pull: manifest unknown")
		}},
		{"private CA not trusted", []string{"artifacts/PRIVATE_CA"}, "ready after values fix", func(in *Install) {
			setValues(in, "[corp-root-ca]", "[]")
			Fail(in, "artifacts", "CrashLoopBackOff", "x509: certificate signed by unknown authority")
			Fail(in, "dispatcher", "CrashLoopBackOff", "artifact service unavailable")
		}},
		{"wrong storage class, first install", []string{"postgres/STORAGE_CLASS"}, "ready after values fix", func(in *Install) {
			in.From = ""
			setValues(in, "fast-ssd", "gp2")
			Fail(in, "postgres", "Pending", "pod has unbound immediate PersistentVolumeClaims")
			Fail(in, "migrator", "Pending", "waiting for postgres")
		}},
		{"root pods in a restricted namespace", []string{"dispatcher/POD_SECURITY"}, "ready after values fix", func(in *Install) {
			setValues(in, "runAsNonRoot: true", "runAsNonRoot: false")
			Fail(in, "dispatcher", "FailedCreate", `violates PodSecurity "restricted:latest"`)
		}},
		{"not enough memory", []string{"scheduler/CAPACITY"}, "blocked", func(in *Install) {
			in.Cluster.FreeMemoryGi = 9
			Fail(in, "scheduler", "Pending", "0/4 nodes available: Insufficient memory")
		}},
		{"telemetry points outside the air gap", []string{"otel-collector/OTLP_ENDPOINT"}, "ready after values fix", func(in *Install) {
			setValues(in, "http://otel-collector.observability.svc:4317", "https://otlp.example.com")
			Fail(in, "otel-collector", "Running, not exporting", "otlp export: deadline exceeded")
		}},
		{"two independent faults", []string{"artifacts/PRIVATE_CA", "postgres/STORAGE_CLASS"}, "ready after values fix", func(in *Install) {
			in.From = ""
			setValues(in, "[corp-root-ca]", "[]")
			setValues(in, "fast-ssd", "gp2")
			Fail(in, "postgres", "Pending", "storageclass gp2 not found")
			Fail(in, "artifacts", "CrashLoopBackOff", "x509: unknown authority")
			Fail(in, "api", "Init:0/1", "waiting for migration")
		}},
		{"own fault below another fault", []string{"dispatcher/IMAGE_MIRROR", "postgres/STORAGE_CLASS"}, "blocked", func(in *Install) {
			in.From = ""
			setValues(in, "fast-ssd", "gp2")
			in.Cluster.MirrorImages = slices.DeleteFunc(in.Cluster.MirrorImages, func(s string) bool { return s == "dispatcher:4.8" })
			Fail(in, "postgres", "Pending", "pod has unbound immediate PersistentVolumeClaims")
			Fail(in, "migrator", "Pending", "waiting for postgres")
			Fail(in, "dispatcher", "ImagePullBackOff", "failed to pull: manifest unknown")
		}},
		{"failure no check covers", []string{"scheduler/"}, "blocked", func(in *Install) {
			Fail(in, "scheduler", "CrashLoopBackOff", "exit code 139")
		}},
		{"misleading log, healthy cluster", []string{"artifacts/"}, "blocked", func(in *Install) {
			Fail(in, "artifacts", "CrashLoopBackOff", "x509: certificate has expired")
		}},
		{"stale backup before upgrade", nil, "blocked", func(in *Install) { in.Cluster.BackupAgeHours = 90 }},
	}
}

type Row struct {
	Case   string   `json:"case"`
	Want   []string `json:"want"`
	Got    []string `json:"got"`
	Status string   `json:"status"`
	OK     bool     `json:"ok"`
}

type Eval struct {
	Pass bool  `json:"pass"`
	Hit  int   `json:"hit"`
	Rows []Row `json:"rows"`
}

func Evaluate(cases []Case) Eval {
	e := Eval{Pass: true}
	for _, c := range cases {
		in := Baseline()
		c.Break(&in)
		r, err := Run(in, in.Values)
		got := []string{}
		for _, x := range r.Causes {
			got = append(got, x.Component+"/"+x.Code)
		}
		sort.Strings(got)
		want := append([]string{}, c.Want...)
		sort.Strings(want)
		ok := err == nil && slices.Equal(got, want) && r.Status == c.Status
		if ok {
			e.Hit++
		} else {
			e.Pass = false
		}
		e.Rows = append(e.Rows, Row{c.Name, want, got, r.Status, ok})
	}
	return e
}
