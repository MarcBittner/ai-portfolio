package shaping

import (
	"strings"

	"inappqps/rtb"
)

type ID int

const (
	IOSID ID = iota
	IOSNoID
	AndroidID
	AndroidNoID
	ids
)

type Format int

const (
	Rewarded Format = iota
	Interstitial
	AppOpen
	Video
	Native
	Banner
	formats
)

type Geo int

const (
	USA Geo = iota
	DEU
	BRA
	IND
	geos
)

var (
	IDNames     = [ids]string{"iOS with IDFA", "iOS without IDFA", "Android with AAID", "Android without AAID"}
	FormatNames = [formats]string{"Rewarded video", "Interstitial", "App-open", "In-app video", "Native", "Banner"}
	GeoNames    = [geos]string{"USA", "DEU", "BRA", "IND"}
)

const (
	segments = int(ids) * int(formats) * int(geos)
	keys     = segments * 2 // the second half: the same segments with the buyer's signal missing
	buyers   = 3
)

func segment(i ID, f Format, g Geo) int { return (int(i)*int(formats)+int(f))*int(geos) + int(g) }

// Buyer is what the exchange knows from a buyer's integration sheet.
type Buyer struct {
	Name     string
	Buys     string
	Vendor   int           // ID in the TCF vendor list
	Network  string        // SKAdNetwork ID; empty when the buyer does not measure installs
	NeedsID  bool          // retargeting works on known devices only
	Children bool          // takes child-directed traffic
	Formats  [formats]bool // formats it has creatives for
}

var Buyers = [buyers]Buyer{
	{Name: "Flint Performance", Buys: "app installs", Vendor: 612, Network: "flint7k2q9.skadnetwork", Children: true,
		Formats: [formats]bool{true, true, true, true, true, true}},
	{Name: "Harbour Brand", Buys: "video views for brands", Vendor: 88,
		Formats: [formats]bool{true, true, true, true, false, false}},
	{Name: "Loop Retargeting", Buys: "returning shoppers", Vendor: 341, NeedsID: true,
		Formats: [formats]bool{false, true, false, false, true, true}},
}

// DefaultCaps are requests a second each buyer accepts from this exchange.
var DefaultCaps = [buyers]int{50, 40, 25}

// Refuse says why a buyer may not get a request at all, or "".
func (b *Buyer) Refuse(r *rtb.Request, c rtb.Consent, gdpr bool, f Format) string {
	switch {
	case !b.Formats[f]:
		return "It has no creatives for this format."
	case r.Regs != nil && r.Regs.COPPA == 1 && !b.Children:
		return "It does not take child-directed traffic."
	case gdpr && !c.Purpose(1):
		return "The user did not allow storage on the device (TCF purpose 1)."
	case gdpr && !c.Vendor(b.Vendor):
		return "The user did not consent to this buyer in the TCF string."
	case b.NeedsID && r.Device.IFA == "":
		return "It only buys known devices, and there is no usable device ID."
	}
	return ""
}

// MissingSignal is true when an install buyer could not measure an install from this request.
func (b *Buyer) MissingSignal(r *rtb.Request, imp *rtb.Imp) bool {
	if b.Network == "" || !isIOS(r) || r.Device.IFA != "" {
		return false
	}
	if imp.Ext.SKAdN != nil {
		for _, n := range imp.Ext.SKAdN.NetworkIDs {
			if n == b.Network {
				return false
			}
		}
	}
	return true
}

// Classify puts a gated request into a segment. ok is false for a country outside the replay.
func Classify(r *rtb.Request, s *rtb.Supply) (id ID, f Format, g Geo, ok bool) {
	switch ios, has := isIOS(r), r.Device.IFA != ""; {
	case ios && has:
		id = IOSID
	case ios:
		id = IOSNoID
	case has:
		id = AndroidID
	default:
		id = AndroidNoID
	}
	imp := &r.Imp[0]
	kind := ""
	for _, a := range s.Apps {
		if a.IOS == r.App.Bundle || a.Android == r.App.Bundle {
			kind = a.Placements[imp.TagID]
		}
	}
	switch {
	case imp.Rwdd == 1:
		f = Rewarded
	case kind == "app-open":
		f = AppOpen
	case imp.Instl == 1:
		f = Interstitial
	case imp.Video != nil:
		f = Video
	case imp.Native != nil:
		f = Native
	default:
		f = Banner
	}
	for i, n := range GeoNames {
		if n == r.Device.Geo.Country {
			return id, f, Geo(i), true
		}
	}
	return id, f, 0, false
}

func isIOS(r *rtb.Request) bool { return strings.EqualFold(r.Device.OS, "ios") }
