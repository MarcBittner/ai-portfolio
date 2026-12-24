package rtb

import (
	"encoding/json"
	"strings"
	"testing"
)

const iosRewarded = `{
 "id":"r1","at":1,"tmax":250,
 "imp":[{"id":"1","tagid":"lum-rw-1","instl":1,"rwdd":1,"bidfloor":4.0,
   "displaymanager":"exchange-sdk","displaymanagerver":"8.4.0",
   "video":{"mimes":["video/mp4"],"protocols":[3,7],"w":390,"h":844,"plcmt":3},
   "ext":{"skadn":{"versions":["4.0"],"sourceapp":"1480000101","skadnetids":["flint7k2q9.skadnetwork"]}}}],
 "app":{"bundle":"1480000101","storeurl":"https://apps.apple.com/app/id1480000101","publisher":{"id":"p-1001"}},
 "device":{"os":"iOS","osv":"18.2","lmt":1,"ip":"203.0.113.77","geo":{"country":"USA","utcoffset":-300},"ext":{"atts":2}},
 "regs":{"us_privacy":"1YNN"},
 "source":{"schain":{"ver":"1.0","complete":1,"nodes":[{"asi":"exchange.example","sid":"p-1001","hp":1}]}},
 "customField":{"kept":12345678901234567890}
}`

func edit(t *testing.T, pairs ...string) Verdict {
	t.Helper()
	s := iosRewarded
	for i := 0; i < len(pairs); i += 2 {
		if !strings.Contains(s, pairs[i]) {
			t.Fatalf("%q is not in the request", pairs[i])
		}
		s = strings.Replace(s, pairs[i], pairs[i+1], 1)
	}
	v, err := CheckJSON([]byte(s), Sample(), "")
	if err != nil {
		t.Fatal(err)
	}
	return v
}

func codes(v Verdict) string {
	var c []string
	for _, f := range v.Findings {
		c = append(c, f.Code)
	}
	return strings.Join(c, ",")
}

func TestCleanRequestPassesUnchanged(t *testing.T) {
	v := edit(t)
	if v.Hold || len(v.Findings) != 0 {
		t.Fatalf("clean request: hold=%v %s", v.Hold, codes(v))
	}
	if !strings.Contains(string(v.Outgoing), "12345678901234567890") {
		t.Fatal("a field this code does not know must pass through untouched")
	}
}

func TestGateCases(t *testing.T) {
	cases := []struct {
		name  string
		edits []string
		codes string
		hold  bool
		has   string
		hasNo string
	}{
		{"idfa sent though tracking was denied", []string{`"lmt":1,`, `"lmt":1,"ifa":"6D92078A-8246-4BA4-AE5B-76104861E7DC",`}, "ATT_ID_LEAK", false, "", "6D92078A"},
		{"idfa under another spelling", []string{`"lmt":1,`, `"LMT":1,"IFA":"6D92078A-8246-4BA4-AE5B-76104861E7DC",`}, "ATT_ID_LEAK", false, "", "6D92078A"},
		{"all-zero idfa", []string{`"lmt":1,`, `"lmt":1,"ifa":"00000000-0000-0000-0000-000000000000",`}, "ID_ALL_ZERO", false, "", "00000000-0000"},
		{"child-directed strips id, exact place and full ip", []string{`"regs":{`, `"regs":{"coppa":1,`, `"country":"USA",`, `"country":"USA","lat":40.71,"lon":-74.0,`, `"ext":{"atts":2}`, `"ext":{"atts":3},"ifa":"6D92078A-8246-4BA4-AE5B-76104861E7DC"`}, "COPPA_PERSONAL_DATA", false, `"203.0.113.0"`, `"lat"`},
		{"sale opt-out strips the id", []string{`1YNN`, `1YYN`, `"ext":{"atts":2}`, `"ext":{"atts":3},"ifa":"6D92078A-8246-4BA4-AE5B-76104861E7DC"`}, "US_SALE_OPT_OUT", false, "", "6D92078A"},
		{"gdpr without a consent string", []string{`"regs":{`, `"regs":{"gdpr":1,`}, "GDPR_NO_CONSENT_STRING", true, "", ""},
		{"gdpr with a broken consent string", []string{`"regs":{`, `"user":{"consent":"%%%"},"regs":{"gdpr":1,`}, "GDPR_BAD_CONSENT_STRING", true, "", ""},
		{"skan block missing", []string{`"skadn"`, `"other"`}, "SKAN_MISSING", false, "", ""},
		{"skan block names another app", []string{`"sourceapp":"1480000101"`, `"sourceapp":"999"`}, "SKAN_WRONG_APP", false, "", ""},
		{"rewarded flag lost", []string{`"rwdd":1,`, ``}, "REWARDED_FLAG_LOST", false, `"rwdd": 1`, ""},
		{"ios bundle sent as package name", []string{`"bundle":"1480000101"`, `"bundle":"com.lumenforge.towers"`}, "BUNDLE_NOT_STORE_ID", false, `"bundle": "1480000101"`, ""},
		{"store url of another app", []string{`/id1480000101`, `/id1480000999`}, "BUNDLE_STORE_MISMATCH", true, "", ""},
		{"two-letter country", []string{`"USA"`, `"US"`}, "COUNTRY_TWO_LETTERS", false, `"USA"`, ""},
		{"clock of another continent", []string{`-300`, `330`}, "GEO_CLOCK_CONFLICT", true, "", ""},
		{"video without mime types", []string{`"mimes":["video/mp4"],`, ``}, "VIDEO_NO_MIMES", true, "", ""},
		{"seller not in app-ads.txt", []string{`"id":"p-1001"`, `"id":"p-7777"`, `"sid":"p-1001"`, `"sid":"p-7777"`}, "SELLER_UNKNOWN", true, "", ""},
		{"chain not complete", []string{`"complete":1`, `"complete":0`}, "SCHAIN_INCOMPLETE", true, "", ""},
		{"chain ends with another seller", []string{`"sid":"p-1001"`, `"sid":"p-1002"`}, "SCHAIN_LAST_NODE", true, "", ""},
		{"unknown app", []string{`"bundle":"1480000101"`, `"bundle":"1"`}, "APP_UNKNOWN", true, "", ""},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			v := edit(t, c.edits...)
			if !strings.Contains(codes(v), c.codes) {
				t.Fatalf("codes %q, want %s", codes(v), c.codes)
			}
			if v.Hold != c.hold {
				t.Fatalf("hold %v, want %v (%s)", v.Hold, c.hold, codes(v))
			}
			if c.has != "" && !strings.Contains(string(v.Outgoing), c.has) {
				t.Fatalf("outgoing lacks %s:\n%s", c.has, v.Outgoing)
			}
			if c.hasNo != "" && strings.Contains(string(v.Outgoing), c.hasNo) {
				t.Fatalf("outgoing still has %s:\n%s", c.hasNo, v.Outgoing)
			}
		})
	}
}

