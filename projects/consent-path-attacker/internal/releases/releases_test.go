package releases

import (
	"strings"
	"testing"

	"consentpath/internal/gatekeep"
)

func TestReleasesAndFixes(t *testing.T) {
	if f, ok := Release("2.6"); !ok || len(f) != 0 {
		t.Errorf("2.6: %v", f)
	}
	f, _ := Release("2.7")
	if got := f.String(); got != "swapped-consent open\ncode-used-twice open\nlate-yes open\nstale-tag open\n" {
		t.Errorf("2.7: %q", got)
	}
	fixed, err := Apply(f, "code-used-twice.check-twice")
	if err != nil || fixed["code-used-twice"] != gatekeep.CheckTwice || f["code-used-twice"] != gatekeep.Open || fixed["late-yes"] != gatekeep.Open {
		t.Errorf("one fix changes one branch of a copy: %v %v %v", fixed, f, err)
	}
	if back, err := gatekeep.ReadFlags(strings.NewReader(fixed.String())); err != nil || back["code-used-twice"] != gatekeep.CheckTwice {
		t.Errorf("flag file: %v %v", back, err)
	}
	if _, err := gatekeep.ReadFlags(strings.NewReader("late-yes\nlate-no\n")); err == nil || !strings.Contains(err.Error(), "line 2") {
		t.Errorf("a wrong flag file: %v", err)
	}
	for _, x := range Fixes {
		changed := false
		for _, l := range x.Diff {
			changed = changed || l.Op != " "
		}
		if !changed {
			t.Errorf("%s has an empty diff", x.ID)
		}
	}
}
