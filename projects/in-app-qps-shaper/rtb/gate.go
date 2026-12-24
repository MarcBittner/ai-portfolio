package rtb

import (
	"fmt"
	"net/netip"
	"strings"
)

type Action string

const (
	Hold   Action = "hold"   // not sent to any buyer
	Repair Action = "repair" // changed before it is sent
	Note   Action = "note"   // sent as it is, worth less until somebody else fixes it
)

// Finding is one reason code, with who can fix it at the source.
type Finding struct {
	Code   string `json:"code"`
	Path   string `json:"path"`
	Action Action `json:"action"`
	Owner  string `json:"owner"`
	Text   string `json:"text"`
	ops    []op
}

type op struct {
	path   string
	remove bool
	value  any
}

// Gate checks one request against the directory and repairs it in place.
type Gate struct {
	s       *Supply
	ads     []AdsLine // the reader's own app-ads.txt, when given
	ownAds  bool
	r       *Request
	out     []Finding
	app     *App
	consent Consent
	gdpr    bool
}

func (g *Gate) add(a Action, code, path, owner, text string, ops ...op) {
	g.out = append(g.out, Finding{code, path, a, owner, text, ops})
}

func isZeroID(s string) bool { return strings.Trim(s, "0-") == "" }

// Run returns the findings, and what the TCF string allows when GDPR applies.
func Run(r *Request, s *Supply) ([]Finding, Consent, bool) {
	g := &Gate{s: s, r: r}
	return g.run()
}

func (g *Gate) run() ([]Finding, Consent, bool) {
	g.supplyPath()
	g.deviceID()
	g.privacy()
	g.place()
	for i := range g.r.Imp {
		g.impression(i)
	}
	return g.out, g.consent, g.gdpr
}

func (g *Gate) supplyPath() {
	r, ios := g.r, strings.EqualFold(g.r.Device.OS, "ios")
	app := g.s.byBundle[r.App.Bundle]
	if app == nil {
		g.add(Hold, "APP_UNKNOWN", "app.bundle", "Publisher", fmt.Sprintf("No app with bundle %q is in the store directory, so nobody can vouch for this inventory.", clip(r.App.Bundle)))
	} else {
		g.app = app
		if ios && r.App.Bundle != app.IOS {
			g.add(Repair, "BUNDLE_NOT_STORE_ID", "app.bundle", "SDK team", "On iOS buyers match apps by the numeric store ID. The package name is replaced with it.", op{path: "app.bundle", value: app.IOS})
			r.App.Bundle = app.IOS
		}
		if u := r.App.StoreURL; u != "" && !storeURLHas(u, r.App.Bundle) {
			g.add(Hold, "BUNDLE_STORE_MISMATCH", "app.storeurl", "Marketplace quality", "The store address is for a different app than the bundle. This is what a spoofed app looks like.")
		}
	}

	seller := r.App.Publisher.ID
	kind, known := g.s.SellerType[seller]
	if !known {
		g.add(Hold, "SELLER_UNKNOWN", "app.publisher.id", "Marketplace quality", fmt.Sprintf("Seller %q is not in our sellers.json.", clip(seller)))
	}
	var sc *SChain
	if r.Source != nil {
		if sc = r.Source.SChain; sc == nil {
			sc = r.Source.Ext.SChain
		}
	}
	switch {
	case sc == nil || len(sc.Nodes) == 0:
		g.add(Hold, "SCHAIN_MISSING", "source.schain", "Publisher", "There is no supply chain, so a buyer cannot see who is paid.")
	case sc.Complete != 1:
		g.add(Hold, "SCHAIN_INCOMPLETE", "source.schain.complete", "Publisher", "The supply chain says itself that a seller is missing. Buyers answer with no-bid reason 16.")
	default:
		if last := sc.Nodes[len(sc.Nodes)-1]; !strings.EqualFold(last.ASI, Exchange) || last.SID != seller {
			g.add(Hold, "SCHAIN_LAST_NODE", "source.schain.nodes", "Marketplace quality", "The last node must be this exchange with the seller of the request.")
		}
	}
	lines := g.ads
	if !g.ownAds {
		if app == nil {
			return
		}
		lines = g.s.ads[app.Domain]
	}
	if known {
		g.appAds(lines, Exchange, seller, kind)
	}
	if sc != nil {
		for i, n := range sc.Nodes[:max(0, len(sc.Nodes)-1)] {
			if relation(lines, n.ASI, n.SID) == "" {
				g.add(Hold, "SCHAIN_NODE_NOT_LISTED", fmt.Sprintf("source.schain.nodes[%d]", i), "Publisher", fmt.Sprintf("%s with account %s resells this app, but its app-ads.txt does not list it.", clip(n.ASI), clip(n.SID)))
			}
		}
	}
}

