package horizon

import (
	"strings"
	"testing"
)

func n(v int64) *int64 { return &v }

// The next transaction ID is 1000, so an age of 400 is transaction 600.
func base() Snapshot {
	return Snapshot{V: 1, Database: "shop", TopXID: "1000", SeesAll: true, FrozenAge: 900, FreezeMaxAge: 200_000_000}
}

func diagnose(t *testing.T, p Snapshot, r *Snapshot, g Goal, d Dead) Report {
	t.Helper()
	rep, err := Diagnose(p, r, g, d)
	if err != nil {
		t.Fatal(err)
	}
	return rep
}

func names(fs []Finding) string {
	var out []string
	for _, f := range fs {
		out = append(out, f.Name)
	}
	return strings.Join(out, ",")
}

func find(t *testing.T, fs []Finding, name string) Finding {
	t.Helper()
	for _, f := range fs {
		if f.Name == name {
			return f
		}
	}
	t.Fatalf("%s is not in %s", name, names(fs))
	return Finding{}
}

// Worked by hand. Real holders at 600, 700 and 800. Dead rows: 12 deleted at 650, 9 at 750, 6 at 850.
// Cutoff now 600: nothing removable. Without the holder at 600: 12. Then 9, then 6.
// Releasing 700 or 800 first leaves the cutoff at 600, so each frees 0 alone.
func TestLadderCountsWhatEachReleaseFrees(t *testing.T) {
	p := base()
	p.Sessions = []Session{
		{PID: 3, Database: "shop", App: "late", State: "idle in transaction", XIDAge: n(200)},
		{PID: 1, Database: "shop", App: "early", State: "active", XminAge: n(400)},
	}
	p.Prepared = []Prepared{{GID: "tx-7", Database: "shop", XIDAge: 300}}
	r := diagnose(t, p, nil, Space, Dead{ByXID: map[int64]int64{650: 12, 750: 9, 850: 6}})
	if r.Cutoff != 600 || r.Stuck != 27 || r.Removable != 0 {
		t.Fatalf("cutoff %d stuck %d removable %d", r.Cutoff, r.Stuck, r.Removable)
	}
	if got := names(r.Holders); got != "early,tx-7,late" {
		t.Fatalf("order %s", got)
	}
	want := []struct{ alone, step, sum, cutoff int64 }{{12, 12, 12, 700}, {0, 9, 21, 800}, {0, 6, 27, 1000}}
	for i, w := range want {
		h := r.Holders[i]
		if h.Alone != w.alone || h.Step != w.step || h.Sum != w.sum || h.NextCutoff != w.cutoff {
			t.Errorf("rung %d: %+v, want %+v", i+1, h, w)
		}
	}
}

func TestTwoHoldersAtTheSamePointFreeNothingUntilBothAreGone(t *testing.T) {
	p := base()
	p.Prepared = []Prepared{{GID: "tx-7", Database: "shop", XIDAge: 400}}
	p.Sessions = []Session{{PID: 1, Database: "shop", App: "report", State: "active", XminAge: n(400)}}
	r := diagnose(t, p, nil, Space, Dead{ByXID: map[int64]int64{650: 12}})
	if r.Holders[0].Alone != 0 || r.Holders[1].Alone != 0 {
		t.Error("either one alone must free nothing")
	}
	if r.Holders[0].Step != 0 || r.Holders[1].Step != 12 || !r.Holders[0].Tied {
		t.Errorf("%+v", r.Holders)
	}
}

// A row deleted by the transaction at the cutoff itself is still needed: removal is strictly older.
func TestCutoffIsExclusive(t *testing.T) {
	p := base()
	p.Sessions = []Session{{PID: 1, Database: "shop", App: "a", State: "active", XminAge: n(400)}}
	r := diagnose(t, p, nil, Space, Dead{ByXID: map[int64]int64{599: 1, 600: 10}, Aborted: 2})
	if r.Removable != 3 || r.Stuck != 10 {
		t.Errorf("removable %d stuck %d", r.Removable, r.Stuck)
	}
}