func TestSkanIsNeverInvented(t *testing.T) {
	v := edit(t, `"skadn"`, `"other"`)
	if strings.Contains(string(v.Outgoing), "skadn\"") {
		t.Fatal("the server added SKAN data the app cannot honour")
	}
	if v.Findings[0].Owner != "SDK team" {
		t.Fatalf("owner %s", v.Findings[0].Owner)
	}
}

func TestReaderAppAdsText(t *testing.T) {
	v, err := CheckJSON([]byte(iosRewarded), Sample(), "# nothing here\nother.example, 1, DIRECT\n")
	if err != nil || !strings.Contains(codes(v), "APPADS_NOT_LISTED") || !v.Hold {
		t.Fatalf("%v %s", err, codes(v))
	}
	v, _ = CheckJSON([]byte(iosRewarded), Sample(), "EXCHANGE.example , p-1001 , reseller, abc # wrong relationship")
	if !strings.Contains(codes(v), "APPADS_RELATIONSHIP") || !v.Hold {
		t.Fatalf("%s", codes(v))
	}
}

func TestOldLocationsAreRead(t *testing.T) {
	s := strings.Replace(iosRewarded, `"source":{"schain":`, `"source":{"ext":{"schain":`, 1)
	s = strings.Replace(s, `"hp":1}]}}`, `"hp":1}]}}}`, 1)
	s = strings.Replace(s, `"regs":{"us_privacy":"1YNN"}`, `"regs":{"ext":{"gdpr":1}}`, 1)
	v, err := CheckJSON([]byte(s), Sample(), "")
	if err != nil {
		t.Fatal(err)
	}
	if codes(v) != "GDPR_NO_CONSENT_STRING" {
		t.Fatalf("OpenRTB 2.5 positions not read: %s", codes(v))
	}
}

func TestBadInputGivesAPlainError(t *testing.T) {
	for _, s := range []string{"", "[]", "null", "{", `{"imp":[]}`, `{"imp":[{"bidfloor":"4"}]}`, `{} {}`, strings.Repeat("x", MaxRequestBytes+1)} {
		if _, err := CheckJSON([]byte(s), Sample(), ""); err == nil {
			t.Errorf("%.20q accepted", s)
		} else if strings.Contains(err.Error(), "Go struct") {
			t.Errorf("raw error: %v", err)
		}
	}
}

func TestEveryImpressionIsChecked(t *testing.T) {
	var m map[string]any
	json.Unmarshal([]byte(iosRewarded), &m)
	second := map[string]any{"id": "2", "tagid": "lum-rw-1", "video": map[string]any{"mimes": []string{"video/mp4"}}}
	m["imp"] = append(m["imp"].([]any), second)
	b, _ := json.Marshal(m)
	v, err := CheckJSON(b, Sample(), "")
	if err != nil {
		t.Fatal(err)
	}
	if codes(v) != "REWARDED_FLAG_LOST,SKAN_MISSING" || v.Findings[0].Path != "imp[1].rwdd" {
		t.Fatalf("%s %+v", codes(v), v.Findings)
	}
}