func (g *Gate) appAds(lines []AdsLine, asi, seller, kind string) {
	want := map[string]string{"PUBLISHER": "DIRECT", "INTERMEDIARY": "RESELLER"}[kind]
	switch rel := relation(lines, asi, seller); {
	case rel == "":
		g.add(Hold, "APPADS_NOT_LISTED", "app-ads.txt", "Publisher", fmt.Sprintf("app-ads.txt has no line \"%s, %s\". Buyers treat this as unauthorised, no-bid reason 12.", asi, clip(seller)))
	case want != "" && !strings.Contains(rel, want):
		g.add(Hold, "APPADS_RELATIONSHIP", "app-ads.txt", "Publisher", fmt.Sprintf("app-ads.txt lists the seller as %s, but sellers.json makes it %s.", clip(rel), want))
	}
}

func relation(lines []AdsLine, asi, id string) string {
	var rel []string
	for _, l := range lines {
		if strings.EqualFold(l.Domain, asi) && l.ID == id {
			rel = append(rel, l.Relationship)
		}
	}
	return strings.Join(rel, "/")
}

// storeURLHas compares whole path or query values: id148 must not match id1480.
func storeURLHas(u, bundle string) bool {
	for _, part := range strings.FieldsFunc(u, func(c rune) bool { return strings.ContainsRune("/?&=#", c) }) {
		if part == bundle || part == "id"+bundle {
			return true
		}
	}
	return false
}

func (g *Gate) deviceID() {
	d := &g.r.Device
	if d.IFA == "" {
		return
	}
	drop := op{path: "device.ifa", remove: true}
	switch {
	case isZeroID(d.IFA):
		g.add(Repair, "ID_ALL_ZERO", "device.ifa", "SDK team", "An all-zero ID is one shared ID for millions of phones. It is removed so that no buyer caps or targets on it.", drop)
	case strings.EqualFold(d.OS, "ios") && d.Ext.ATTS != nil && *d.Ext.ATTS != 3:
		g.add(Repair, "ATT_ID_LEAK", "device.ifa", "SDK team", fmt.Sprintf("The ATT status is %d, so the user did not allow tracking. The IDFA is removed.", *d.Ext.ATTS), drop)
	case d.LMT == 1:
		g.add(Repair, "LMT_ID_LEAK", "device.ifa", "SDK team", "Limit ad tracking is on. The advertising ID is removed.", drop)
	default:
		return
	}
	d.IFA = ""
}

func (g *Gate) privacy() {
	regs := g.r.Regs
	if regs == nil {
		return
	}
	if regs.COPPA == 1 {
		g.strip("COPPA_PERSONAL_DATA", "regs.coppa", "Child-directed traffic. IDs and exact place are removed and the IP address is shortened.")
	}
	usp := regs.USPrivacy
	if usp == "" {
		usp = regs.Ext.USPrivacy
	}
	if len(usp) == 4 && (usp[2] == 'Y' || usp[2] == 'y') {
		g.strip("US_SALE_OPT_OUT", "regs.us_privacy", "The user opted out of sale and sharing. IDs and exact place are removed and the IP address is shortened.")
	} else if usp == "" && regs.GPP != "" {
		for _, sid := range regs.GPPSID {
			if sid >= 7 {
				g.strip("GPP_US_NOT_READ", "regs.gpp", "A US state section applies and this gate does not decode GPP. It is treated as an opt-out.")
				break
			}
		}
	}
	if g.gdpr = regs.GDPR == 1 || regs.Ext.GDPR == 1; !g.gdpr {
		return
	}
	tc := ""
	if u := g.r.User; u != nil {
		if tc = u.Consent; tc == "" {
			tc = u.Ext.Consent
		}
	}
	if tc == "" {
		g.add(Hold, "GDPR_NO_CONSENT_STRING", "user.consent", "Publisher", "GDPR applies and there is no consent string. The consent screen did not load or did not pass its answer on.")
		return
	}
	c, err := DecodeTC(tc)
	if err != nil {
		g.add(Hold, "GDPR_BAD_CONSENT_STRING", "user.consent", "Publisher", "GDPR applies, but "+err.Error()+".")
		return
	}
	g.consent = c
}