func TestWhoIsGuiltyDependsOnTheQuestion(t *testing.T) {
	p := base()
	p.Sessions = []Session{
		{PID: 1, Database: "shop", App: "console", State: "idle in transaction", OpenSeconds: 9000},
		{PID: 2, Database: "reporting", App: "export", State: "idle in transaction", XminAge: n(800)},
		{PID: 3, Database: "shop", App: "worker", State: "idle in transaction", XIDAge: n(100)},
		{PID: 4, Database: "shop", App: "vac", State: "active", XminAge: n(900), Vacuuming: true},
	}
	p.Slots = []Slot{{Name: "search", Type: "logical", Database: "shop", CatalogXminAge: n(950), KeptWAL: 5 << 20, WALStatus: "extended"}}

	space := diagnose(t, p, nil, Space, Dead{})
	if got := names(space.Holders); got != "worker" {
		t.Errorf("space holders: %s", got)
	}
	if space.Cutoff != 900 {
		t.Errorf("space cutoff %d", space.Cutoff)
	}
	if len(space.Cleared) != 4 {
		t.Errorf("cleared: %s", names(space.Cleared))
	}

	freeze := diagnose(t, p, nil, Freeze, Dead{})
	if got := names(freeze.Holders); got != "search,export,worker" {
		t.Errorf("freeze holders: %s", got)
	}
	if freeze.Cutoff != 50 {
		t.Errorf("freeze cutoff %d", freeze.Cutoff)
	}
	if got := names(freeze.Cleared); got != "console,vac" {
		t.Errorf("freeze cleared: %s", got)
	}
}

func TestReplicaQueryIsNamedAndTheSlotIsNotDropped(t *testing.T) {
	p := base()
	p.Slots = []Slot{{Name: "replica_1", Type: "physical", Active: true, XminAge: n(400), WALStatus: "reserved"}}
	rep := base()
	rep.InRecovery = true
	rep.Sessions = []Session{{PID: 77, Database: "reporting", App: "weekly", State: "active", XminAge: n(400), OpenSeconds: 3000}}
	r := diagnose(t, p, &rep, Space, Dead{})
	h := find(t, r.Holders, "weekly")
	if h.Action != "cancel" || !strings.Contains(h.SQL, "pg_cancel_backend(77)") || !h.OnReplica {
		t.Errorf("%+v", h)
	}
	blind := diagnose(t, p, nil, Space, Dead{})
	h = find(t, blind.Holders, "replica_1")
	if h.Action != "" || strings.Contains(h.SQL, "drop") {
		t.Errorf("an active replica must not lead to dropping its slot: %+v", h)
	}
}

// With no query of its own, a replica reports the oldest transaction open on the primary.
func TestReplicaThatOnlyRepeatsThePrimaryIsCleared(t *testing.T) {
	p := base()
	p.Prepared = []Prepared{{GID: "tx-7", Database: "shop", XIDAge: 300}}
	p.Slots = []Slot{{Name: "replica_1", Type: "physical", Active: true, XminAge: n(300), WALStatus: "reserved"}}
	rep := base()
	rep.InRecovery = true
	r := diagnose(t, p, &rep, Space, Dead{ByXID: map[int64]int64{750: 9}})
	if names(r.Holders) != "tx-7" || names(r.Cleared) != "replica_1" || r.Holders[0].Alone != 9 {
		t.Errorf("holders %s cleared %s", names(r.Holders), names(r.Cleared))
	}
}

func TestSlotOfALostReplica(t *testing.T) {
	p := base()
	p.Slots = []Slot{
		{Name: "gone", Type: "physical", XminAge: n(400), WALStatus: "extended"},
		{Name: "dead", Type: "physical", XminAge: n(500), WALStatus: "lost"},
	}
	r := diagnose(t, p, nil, Space, Dead{})
	if h := find(t, r.Holders, "gone"); h.Action != "drop" || !strings.Contains(h.Cost, "rebuilt") {
		t.Errorf("%+v", h)
	}
	find(t, r.Cleared, "dead")
}

func TestAnActiveLogicalSlotIsNotOfferedForDropping(t *testing.T) {
	p := base()
	p.Slots = []Slot{{Name: "search", Type: "logical", Active: true, CatalogXminAge: n(950)}}
	if h := find(t, diagnose(t, p, nil, Freeze, Dead{}).Holders, "search"); h.Action != "" {
		t.Errorf("%+v", h)
	}
}

// 2^31-1 = 2,147,483,647 and Postgres stops 3,000,000 short of it: 2,144,483,647 is the limit.
func TestTransactionIDsLeft(t *testing.T) {
	for _, c := range []struct {
		age, left int64
		level     string
	}{
		{900, 2_144_482_747, "calm"},
		{200_000_000, 1_944_483_647, "forced"},
		{1_600_000_000, 544_483_647, "failsafe"},
		{2_144_483_647, 0, "stopped"},
		{2_146_000_000, 0, "stopped"},
	} {
		p := base()
		p.TopXID, p.FrozenAge = "5000000000", c.age
		r := diagnose(t, p, nil, Freeze, Dead{})
		if r.IDsLeft != c.left || r.Level != c.level {
			t.Errorf("age %d: left %d level %s", c.age, r.IDsLeft, r.Level)
		}
	}
}

