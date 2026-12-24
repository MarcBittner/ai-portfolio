package rtb

import "encoding/json"

// Request holds the OpenRTB 2.6 fields the gate and the shaper read. Everything else in a pasted
// request is kept as it came, because repairs are applied to the original JSON.
type Request struct {
	ID     string  `json:"id"`
	Imp    []Imp   `json:"imp"`
	App    App26   `json:"app"`
	Device Device  `json:"device"`
	User   *User   `json:"user"`
	Regs   *Regs   `json:"regs"`
	Source *Source `json:"source"`
}

type Imp struct {
	TagID    string           `json:"tagid"`
	Instl    int              `json:"instl"`
	Rwdd     int              `json:"rwdd"`
	BidFloor float64          `json:"bidfloor"`
	SDK      string           `json:"displaymanagerver"`
	Banner   *json.RawMessage `json:"banner"`
	Native   *json.RawMessage `json:"native"`
	Video    *Video           `json:"video"`
	Ext      struct {
		SKAdN *SKAdN `json:"skadn"`
	} `json:"ext"`
}

type Video struct {
	Mimes []string `json:"mimes"`
}

type SKAdN struct {
	SourceApp  string   `json:"sourceapp"`
	NetworkIDs []string `json:"skadnetids"`
}

type App26 struct {
	Bundle    string `json:"bundle"`
	StoreURL  string `json:"storeurl"`
	Publisher struct {
		ID string `json:"id"`
	} `json:"publisher"`
}

type Device struct {
	OS  string `json:"os"`
	IFA string `json:"ifa"`
	LMT int    `json:"lmt"`
	IP  string `json:"ip"`
	IP6 string `json:"ipv6"`
	Geo struct {
		Country   string   `json:"country"`
		UTCOffset *int     `json:"utcoffset"`
		Lat       *float64 `json:"lat"`
		Lon       *float64 `json:"lon"`
	} `json:"geo"`
	Ext struct {
		ATTS *int   `json:"atts"`
		IFV  string `json:"ifv"`
	} `json:"ext"`
}

type User struct {
	ID       string `json:"id"`
	BuyerUID string `json:"buyeruid"`
	Consent  string `json:"consent"`
	Ext      struct {
		Consent string `json:"consent"`
	} `json:"ext"`
}

type Regs struct {
	COPPA     int    `json:"coppa"`
	GDPR      int    `json:"gdpr"`
	USPrivacy string `json:"us_privacy"`
	GPP       string `json:"gpp"`
	GPPSID    []int  `json:"gpp_sid"`
	Ext       struct {
		GDPR      int    `json:"gdpr"`
		USPrivacy string `json:"us_privacy"`
	} `json:"ext"`
}

type Source struct {
	SChain *SChain `json:"schain"`
	Ext    struct {
		SChain *SChain `json:"schain"`
	} `json:"ext"`
}

type SChain struct {
	Complete int `json:"complete"`
	Nodes    []struct {
		ASI string `json:"asi"`
		SID string `json:"sid"`
	} `json:"nodes"`
}