// strip removes what identifies a person. It adds nothing when there was nothing to remove.
func (g *Gate) strip(code, path, text string) {
	d, u := &g.r.Device, g.r.User
	var ops []op
	clear := func(p string, s *string) {
		if *s != "" {
			ops = append(ops, op{path: p, remove: true})
			*s = ""
		}
	}
	clear("device.ifa", &d.IFA)
	clear("device.ext.ifv", &d.Ext.IFV)
	if u != nil {
		clear("user.id", &u.ID)
		clear("user.buyeruid", &u.BuyerUID)
	}
	if d.Geo.Lat != nil {
		ops = append(ops, op{path: "device.geo.lat", remove: true})
		d.Geo.Lat = nil
	}
	if d.Geo.Lon != nil {
		ops = append(ops, op{path: "device.geo.lon", remove: true})
		d.Geo.Lon = nil
	}
	short := func(p string, s *string, bits int) {
		if *s == "" {
			return
		}
		a, err := netip.ParseAddr(*s)
		if err != nil {
			clear(p, s)
			return
		}
		if n, err := a.Prefix(bits); err == nil && n.Addr() != a {
			*s = n.Addr().String()
			ops = append(ops, op{path: p, value: *s})
		}
	}
	short("device.ip", &d.IP, 24)
	short("device.ipv6", &d.IP6, 48)
	if len(ops) > 0 {
		g.add(Repair, code, path, "SDK team", text, ops...)
	}
}

func (g *Gate) place() {
	geo := &g.r.Device.Geo
	if long, ok := alpha3[strings.ToUpper(geo.Country)]; ok {
		g.add(Repair, "COUNTRY_TWO_LETTERS", "device.geo.country", "SDK team", "OpenRTB wants three letters. Buyers with a geo filter would drop this request without a word.", op{path: "device.geo.country", value: long})
		geo.Country = long
	}
	if w, ok := clock[geo.Country]; ok && geo.UTCOffset != nil && (*geo.UTCOffset < w[0] || *geo.UTCOffset > w[1]) {
		g.add(Hold, "GEO_CLOCK_CONFLICT", "device.geo.utcoffset", "Marketplace quality", fmt.Sprintf("The request says %s, but the phone's clock is %+d minutes from UTC. This points to a proxy or an emulator.", geo.Country, *geo.UTCOffset))
	}
}

func (g *Gate) impression(i int) {
	imp, at := &g.r.Imp[i], func(p string) string { return fmt.Sprintf("imp[%d].%s", i, p) }
	if imp.Banner == nil && imp.Video == nil && imp.Native == nil {
		g.add(Hold, "NO_FORMAT", at("video"), "SDK team", "The impression offers no banner, video or native object, so no creative fits it.")
	}
	if g.app != nil && g.app.Placements[imp.TagID] == "rewarded" && imp.Rwdd != 1 {
		g.add(Repair, "REWARDED_FLAG_LOST", at("rwdd"), "SDK team", "This ad unit is set up as rewarded. Without the flag buyers price it as a skippable ad.", op{path: at("rwdd"), value: 1})
		imp.Rwdd = 1
	}
	if imp.Video != nil && len(imp.Video.Mimes) == 0 {
		g.add(Hold, "VIDEO_NO_MIMES", at("video.mimes"), "SDK team", "Video needs the list of file types the player can play. Buyers reject the request as invalid, no-bid reason 2.")
	}
	if strings.EqualFold(g.r.Device.OS, "ios") && g.r.Device.IFA == "" {
		switch sk := imp.Ext.SKAdN; {
		case sk == nil || len(sk.NetworkIDs) == 0:
			g.add(Note, "SKAN_MISSING", at("ext.skadn"), "SDK team", "No IDFA and no SKAdNetwork data: an install could not be measured, so install buyers pass. The server must not add it, because only the app can show the signed ad.")
		case g.app != nil && sk.SourceApp != g.app.IOS:
			g.add(Note, "SKAN_WRONG_APP", at("ext.skadn.sourceapp"), "SDK team", "The SKAdNetwork data names another app, so the install signature would fail.")
			imp.Ext.SKAdN = nil
		}
	}
}

func clip(s string) string {
	if r := []rune(s); len(r) > 40 {
		return string(r[:40]) + "…"
	}
	return s
}