func TestAnswersThatWouldMislead(t *testing.T) {
	blind := base()
	blind.SeesAll = false
	if r := diagnose(t, blind, nil, Space, Dead{}); len(r.Warnings) != 1 || r.Clear {
		t.Errorf("a role that cannot see other sessions must not get an all clear: %+v", r)
	}
	if r := diagnose(t, base(), nil, Space, Dead{}); !r.Clear {
		t.Error("nothing holds cleanup back, so this is an all clear")
	}
	rec := base()
	rec.InRecovery = true
	if _, err := Diagnose(rec, nil, Space, Dead{}); err == nil {
		t.Error("a replica's snapshot in the primary's place must be refused")
	}
	other := base()
	if _, err := Diagnose(base(), &other, Space, Dead{}); err == nil {
		t.Error("a primary's snapshot in the replica's place must be refused")
	}
}

func TestParseSaysWhatIsWrong(t *testing.T) {
	for in, want := range map[string]string{
		"":                       "empty",
		"hello":                  "not JSON",
		`[1]`:                    "not JSON",
		`{"a":1}`:                "not a snapshot",
		`{"v":1,"top_xid":"x"}`:  "top_xid",
		`{"v":1,"top_xid":"-5"}`: "top_xid",
		`{"v":1,"top_xid":"100","sessions":[{"pid":1,"xid_age":-4}]}`:    "age",
		`{"v":1,"top_xid":"100","sessions":[{"pid":1,"xmin_age":5000}]}`: "age",
		`{"v":1,"top_xid":"100"} {"v":1}`:                                "one snapshot",
	} {
		if _, err := Parse([]byte(in)); err == nil || !strings.Contains(err.Error(), want) {
			t.Errorf("%q: %v, want %q", in, err, want)
		}
	}
	if _, err := Parse([]byte("\ufeff {\"v\":1,\"top_xid\":\"100\",\"future_key\":1}\n")); err != nil {
		t.Error(err)
	}
}

func TestNamesAreQuotedInTheSuggestedSQL(t *testing.T) {
	p := base()
	p.Prepared = []Prepared{{GID: "o'brien", Database: "shop", XIDAge: 3}}
	if s := diagnose(t, p, nil, Space, Dead{}).Holders[0].SQL; !strings.Contains(s, "'o''brien'") {
		t.Error(s)
	}
}

func TestSettlePrepared(t *testing.T) {
	for _, c := range []struct {
		recorded, asked string
		ok              bool
	}{{"commit", "commit", true}, {"commit", "rollback", false}, {"rollback", "rollback", true}, {"rollback", "commit", false}, {"", "commit", false}, {"", "rollback", false}} {
		if err := SettlePrepared("tx-7", c.recorded, c.asked); (err == nil) != c.ok {
			t.Errorf("recorded %q asked %q: %v", c.recorded, c.asked, err)
		}
	}
}

func TestAShortQueryIsLeftAlone(t *testing.T) {
	p := base()
	p.Sessions = []Session{
		{PID: 1, Database: "shop", App: "quick", State: "active", XminAge: n(9), OpenSeconds: 59},
		{PID: 2, Database: "shop", App: "slow", State: "active", XminAge: n(90), OpenSeconds: 60},
		{PID: 3, Database: "shop", App: "between", State: "idle in transaction", XIDAge: n(5), OpenSeconds: 1},
	}
	r := diagnose(t, p, nil, Space, Dead{})
	for name, action := range map[string]string{"quick": "", "slow": "cancel", "between": ""} {
		if h := find(t, r.Holders, name); h.Action != action || h.Brief != (action == "") {
			t.Errorf("%+v", h)
		}
	}
	p.AllAges = true // the lab is seconds old, so there nobody is spared
	if find(t, diagnose(t, p, nil, Space, Dead{}).Holders, "between").Action != "end" {
		t.Error("the lab acts on young transactions too")
	}
}

// The slot sits at 600. A replica query that began at 900 cannot be the reason.
func TestAYoungerReplicaQueryIsNotBlamed(t *testing.T) {
	p := base()
	p.Slots = []Slot{{Name: "replica_1", Type: "physical", Active: true, XminAge: n(400), WALStatus: "reserved"}}
	rep := base()
	rep.InRecovery = true
	rep.Sessions = []Session{{PID: 77, Database: "shop", App: "young", State: "active", XminAge: n(100)}}
	r := diagnose(t, p, &rep, Space, Dead{})
	if len(r.Holders) != 0 || names(r.Cleared) != "replica_1" {
		t.Errorf("holders %s cleared %s", names(r.Holders), names(r.Cleared))
	}
}

// A replica sends one oldest transaction for all databases, so a writer anywhere holds this table too.
func TestAWriterInAnotherDatabaseCountsThroughAReplica(t *testing.T) {
	p := base()
	p.Sessions = []Session{
		{PID: 1, Database: "billing", App: "writer", State: "idle in transaction", XIDAge: n(400), OpenSeconds: 900},
		{PID: 2, Database: "billing", App: "reader", State: "idle in transaction", XminAge: n(500), OpenSeconds: 900},
	}
	p.Prepared = []Prepared{{GID: "tx-9", Database: "billing", XIDAge: 300}}
	if r := diagnose(t, p, nil, Space, Dead{}); len(r.Holders) != 0 {
		t.Errorf("without a replica nobody here counts: %s", names(r.Holders))
	}
	p.Slots = []Slot{{Name: "replica_1", Type: "physical", Active: true, XminAge: n(400), WALStatus: "reserved"}}
	rep := base()
	rep.InRecovery = true
	r := diagnose(t, p, &rep, Space, Dead{ByXID: map[int64]int64{650: 7}})
	if names(r.Holders) != "writer,tx-9" || r.Cutoff != 600 || r.Stuck != 7 || r.Clear {
		t.Errorf("holders %s cutoff %d stuck %d", names(r.Holders), r.Cutoff, r.Stuck)
	}
	if h := find(t, r.Holders, "tx-9"); !strings.Contains(h.SQL, "billing") {
		t.Errorf("COMMIT PREPARED works only in its own database: %s", h.SQL)
	}
	find(t, r.Cleared, "reader")
	if h := find(t, diagnose(t, p, nil, Space, Dead{}).Holders, "replica_1"); !strings.Contains(h.Why, "writer") {
		t.Errorf("the replica may only be repeating the writer: %s", h.Why)
	}
}

func TestASnapshotSpeaksOnlyForItsOwnReplica(t *testing.T) {
	p := base()
	p.Slots = []Slot{
		{Name: "replica_a", Type: "physical", Active: true, XminAge: n(400), WALStatus: "reserved"},
		{Name: "replica_b", Type: "physical", Active: true, XminAge: n(10), WALStatus: "reserved"},
	}
	quiet := base()
	quiet.InRecovery, quiet.UsesSlot = true, "replica_b"
	r := diagnose(t, p, &quiet, Space, Dead{})
	if names(r.Holders) != "replica_a" || names(r.Cleared) != "replica_b" || r.Clear {
		t.Errorf("holders %s cleared %s", names(r.Holders), names(r.Cleared))
	}
	quiet.UsesSlot = "" // an older snapshot, which does not say
	if r = diagnose(t, p, &quiet, Space, Dead{}); names(r.Holders) != "replica_a,replica_b" {
		t.Errorf("two replicas and no name: %s", names(r.Holders))
	}
}

func TestEveryOldQueryOnTheReplicaIsAStep(t *testing.T) {
	p := base()
	p.Slots = []Slot{{Name: "replica_1", Type: "physical", Active: true, XminAge: n(400), WALStatus: "reserved"}}
	rep := base()
	rep.InRecovery = true
	rep.Sessions = []Session{
		{PID: 8, Database: "shop", App: "second", State: "active", XminAge: n(300), OpenSeconds: 500},
		{PID: 7, Database: "shop", App: "first", State: "active", XminAge: n(400), OpenSeconds: 600},
	}
	r := diagnose(t, p, &rep, Space, Dead{ByXID: map[int64]int64{650: 12, 750: 9}})
	if names(r.Holders) != "first,second" || r.Holders[0].Step != 12 || r.Holders[1].Step != 9 {
		t.Errorf("%s %+v", names(r.Holders), r.Holders)
	}
}

func TestAReplicaOfAReplicaIsNotCleared(t *testing.T) {
	p := base()
	p.Slots = []Slot{{Name: "replica_1", Type: "physical", Active: true, XminAge: n(400), WALStatus: "reserved"}}
	rep := base()
	rep.InRecovery = true
	rep.Walsenders = []Walsender{{PID: 5, App: "far_replica", XminAge: 400}}
	r := diagnose(t, p, &rep, Space, Dead{})
	if h := find(t, r.Holders, "replica_1"); !strings.Contains(h.Why, "far_replica") || h.Action != "" {
		t.Errorf("%+v", h)
	}
}

// The limit belongs to the whole server: 2,144,483,647 less the oldest database, here 1,000,000,000.
func TestIDsLeftFollowTheOldestDatabase(t *testing.T) {
	p := base()
	p.TopXID = "5000000000"
	p.Oldest = Oldest{Name: "archive", Age: 1_000_000_000}
	r := diagnose(t, p, nil, Freeze, Dead{})
	if r.IDsLeft != 1_144_483_647 || r.Level != "forced" || r.Oldest.Name != "archive" {
		t.Errorf("left %d level %s oldest %+v", r.IDsLeft, r.Level, r.Oldest)
	}
}
